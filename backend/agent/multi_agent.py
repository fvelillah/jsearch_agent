import asyncio
import json
import logging
from typing import Any, AsyncGenerator, Dict, List, Optional, TypedDict
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, StateGraph
from langgraph.prebuilt import create_react_agent
from sqlalchemy import select
from backend.agent.prompts import MULTI_AGENT_SUPERVISOR_PROMPT
from backend.agent.tools import MULTI_AGENT_TOOLS, load_cv_and_profile
from backend.database import SyncSessionLocal, index_job_vector
from backend.gemini_client import RECOMMENDED_GEMINI_MODELS, extract_text_content, gemini_service
from backend.models import Evaluation, Job, JobStatus
from backend.scrapers.ats_scraper import ats_scraper
from backend.scrapers.web_search import web_searcher

logger = logging.getLogger(__name__)

# Keywords that indicate relevant technical/engineering roles (prevents finance/HR noise in robotics ATS boards)
RELEVANT_ROLE_KEYWORDS = (
    "robot",
    "physical ai",
    "embodied",
    "autonom",
    "control",
    "mechatron",
    "perception",
    "vision",
    "slam",
    "navigation",
    "firmware",
    "embedded",
    "simulation",
    "simulink",
    "ros",
    "ml ",
    "machine learning",
    "deep learning",
    "ai ",
    "agent",
    "software engineer",
    "systems engineer",
    "intern",
    "student",
    "werkstudent",
    "thesis",
    "graduate",
    "kinematics",
    "motion",
    "planning",
    "hardware",
    "actuator",
    "fleet",
    "hil",
)


class DiscoveryState(TypedDict):
    europe_only: bool
    include_web_search: bool
    max_new_jobs: int
    cv_text: str
    profile_text: str
    profile_dict: Dict[str, Any]
    raw_jobs: List[Dict[str, Any]]
    filtered_jobs: List[Dict[str, Any]]
    evaluated_records: List[Dict[str, Any]]
    jobs_added: int
    europe_added: int


class MultiAgentDiscoveryPipeline:
    """
    Explicit LangGraph StateGraph orchestrating 4 specialized pipeline agents:
      1. scout_sources          -> ATS boards (Wayve, ANYbotics, 1X, Helsing, Dexory, Figure AI, Waymo...) + Live Web Search Europe
      2. filter_and_deduplicate -> Excludes non-technical/seniority noise, prioritizes Europe, deduplicates against SQLite
      3. evaluate_with_gemini   -> Evaluates top matches with Gemini Structured Outputs (+ heuristic overflow protection)
      4. persist_and_index      -> Commits to SQLite + Qdrant vector store
    """

    def __init__(self) -> None:
        graph = StateGraph(DiscoveryState)
        graph.add_node("scout_sources", self._node_scout_sources)
        graph.add_node("filter_and_deduplicate", self._node_filter_and_deduplicate)
        graph.add_node("evaluate_with_gemini", self._node_evaluate_with_gemini)
        graph.add_node("persist_and_index", self._node_persist_and_index)

        graph.set_entry_point("scout_sources")
        graph.add_edge("scout_sources", "filter_and_deduplicate")
        graph.add_edge("filter_and_deduplicate", "evaluate_with_gemini")
        graph.add_edge("evaluate_with_gemini", "persist_and_index")
        graph.add_edge("persist_and_index", END)

        self.app = graph.compile()

    async def _node_scout_sources(self, state: DiscoveryState) -> Dict[str, Any]:
        logger.info("[Agent: Scout] Fetching European & Global Robotics ATS boards + live web search...")
        ats_jobs = await ats_scraper.sweep_seed_boards(state["profile_dict"])
        web_jobs: List[Dict[str, Any]] = []

        if state["include_web_search"]:
            eu_queries = [
                ("robotics software engineer internship Europe", "Europe"),
                ("Physical AI embodied robotics engineer Munich Zurich Turin London", "Europe"),
            ]
            web_tasks = [web_searcher.search_web(q, max_results=5) for q, _ in eu_queries]
            web_results = await asyncio.gather(*web_tasks, return_exceptions=True)
            for idx, r in enumerate(web_results):
                if isinstance(r, list):
                    web_jobs.extend(web_searcher.convert_web_hits_to_raw_jobs(r, default_location=eu_queries[idx][1]))

            # Quick JobSpy Indeed Europe attempt with strict timeout
            try:
                js = await asyncio.wait_for(
                    web_searcher.scrape_jobspy("Robotics Engineer", location="Europe", results_wanted=5, sites=["indeed"]),
                    timeout=10.0,
                )
                web_jobs.extend(js)
            except Exception as e:
                logger.debug(f"JobSpy sweep skipped/timeout: {e}")

        combined = web_jobs + ats_jobs
        logger.info(f"[Agent: Scout] Collected {len(combined)} raw openings ({len(ats_jobs)} ATS + {len(web_jobs)} Web).")
        return {"raw_jobs": combined}

    async def _node_filter_and_deduplicate(self, state: DiscoveryState) -> Dict[str, Any]:
        exclude_kws = [
            k.lower()
            for k in state["profile_dict"].get("search_preferences", {}).get("exclude_keywords", [])
        ]

        session = SyncSessionLocal()
        try:
            existing_hashes = set(session.execute(select(Job.content_hash)).scalars().all())
        finally:
            session.close()

        seen_batch = set()
        candidates: List[Dict[str, Any]] = []

        for raw in state["raw_jobs"]:
            h = raw["content_hash"]
            if h in existing_hashes or h in seen_batch:
                continue
            seen_batch.add(h)

            title_l = (raw.get("title") or "").lower()
            desc_l = (raw.get("description") or "").lower()

            # Exclude explicit unwanted roles
            if any(ek in title_l for ek in exclude_kws):
                continue

            # Keep roles relevant to Robotics / Physical AI / Control / Embedded / Agentic AI / Internships
            if not any(rk in title_l or rk in desc_l[:500] for rk in RELEVANT_ROLE_KEYWORDS):
                continue

            if state["europe_only"] and not raw.get("is_europe", False):
                continue

            candidates.append(raw)

        # Prioritize Europe + Internships + Robotics title keywords
        def rank_key(item: Dict[str, Any]) -> tuple:
            t = (item.get("title") or "").lower()
            is_eu = 1 if item.get("is_europe") else 0
            is_intern = 1 if item.get("is_internship") else 0
            is_core = 1 if any(k in t for k in ("robot", "physical ai", "embodied", "control", "autonom", "ros", "slam", "mechatron", "agent")) else 0
            return (is_eu, is_intern, is_core)

        candidates.sort(key=rank_key, reverse=True)
        limited = candidates[: state["max_new_jobs"]]
        logger.info(f"[Agent: Filter] {len(limited)} high-signal unique jobs queued for evaluation (from {len(candidates)} filtered).")
        return {"filtered_jobs": limited}

    async def _node_evaluate_with_gemini(self, state: DiscoveryState) -> Dict[str, Any]:
        jobs_to_eval = state["filtered_jobs"]
        cv_text = state["cv_text"]
        profile_text = state["profile_text"]

        # Use live Gemini structured evaluation on top 12 highest-signal candidates per sweep to stay fast & within free-tier RPM,
        # and deterministic rubric for the rest of the batch.
        llm_budget = 12 if gemini_service.is_configured() else 0
        evaluated: List[Dict[str, Any]] = []

        loop = asyncio.get_event_loop()
        for idx, raw in enumerate(jobs_to_eval):
            use_llm = idx < llm_budget
            eval_res, eval_by = await loop.run_in_executor(
                None,
                gemini_service.evaluate_job_structured,
                cv_text,
                profile_text,
                raw["title"],
                raw["company"],
                raw["location"],
                bool(raw.get("is_europe", False)),
                raw["description"],
                use_llm,
            )
            evaluated.append({"raw": raw, "evaluation": eval_res, "evaluated_by": eval_by})

        logger.info(f"[Agent: Evaluator] Scored {len(evaluated)} jobs ({min(llm_budget, len(jobs_to_eval))} via Gemini).")
        return {"evaluated_records": evaluated}

    async def _node_persist_and_index(self, state: DiscoveryState) -> Dict[str, Any]:
        session = SyncSessionLocal()
        added = 0
        eu_added = 0
        try:
            for rec in state["evaluated_records"]:
                raw = rec["raw"]
                ev_data = rec["evaluation"]
                eval_by = rec["evaluated_by"]
                try:
                    job = Job(
                        content_hash=raw["content_hash"],
                        title=raw["title"],
                        company=raw["company"],
                        company_tier=ev_data.company_tier.value,
                        domain_category=ev_data.domain_category.value,
                        location=raw["location"],
                        location_type=raw.get("location_type", "Hybrid"),
                        country_region=raw.get("country_region", "Europe"),
                        is_europe=bool(raw.get("is_europe", False)),
                        is_internship=bool(raw.get("is_internship", False)),
                        url=raw["url"],
                        source=raw.get("source", "ats"),
                        description=raw["description"],
                        status=JobStatus.NEW.value,
                    )
                    session.add(job)
                    session.flush()

                    ev = Evaluation(
                        job_id=job.id,
                        match_score=ev_data.match_score,
                        domain_category=ev_data.domain_category.value,
                        seniority_fit=ev_data.seniority_fit.value,
                        matched_skills_json=json.dumps(ev_data.matched_skills),
                        missing_skills_json=json.dumps(ev_data.missing_skills),
                        red_flags_json=json.dumps(ev_data.red_flags),
                        reasoning_summary=ev_data.reasoning_summary,
                        evaluated_by=eval_by,
                    )
                    session.add(ev)
                    session.commit()

                    index_job_vector(
                        job_id=job.id,
                        title=job.title,
                        company=job.company,
                        location=job.location,
                        is_europe=job.is_europe,
                        description=job.description,
                        domain=job.domain_category,
                        score=ev_data.match_score,
                    )
                    added += 1
                    if job.is_europe:
                        eu_added += 1
                except Exception as err:
                    session.rollback()
                    logger.debug(f"Skip duplicate/failed job '{raw.get('title')}': {err}")
        finally:
            session.close()

        logger.info(f"[Agent: Persist] Stored {added} new jobs ({eu_added} in Europe).")
        return {"jobs_added": added, "europe_added": eu_added}

    async def run_sweep(
        self,
        europe_only: bool = True,
        include_web_search: bool = True,
        max_new_jobs: int = 35,
    ) -> Dict[str, Any]:
        cv_text, profile_text, profile_dict = load_cv_and_profile()
        initial: DiscoveryState = {
            "europe_only": europe_only,
            "include_web_search": include_web_search,
            "max_new_jobs": max_new_jobs,
            "cv_text": cv_text,
            "profile_text": profile_text,
            "profile_dict": profile_dict,
            "raw_jobs": [],
            "filtered_jobs": [],
            "evaluated_records": [],
            "jobs_added": 0,
            "europe_added": 0,
        }
        final_state = await self.app.ainvoke(initial)
        total_raw = len(final_state.get("raw_jobs", []))
        added = final_state.get("jobs_added", 0)
        eu_added = final_state.get("europe_added", 0)
        return {
            "status": "success",
            "message": f"Barrido multi-agente completado: {total_raw} ofertas inspeccionadas, {added} nuevas agregadas ({eu_added} en Europa).",
            "jobs_found": total_raw,
            "jobs_added": added,
            "europe_added": eu_added,
        }


discovery_pipeline = MultiAgentDiscoveryPipeline()


TOOL_AGENT_LABELS = {
    "web_search_europe_jobs": "Agente Web Scout (Internet + JobSpy Europa)",
    "query_saved_jobs": "Agente Analista de Base de Datos (SQLite + Qdrant)",
    "research_company": "Agente Investigador Corporativo",
    "analyze_job_url": "Agente Evaluador de URL (Gemini)",
    "tailor_cv_for_job": "Agente Estratega de CV (Gemini)",
    "trigger_daily_report_now": "Agente Reportero Diario (Telegram / WhatsApp)",
}


async def stream_multi_agent_chat(
    message: str,
    history: List[Dict[str, str]],
    active_job_id: Optional[int] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Streams multi-agent Gemini execution via SSE.
    Automatically handles Google GenAI v4+ list-block chunks and falls back cleanly
    across available Gemini models if the primary model experiences transient errors.
    """
    if not gemini_service.is_configured():
        msg = (
            "⚠️ **Google Gemini no está configurado todavía.**\n\n"
            "Ve a la pestaña **Configuración & Reportes** en la barra superior, ingresa tu `GEMINI_API_KEY` "
            "(o configura credenciales Vertex AI) y pulsa **Guardar & Probar Conexión**."
        )
        yield {"type": "content_chunk", "chunk": msg}
        yield {"type": "done", "full_content": msg}
        return

    augmented = f"[Contexto de Vacante Activa en Dashboard — ID: {active_job_id}]\n{message}" if active_job_id else message
    messages: List[BaseMessage] = []
    for h in history[-8:]:
        if h.get("role") == "user":
            messages.append(HumanMessage(content=h.get("content", "")))
        elif h.get("role") == "assistant":
            messages.append(AIMessage(content=h.get("content", "")))
    messages.append(HumanMessage(content=augmented))

    candidate_models = [gemini_service.active_model] + [
        m for m in ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash") if m != gemini_service.active_model
    ]

    last_error: Optional[str] = None
    for model_name in candidate_models[:2]:
        llm = gemini_service.get_chat_model(temperature=0.2, model_override=model_name)
        if not llm:
            continue
        try:
            agent = create_react_agent(
                model=llm,
                tools=MULTI_AGENT_TOOLS,
                prompt=MULTI_AGENT_SUPERVISOR_PROMPT,
            )
            full_text = ""
            yield {"type": "agent_status", "agent": f"Coordinador Gemini ({model_name})", "status": "routing"}

            async for event in agent.astream_events({"messages": messages}, version="v2"):
                kind = event.get("event")

                if kind == "on_tool_start":
                    t_name = event.get("name", "tool")
                    t_input = event.get("data", {}).get("input", {})
                    yield {
                        "type": "tool_start",
                        "tool": t_name,
                        "agent": TOOL_AGENT_LABELS.get(t_name, t_name),
                        "input": json.dumps(t_input, ensure_ascii=False)[:220],
                    }

                elif kind == "on_tool_end":
                    t_name = event.get("name", "tool")
                    raw_out = event.get("data", {}).get("output", "")
                    out_str = getattr(raw_out, "content", str(raw_out))
                    yield {
                        "type": "tool_end",
                        "tool": t_name,
                        "agent": TOOL_AGENT_LABELS.get(t_name, t_name),
                        "output": str(out_str)[:260],
                    }

                elif kind == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if chunk is not None and hasattr(chunk, "content"):
                        text_piece = extract_text_content(chunk.content)
                        if text_piece:
                            full_text += text_piece
                            yield {"type": "content_chunk", "chunk": text_piece}

            yield {"type": "done", "full_content": full_text, "model_used": model_name}
            return
        except Exception as e:
            last_error = str(e)
            logger.warning(f"Multi-agent Gemini stream failed on '{model_name}': {e}")
            continue

    err_msg = (
        f"⚠️ No fue posible completar la respuesta con Google Gemini.\n\n"
        f"**Detalle del error:** `{last_error or 'Error de conexión con Google API'}`\n\n"
        f"Verifica tu `GEMINI_API_KEY`, cuota disponible o selecciona otro modelo (como `gemini-3.1-flash-lite`) en **Configuración & Reportes**."
    )
    yield {"type": "content_chunk", "chunk": err_msg}
    yield {"type": "done", "full_content": err_msg}
