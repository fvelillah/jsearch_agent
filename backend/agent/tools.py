import asyncio
import json
import logging
from typing import Any, Dict, List, Optional
import yaml
from langchain_core.tools import tool
from sqlalchemy import desc, or_, select
from backend.config import CV_PATH, PROFILE_PATH
from backend.database import SyncSessionLocal, index_job_vector, semantic_search_jobs
from backend.gemini_client import gemini_service
from backend.models import CVTailoring, Evaluation, Job, JobStatus
from backend.scrapers.web_search import web_searcher

logger = logging.getLogger(__name__)


def load_cv_and_profile() -> tuple[str, str, Dict[str, Any]]:
    cv_text = CV_PATH.read_text(encoding="utf-8") if CV_PATH.exists() else ""
    profile_text = PROFILE_PATH.read_text(encoding="utf-8") if PROFILE_PATH.exists() else ""
    profile_dict: Dict[str, Any] = {}
    if profile_text:
        try:
            profile_dict = yaml.safe_load(profile_text) or {}
        except Exception:
            profile_dict = {}
    return cv_text, profile_text, profile_dict


def _persist_evaluated_job(raw: Dict[str, Any], cv_text: str, profile_text: str, use_llm: bool = True) -> Optional[Dict[str, Any]]:
    session = SyncSessionLocal()
    try:
        existing = session.execute(
            select(Job).where(Job.content_hash == raw["content_hash"])
        ).scalar_one_or_none()
        if existing:
            return {
                "id": existing.id,
                "title": existing.title,
                "company": existing.company,
                "location": existing.location,
                "is_europe": existing.is_europe,
                "url": existing.url,
                "match_score": existing.evaluation.match_score if existing.evaluation else 60,
                "matched_skills": existing.evaluation.matched_skills if existing.evaluation else [],
                "reasoning": existing.evaluation.reasoning_summary if existing.evaluation else "",
                "already_existed": True,
            }

        eval_res, eval_by = gemini_service.evaluate_job_structured(
            cv_text=cv_text,
            profile_yaml_text=profile_text,
            job_title=raw["title"],
            job_company=raw["company"],
            job_location=raw["location"],
            is_europe=raw.get("is_europe", True),
            job_description=raw["description"],
            use_llm=use_llm,
        )

        job = Job(
            content_hash=raw["content_hash"],
            title=raw["title"],
            company=raw["company"],
            company_tier=eval_res.company_tier.value,
            domain_category=eval_res.domain_category.value,
            location=raw["location"],
            location_type=raw.get("location_type", "Hybrid"),
            country_region=raw.get("country_region", "Europe"),
            is_europe=bool(raw.get("is_europe", True)),
            is_internship=bool(raw.get("is_internship", False)),
            url=raw["url"],
            source=raw.get("source", "web_search"),
            description=raw["description"],
            status=JobStatus.NEW.value,
        )
        session.add(job)
        session.flush()

        ev = Evaluation(
            job_id=job.id,
            match_score=eval_res.match_score,
            domain_category=eval_res.domain_category.value,
            seniority_fit=eval_res.seniority_fit.value,
            matched_skills_json=json.dumps(eval_res.matched_skills),
            missing_skills_json=json.dumps(eval_res.missing_skills),
            red_flags_json=json.dumps(eval_res.red_flags),
            reasoning_summary=eval_res.reasoning_summary,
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
            score=eval_res.match_score,
        )

        return {
            "id": job.id,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "is_europe": job.is_europe,
            "url": job.url,
            "match_score": eval_res.match_score,
            "matched_skills": eval_res.matched_skills,
            "reasoning": eval_res.reasoning_summary,
            "already_existed": False,
        }
    except Exception as e:
        session.rollback()
        logger.error(f"Error persisting evaluated job '{raw.get('title')}': {e}")
        return None
    finally:
        session.close()


@tool
def web_search_europe_jobs(query: str, location: str = "Europe", max_results: int = 6) -> str:
    """
    [Web Scout Agent] Searches the live internet (DuckDuckGo + JobSpy Europe) for robotics,
    Physical AI, control, or internship job openings, evaluates them against Fernando's CV
    using Gemini, saves them to the Dashboard database, and returns a structured summary.
    """
    cv_text, profile_text, _ = load_cv_and_profile()
    q_clean = query.strip()
    search_query = q_clean if location.lower() in q_clean.lower() else f"{q_clean} {location}"
    if not any(w in search_query.lower() for w in ("job", "intern", "career", "hiring", "role", "vacancy")):
        search_query = f"{search_query} jobs"

    # 1. Live Internet Search (DDGS) with concise retry if query was too specific
    web_hits = web_searcher.search_web_sync(search_query, max_results=max_results)
    if not web_hits:
        short_q = " ".join(q_clean.split()[:4])
        web_hits = web_searcher.search_web_sync(f"{short_q} {location} jobs", max_results=max_results)
    raw_jobs = web_searcher.convert_web_hits_to_raw_jobs(web_hits, default_location=location)

    # 2. Optional Gemini Search Grounding notes (if user enabled billed search grounding)
    grounding_notes = web_searcher.search_gemini_grounding_sync(
        f"List current real job openings or internships for: {query} in {location} (robotics / Physical AI) with company names and URLs."
    )

    # 3. Optional fast JobSpy Indeed Europe attempt with strict non-blocking 5s timeout
    try:
        import concurrent.futures
        pool = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            fut = pool.submit(
                web_searcher.scrape_jobspy_sync,
                query,
                location,
                4,
                ["indeed"],
            )
            js_jobs = fut.result(timeout=5.0)
            raw_jobs = js_jobs + raw_jobs
        finally:
            pool.shutdown(wait=False)
    except Exception:
        pass

    if not raw_jobs and not grounding_notes:
        return f"No se encontraron resultados nuevos en internet para '{query}' en '{location}'. Intenta reformular la consulta."

    saved_items = []
    for raw in raw_jobs[:max_results]:
        item = _persist_evaluated_job(raw, cv_text, profile_text, use_llm=True)
        if item:
            saved_items.append(item)

    lines = [f"Búsqueda en internet completada para **{query}** ({location}) — {len(saved_items)} oportunidades evaluadas y guardadas en tu Dashboard:"]
    for it in sorted(saved_items, key=lambda x: x["match_score"], reverse=True):
        tag = "🇪🇺" if it["is_europe"] else "🌍"
        status_note = " (ya estaba guardada)" if it.get("already_existed") else " (NUEVA en Dashboard)"
        lines.append(
            f"- {tag} **[ID {it['id']}] {it['title']}** — **{it['company']}** | Score: **{it['match_score']}/100**{status_note}\n"
            f"  Ubicación: {it['location']} | Skills: {', '.join(it['matched_skills'][:4])}\n"
            f"  Resumen: {it['reasoning']}\n"
            f"  Enlace: {it['url']}"
        )

    if grounding_notes:
        lines.append(f"\n### Notas adicionales de Google Search Grounding:\n{grounding_notes[:1200]}")

    return "\n\n".join(lines)


@tool
def query_saved_jobs(query: str, europe_only: bool = True, internships_only: bool = False) -> str:
    """
    [Database Analyst Agent] Searches all saved jobs in SQLite + Qdrant vector index.
    Ideal for questions like '¿Qué internships en Europa tenemos?', '¿Qué empresas piden ROS2 y C++?',
    or 'Muéstrame las mejores ofertas de Physical AI'.
    """
    session = SyncSessionLocal()
    try:
        similar = semantic_search_jobs(query, limit=12)
        sem_ids = [s["job_id"] for s in similar if s.get("job_id")]

        stmt = (
            select(Job, Evaluation)
            .join(Evaluation, Job.id == Evaluation.job_id)
            .where(Job.status != "rejected")
        )
        if europe_only:
            stmt = stmt.where(Job.is_europe == True)  # noqa: E712
        if internships_only:
            stmt = stmt.where(Job.is_internship == True)  # noqa: E712

        tokens = [t.strip() for t in query.split() if len(t.strip()) >= 3]
        text_conds = []
        if sem_ids:
            text_conds.append(Job.id.in_(sem_ids))
        for tok in tokens[:4]:
            pat = f"%{tok}%"
            text_conds.append(Job.title.ilike(pat))
            text_conds.append(Job.company.ilike(pat))
            text_conds.append(Job.location.ilike(pat))
            text_conds.append(Job.description.ilike(pat))

        if text_conds:
            stmt = stmt.where(or_(*text_conds))

        rows = session.execute(
            stmt.order_by(desc(Evaluation.match_score), desc(Job.created_at)).limit(10)
        ).all()

        # Fallback: return top Europe/filtered jobs without text restriction if strict match was empty
        if not rows:
            fb_stmt = (
                select(Job, Evaluation)
                .join(Evaluation, Job.id == Evaluation.job_id)
                .where(Job.status != "rejected")
            )
            if europe_only:
                fb_stmt = fb_stmt.where(Job.is_europe == True)  # noqa: E712
            if internships_only:
                fb_stmt = fb_stmt.where(Job.is_internship == True)  # noqa: E712
            rows = session.execute(
                fb_stmt.order_by(desc(Evaluation.match_score)).limit(8)
            ).all()

        if not rows:
            return "No hay vacantes guardadas que cumplan esos filtros todavía. Usa `web_search_europe_jobs` o ejecuta un barrido."

        out = [f"Vacantes encontradas en tu Dashboard ({len(rows)} resultados):"]
        for job, ev in rows:
            eu = "🇪🇺" if job.is_europe else "🌍"
            intern = " [INTERNSHIP]" if job.is_internship else ""
            out.append(
                f"- {eu} **[ID {job.id}] {job.title}{intern}** en **{job.company}** | Score: **{ev.match_score}/100** | {job.location} ({job.location_type})\n"
                f"  Dominio: {job.domain_category} | Skills: {', '.join(ev.matched_skills[:4])} | Estado: `{job.status}`\n"
                f"  URL: {job.url}"
            )
        return "\n".join(out)
    finally:
        session.close()


@tool
def research_company(company_name: str) -> str:
    """
    [Company Researcher Agent] Researches a robotics / Physical AI company live on the web
    and checks open roles already stored in the local Dashboard database.
    """
    hits = web_searcher.search_web_sync(f"{company_name} robotics Physical AI careers Europe engineering", max_results=5)

    session = SyncSessionLocal()
    local_jobs = []
    try:
        rows = session.execute(
            select(Job, Evaluation)
            .outerjoin(Evaluation, Job.id == Evaluation.job_id)
            .where(Job.company.ilike(f"%{company_name}%"))
            .order_by(desc(Evaluation.match_score))
            .limit(6)
        ).all()
        for j, ev in rows:
            sc = ev.match_score if ev else "N/A"
            eu = "🇪🇺" if j.is_europe else "🌍"
            local_jobs.append(f"- {eu} [ID {j.id}] **{j.title}** ({j.location}) — Score: {sc}/100 | {j.url}")
    finally:
        session.close()

    web_lines = [f"- {h['title']}: {h['snippet'][:180]} ({h['url']})" for h in hits]
    web_section = "\n".join(web_lines) if web_lines else "Sin resultados web adicionales."
    jobs_section = "\n".join(local_jobs) if local_jobs else "No hay vacantes guardadas aún para esta empresa en el Dashboard."

    return (
        f"### Inteligencia Corporativa: {company_name}\n\n"
        f"**Hallazgos recientes en Internet:**\n{web_section}\n\n"
        f"**Vacantes de {company_name} en tu Dashboard:**\n{jobs_section}"
    )


@tool
def analyze_job_url(url: str) -> str:
    """
    [URL Evaluator Agent] Fetches a specific job posting URL from the web, evaluates it
    against Fernando's CV with Gemini Structured Outputs, saves it to the Dashboard, and returns the report.
    """
    cv_text, profile_text, _ = load_cv_and_profile()
    raw = web_searcher.extract_job_from_url_sync(url)
    item = _persist_evaluated_job(raw, cv_text, profile_text, use_llm=True)
    if not item:
        return f"No se pudo guardar o analizar la URL {url}."

    eu = "🇪🇺 Europa" if item["is_europe"] else "🌍 Global"
    return (
        f"### Vacante Analizada y Guardada en Dashboard (ID: {item['id']})\n"
        f"- **Puesto:** {item['title']}\n"
        f"- **Empresa:** {item['company']}\n"
        f"- **Ubicación:** {item['location']} ({eu})\n"
        f"- **Match Score:** **{item['match_score']}/100**\n"
        f"- **Skills coincidentes:** {', '.join(item['matched_skills'])}\n"
        f"- **Evaluación Gemini:** {item['reasoning']}\n"
        f"- **URL:** {item['url']}"
    )


@tool
def tailor_cv_for_job(job_id: int) -> str:
    """
    [CV Strategist Agent] Generates tailored CV positioning, project angles, keywords,
    and recruiter outreach pitch for a saved job ID using Gemini.
    """
    session = SyncSessionLocal()
    try:
        job = session.execute(select(Job).where(Job.id == job_id)).scalar_one_or_none()
        if not job:
            return f"No se encontró la vacante con ID {job_id} en el Dashboard."

        cv_text, _, _ = load_cv_and_profile()
        result = gemini_service.tailor_cv_structured(
            cv_text=cv_text,
            job_title=job.title,
            job_company=job.company,
            job_domain=job.domain_category,
            job_description=job.description,
        )

        existing = session.execute(select(CVTailoring).where(CVTailoring.job_id == job.id)).scalar_one_or_none()
        if existing:
            existing.tailored_summary = result.tailored_summary
            existing.highlighted_projects_json = json.dumps(result.highlighted_projects)
            existing.emphasized_skills_json = json.dumps(result.key_skills_to_emphasize)
            existing.cover_letter_snippet = result.cover_letter_snippet
        else:
            session.add(
                CVTailoring(
                    job_id=job.id,
                    tailored_summary=result.tailored_summary,
                    highlighted_projects_json=json.dumps(result.highlighted_projects),
                    emphasized_skills_json=json.dumps(result.key_skills_to_emphasize),
                    cover_letter_snippet=result.cover_letter_snippet,
                )
            )
        session.commit()

        proj_md = "\n".join(
            [f"- **{p.get('name', 'Proyecto')}:** {p.get('angle', '')}" for p in result.highlighted_projects]
        )
        return (
            f"### Plan de Adaptación de CV — {job.title} ({job.company})\n\n"
            f"**1. Resumen Profesional Adaptado:**\n> {result.tailored_summary}\n\n"
            f"**2. Proyectos de Fernando a Destacar:**\n{proj_md}\n\n"
            f"**3. Keywords Clave:**\n`{', '.join(result.key_skills_to_emphasize)}`\n\n"
            f"**4. Pitch para Recruiter / Hiring Manager:**\n\"{result.recommended_pitch}\"\n\n"
            f"**5. Extracto de Carta / Outreach:**\n\"{result.cover_letter_snippet}\""
        )
    finally:
        session.close()


@tool
def trigger_daily_report_now() -> str:
    """
    [Daily Reporter Agent] Builds today's curated Robotics & Physical AI Europe job report
    and dispatches it immediately to connected Telegram / WhatsApp channels.
    """
    from backend.notifications.scheduler import daily_scheduler

    report_text, count = daily_scheduler.build_digest_text(use_gemini_intro=False)
    try:
        # Execute dispatch synchronously inside a dedicated thread if an event loop is already running
        import concurrent.futures
        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            delivery = pool.submit(
                lambda: asyncio.run(daily_scheduler.execute_and_send_report(trigger_type="chat", run_sweep_first=False))
            ).result(timeout=30)
        return (
            f"### Reporte Diario Generado (Estado: `{delivery['status']}`)\n"
            f"- Vacantes incluidas: **{delivery['jobs_included']}**\n"
            f"- Canales: `{json.dumps(delivery['channels'], ensure_ascii=False)}`\n\n"
            f"**Vista previa:**\n{delivery['report_preview'][:1200]}"
        )
    except Exception as e:
        return f"Reporte generado ({count} vacantes), pero hubo un error al despachar: {e}\n\n{report_text[:900]}"


MULTI_AGENT_TOOLS = [
    web_search_europe_jobs,
    query_saved_jobs,
    research_company,
    analyze_job_url,
    tailor_cv_for_job,
    trigger_daily_report_now,
]
