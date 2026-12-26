import asyncio
import hashlib
import logging
from typing import Any, Dict, List
import pandas as pd
from backend.scrapers.ats_scraper import generate_content_hash

logger = logging.getLogger(__name__)


class JobSpyRunner:
    def __init__(self):
        pass

    def _sync_scrape(
        self,
        search_term: str,
        location: str = "Europe",
        results_wanted: int = 10,
        sites: List[str] = None
    ) -> List[Dict[str, Any]]:
        if sites is None:
            sites = ["linkedin", "indeed", "glassdoor"]
        try:
            from jobspy import scrape_jobs
            logger.info(f"Running JobSpy: query='{search_term}', location='{location}', sites={sites}")
            jobs_df: pd.DataFrame = scrape_jobs(
                site_name=sites,
                search_term=search_term,
                location=location,
                results_wanted=results_wanted,
                country_indeed="italy",  # default locale for indeed if applicable
            )

            if jobs_df is None or jobs_df.empty:
                logger.info("JobSpy returned no results or empty dataframe.")
                return []

            results = []
            for _, row in jobs_df.iterrows():
                title = str(row.get("title", "") or "").strip()
                company = str(row.get("company", "") or "").strip()
                loc = str(row.get("location", "") or location).strip()
                url = str(row.get("job_url", "") or "")
                desc = str(row.get("description", "") or "")
                site = str(row.get("site", "jobspy"))

                if not title or not company:
                    continue

                content_hash = generate_content_hash(company, title, loc)
                loc_lower = loc.lower()
                loc_type = "Remote" if "remote" in loc_lower else ("Hybrid" if "hybrid" in loc_lower else "Onsite")

                results.append({
                    "content_hash": content_hash,
                    "title": title,
                    "company": company,
                    "location": loc,
                    "location_type": loc_type,
                    "url": url,
                    "source": f"jobspy_{site}",
                    "description": desc or f"{title} at {company}",
                    "raw_html": None,
                })

            return results
        except Exception as e:
            logger.error(f"Error during JobSpy sync scraping: {e}")
            return []

    async def scrape(
        self,
        search_term: str,
        location: str = "Europe",
        results_wanted: int = 10,
        sites: List[str] = None
    ) -> List[Dict[str, Any]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None,
            self._sync_scrape,
            search_term,
            location,
            results_wanted,
            sites
        )


jobspy_runner = JobSpyRunner()

