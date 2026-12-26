import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
import yaml
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from sqlalchemy import select
from backend.agent.prompts import CHAT_AGENT_SYSTEM_PROMPT
from backend.agent.tools import ALL_TOOLS, load_cv_and_profile
from backend.config import CV_PATH, PROFILE_PATH
from backend.database import (
    SyncSessionLocal,
    index_job_in_qdrant,
    search_similar_jobs,
)
from backend.llm_router import router
from backend.models import Evaluation, Job, JobStatus
from backend.scrapers.ats_scraper import ats_scraper
from backend.scrapers.jobspy_runner import jobspy_runner

logger = logging.getLogger(__name__)


class SweepPipeline:
    """
    Automated discovery and evaluation pipeline.
    """
    def __init__(self):
        pass

    async def run_discovery_sweep(self) -> Dict[str, Any]:
        cv_text, profile_text, profile_dict = load_cv_and_profile()

        logger.info("Starting automated discovery sweep across ATS boards and search engines...")

        # 1. Scrape ATS boards in parallel
        ats_jobs = await ats_scraper.sweep_all_seed_boards(profile_dict)

        # 2. Scrape JobSpy for targeted top keywords with timeout
        target_queries = ["Physical AI", "Robotics Software Engineer"]
        jobspy_tasks = []
        for q in target_queries:
            jobspy_tasks.append(
                asyncio.wait_for(
                    jobspy_runner.scrape(search_term=q, location="Europe", results_wanted=3, sites=["indeed"]),
                    timeout=12.0
                )
            )
        jobspy_res = await asyncio.gather(*jobspy_tasks, return_exceptions=True)

        candidate_jobs: List[Dict[str, Any]] = list(ats_jobs)
        for r in jobspy_res:
            if isinstance(r, list):
                candidate_jobs.extend(r)

        logger.info(f"Total candidate job postings collected: {len(candidate_jobs)}")

        # 3. Deduplicate against SQLite database
        session = SyncSessionLocal()
        new_jobs = []
        try:
            for job_item in candidate_jobs:
                content_hash = job_item["content_hash"]
                existing = session.execute(
                    select(Job).where(Job.content_hash == content_hash)
                ).scalar_one_or_none()

                if not existing:
                    new_jobs.append(job_item)
        finally:
            session.close()

        logger.info(f"New unique jobs after deduplication: {len(new_jobs)}")

        # 4. Filter by exclude keywords from profile
        exclude_keywords = profile_dict.get("search_preferences", {}).get("exclude_keywords", [])
        filtered_new_jobs = []
        for j in new_jobs:
            desc_lower = f"{j['title']} {j['description']}".lower()
            if any(k.lower() in desc_lower for k in exclude_keywords):
                continue
            filtered_new_jobs.append(j)

        # 5. Evaluate and persist in batches
        added_count = 0
        min_feed_score = profile_dict.get("search_preferences", {}).get("min_match_score_for_feed", 65)

        session = SyncSessionLocal()
        try:
            for raw in filtered_new_jobs:
                try:
                    eval_res = router.evaluate_job_structured(
                        cv_text=cv_text,
                        profile_yaml_text=profile_text,
                        job_title=raw["title"],
                        job_company=raw["company"],
                        job_description=raw["description"],
                    )

                    job = Job(
                        content_hash=raw["content_hash"],
                        title=raw["title"],
                        company=raw["company"],
                        company_tier=eval_res.company_tier.value,
                        domain_category=eval_res.domain_category.value,
                        location=raw["location"],
                        location_type=raw["location_type"],
                        url=raw["url"],
                        source=raw["source"],
                        description=raw["description"],
                        raw_html=raw.get("raw_html"),
                        status=JobStatus.NEW.value,
                    )
                    session.add(job)
                    session.flush()

                    evaluation = Evaluation(
                        job_id=job.id,
                        match_score=eval_res.match_score,
                        domain_category=eval_res.domain_category.value,
                        seniority_fit=eval_res.seniority_fit.value,
                        matched_skills_json=json.dumps(eval_res.matched_skills),
                        missing_skills_json=json.dumps(eval_res.missing_skills),
                        red_flags_json=json.dumps(eval_res.red_flags),
                        reasoning_summary=eval_res.reasoning_summary,
                    )
                    session.add(evaluation)
                    session.commit()

                    # Index in Qdrant
                    index_job_in_qdrant(
                        job_id=job.id,
                        title=job.title,
                        company=job.company,
                        description=job.description,
                        domain=job.domain_category,
                        score=eval_res.match_score
                    )
                    added_count += 1
                except Exception as eval_err:
                    session.rollback()
                    logger.error(f"Error evaluating job '{raw.get('title')}': {eval_err}")
        finally:
            session.close()

        logger.info(f"Sweep completed: added {added_count} new evaluated jobs to database.")
        return {
            "status": "success",
            "message": f"Barrido completado exitosamente. Se analizaron {len(candidate_jobs)} vacantes y se añadieron {added_count} nuevas.",
            "jobs_found": len(candidate_jobs),
            "jobs_added": added_count,
        }


sweep_pipeline = SweepPipeline()
