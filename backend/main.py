import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import desc, func, or_, select
from backend.agent.multi_agent import discovery_pipeline, stream_multi_agent_chat
from backend.agent.tools import (
    analyze_job_url,
    load_cv_and_profile,
    tailor_cv_for_job,
    web_search_europe_jobs,
)
from backend.config import settings
from backend.database import AsyncSessionLocal, init_db
from backend.gemini_client import gemini_service
from backend.models import (
    AnalyzeUrlRequest,
    ChatRequest,
    CVTailoring,
    DashboardStats,
    Evaluation,
    EvaluationOut,
    GeminiConfigUpdate,
    Job,
    JobDetailOut,
    JobOut,
    MessagingConfigUpdate,
    SchedulerConfigUpdate,
    StatusUpdateInput,
    SweepRequest,
    WebSearchRequest,
)
from backend.notifications.dispatcher import dispatcher
from backend.notifications.scheduler import daily_scheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("jsearch.v2")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting jsearch agent v2 (Gemini-only, Europe-first, Telegram/WhatsApp)...")
    await init_db()
    daily_scheduler.start()
    yield
    daily_scheduler.shutdown()
    logger.info("jsearch agent v2 stopped.")


app = FastAPI(
    title="jsearch agent v2 API",
    description="Gemini-Only Multi-Agent Job Hunter for Robotics & Physical AI in Europe with Daily Telegram/WhatsApp Reports",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ==========================================
# HEALTH & DASHBOARD KPIs
# ==========================================
@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "version": "2.0.0",
        "gemini": gemini_service.get_status(),
        "messaging": dispatcher.get_config_status(),
        "scheduler": daily_scheduler.get_status(),
    }


@app.get("/api/stats", response_model=DashboardStats)
async def get_dashboard_stats():
    async with AsyncSessionLocal() as session:
        total = (await session.execute(select(func.count(Job.id)).where(Job.status != "rejected"))).scalar() or 0
        eu = (
            await session.execute(
                select(func.count(Job.id)).where(Job.status != "rejected", Job.is_europe == True)  # noqa: E712
            )
        ).scalar() or 0
        high_match = (
            await session.execute(
                select(func.count(Job.id))
                .join(Evaluation, Job.id == Evaluation.job_id)
                .where(Job.status != "rejected", Evaluation.match_score >= 80)
            )
        ).scalar() or 0
        interns = (
            await session.execute(
                select(func.count(Job.id)).where(Job.status != "rejected", Job.is_internship == True)  # noqa: E712
            )
        ).scalar() or 0
        saved_applied = (
            await session.execute(
                select(func.count(Job.id)).where(Job.status.in_(["saved", "applied", "interviewing"]))
            )
        ).scalar() or 0
        avg_score = (
            await session.execute(
                select(func.avg(Evaluation.match_score))
                .join(Job, Job.id == Evaluation.job_id)
                .where(Job.status != "rejected")
            )
        ).scalar() or 0.0

        return DashboardStats(
            total_jobs=total,
            europe_jobs=eu,
            high_match_jobs=high_match,
            internship_jobs=interns,
            saved_or_applied=saved_applied,
            avg_match_score=round(float(avg_score), 1),
        )


@app.get("/api/profile")
async def get_profile():
    cv_text, _, profile_dict = load_cv_and_profile()
    return {"cv_markdown": cv_text, "profile": profile_dict}


# ==========================================
# GOOGLE GEMINI CONFIGURATION (ONLY LLM)
# ==========================================
@app.get("/api/config/gemini")
async def get_gemini_config():
    return gemini_service.get_status()


@app.post("/api/config/gemini")
async def update_gemini_config(payload: GeminiConfigUpdate):
    status = gemini_service.update_config(
        auth_mode=payload.auth_mode,
        api_key=payload.api_key,
        model_name=payload.model_name,
        use_search_grounding=payload.use_search_grounding,
        cloud_project=payload.cloud_project,
        cloud_location=payload.cloud_location,
    )
    return {"message": "Configuración de Google Gemini actualizada", "config": status}


@app.post("/api/config/gemini/test")
async def test_gemini_connection():
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(None, gemini_service.test_connection)


# ==========================================
# TELEGRAM & WHATSAPP CONFIGURATION
# ==========================================
@app.get("/api/config/messaging")
async def get_messaging_config():
    return dispatcher.get_config_status()


@app.post("/api/config/messaging")
async def update_messaging_config(payload: MessagingConfigUpdate):
    status = dispatcher.update_config(payload.model_dump(exclude_none=True))
    return {"message": "Configuración de mensajería guardada", "config": status}


@app.post("/api/config/messaging/telegram/detect-chat-id")
async def detect_telegram_chat_id(bot_token: Optional[str] = Query(None)):
    return await dispatcher.detect_telegram_chat_id(bot_token_override=bot_token)


@app.post("/api/config/messaging/test/{channel}")
async def test_messaging_channel(channel: str):
    from backend.config import save_runtime_overrides

    test_msg = (
        "✅ jsearch agent v2 conectado correctamente!\n"
        "Recibirás tu reporte diario de ofertas de Robótica y Physical AI en Europa por este canal."
    )
    if channel == "telegram":
        res = await dispatcher.send_telegram(test_msg)
        if res.get("ok"):
            save_runtime_overrides({"TELEGRAM_ENABLED": True})
        return res
    if channel == "whatsapp":
        res = await dispatcher.send_whatsapp(test_msg)
        if res.get("ok"):
            save_runtime_overrides({"WHATSAPP_ENABLED": True})
        return res
    raise HTTPException(status_code=400, detail="Canal inválido (usa 'telegram' o 'whatsapp')")


# ==========================================
# DAILY AUTOMATED REPORT SCHEDULER
# ==========================================
@app.get("/api/config/scheduler")
async def get_scheduler_config():
    return daily_scheduler.get_status()


@app.post("/api/config/scheduler")
async def update_scheduler_config(payload: SchedulerConfigUpdate):
    status = daily_scheduler.update_config(payload.model_dump(exclude_none=True))
    return {"message": "Programación de reporte diario actualizada", "config": status}


@app.get("/api/reports/preview")
async def preview_daily_report(
    europe_only: Optional[bool] = Query(None),
    min_score: Optional[int] = Query(None),
):
    text, count = daily_scheduler.build_digest_text(
        europe_only=europe_only,
        min_score=min_score,
        use_gemini_intro=False,
    )
    return {"jobs_included": count, "report_preview": text}


@app.post("/api/reports/send-now")
async def send_report_now(run_sweep_first: bool = Query(False)):
    return await daily_scheduler.execute_and_send_report(
        trigger_type="manual",
        run_sweep_first=run_sweep_first,
    )


@app.get("/api/reports/history")
async def get_report_history(limit: int = Query(15, ge=1, le=50)):
    return daily_scheduler.get_report_history(limit=limit)


# ==========================================
# JOBS, SWEEPS & LIVE INTERNET SEARCH
# ==========================================
@app.get("/api/jobs", response_model=List[JobOut])
async def list_jobs(
    search: Optional[str] = Query(None),
    min_score: int = Query(0, ge=0, le=100),
    domain: Optional[str] = Query(None),
    company_tier: Optional[str] = Query(None),
    location_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    europe_only: bool = Query(False),
    internships_only: bool = Query(False),
    limit: int = Query(150, ge=1, le=300),
    offset: int = Query(0, ge=0),
):
    async with AsyncSessionLocal() as session:
        stmt = select(Job, Evaluation).outerjoin(Evaluation, Job.id == Evaluation.job_id)
        conds = []
        if min_score > 0:
            conds.append(Evaluation.match_score >= min_score)
        if domain and domain != "All":
            conds.append(Job.domain_category == domain)
        if company_tier and company_tier != "All":
            conds.append(Job.company_tier == company_tier)
        if location_type and location_type != "All":
            conds.append(Job.location_type == location_type)
        if status and status != "All":
            conds.append(Job.status == status)
        if europe_only:
            conds.append(Job.is_europe == True)  # noqa: E712
        if internships_only:
            conds.append(Job.is_internship == True)  # noqa: E712
        if search:
            pat = f"%{search}%"
            conds.append(
                or_(
                    Job.title.ilike(pat),
                    Job.company.ilike(pat),
                    Job.location.ilike(pat),
                    Job.description.ilike(pat),
                    Evaluation.matched_skills_json.ilike(pat),
                )
            )
        if conds:
            stmt = stmt.where(*conds)

        stmt = (
            stmt.order_by(desc(Job.is_europe), desc(Evaluation.match_score), desc(Job.created_at))
            .offset(offset)
            .limit(limit)
        )
        rows = (await session.execute(stmt)).all()

        out: List[JobOut] = []
        for job_row, eval_row in rows:
            ev_out = None
            if eval_row:
                ev_out = EvaluationOut(
                    match_score=eval_row.match_score,
                    domain_category=eval_row.domain_category,
                    seniority_fit=eval_row.seniority_fit,
                    matched_skills=eval_row.matched_skills,
                    missing_skills=eval_row.missing_skills,
                    red_flags=eval_row.red_flags,
                    reasoning_summary=eval_row.reasoning_summary,
                    evaluated_by=eval_row.evaluated_by or "gemini",
                )
            out.append(
                JobOut(
                    id=job_row.id,
                    title=job_row.title,
                    company=job_row.company,
                    company_tier=job_row.company_tier,
                    domain_category=job_row.domain_category,
                    location=job_row.location,
                    location_type=job_row.location_type,
                    country_region=job_row.country_region or "Europe",
                    is_europe=bool(job_row.is_europe),
                    is_internship=bool(job_row.is_internship),
                    url=job_row.url,
                    source=job_row.source,
                    description=job_row.description,
                    status=job_row.status,
                    created_at=job_row.created_at,
                    evaluation=ev_out,
                )
            )
        return out


@app.get("/api/jobs/{job_id}", response_model=JobDetailOut)
async def get_job_detail(job_id: int):
    async with AsyncSessionLocal() as session:
        stmt = (
            select(Job, Evaluation, CVTailoring)
            .outerjoin(Evaluation, Job.id == Evaluation.job_id)
            .outerjoin(CVTailoring, Job.id == CVTailoring.job_id)
            .where(Job.id == job_id)
        )
        row = (await session.execute(stmt)).first()
        if not row:
            raise HTTPException(status_code=404, detail="Vacante no encontrada")

        job_row, eval_row, tailor_row = row
        ev_out = None
        if eval_row:
            ev_out = EvaluationOut(
                match_score=eval_row.match_score,
                domain_category=eval_row.domain_category,
                seniority_fit=eval_row.seniority_fit,
                matched_skills=eval_row.matched_skills,
                missing_skills=eval_row.missing_skills,
                red_flags=eval_row.red_flags,
                reasoning_summary=eval_row.reasoning_summary,
                evaluated_by=eval_row.evaluated_by or "gemini",
            )
        tailor_out = None
        if tailor_row:
            tailor_out = {
                "tailored_summary": tailor_row.tailored_summary,
                "highlighted_projects": json.loads(tailor_row.highlighted_projects_json or "[]"),
                "emphasized_skills": json.loads(tailor_row.emphasized_skills_json or "[]"),
                "cover_letter_snippet": tailor_row.cover_letter_snippet,
            }

        return JobDetailOut(
            id=job_row.id,
            title=job_row.title,
            company=job_row.company,
            company_tier=job_row.company_tier,
            domain_category=job_row.domain_category,
            location=job_row.location,
            location_type=job_row.location_type,
            country_region=job_row.country_region or "Europe",
            is_europe=bool(job_row.is_europe),
            is_internship=bool(job_row.is_internship),
            url=job_row.url,
            source=job_row.source,
            description=job_row.description,
            status=job_row.status,
            created_at=job_row.created_at,
            evaluation=ev_out,
            cv_tailoring=tailor_out,
        )


@app.patch("/api/jobs/{job_id}/status")
async def update_job_status(job_id: int, payload: StatusUpdateInput):
    async with AsyncSessionLocal() as session:
        job = (await session.execute(select(Job).where(Job.id == job_id))).scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Vacante no encontrada")
        job.status = payload.status.value
        await session.commit()
        return {"message": "Estado actualizado", "job_id": job_id, "new_status": job.status}


sweep_lock = asyncio.Lock()


@app.post("/api/jobs/sweep")
async def trigger_sweep(payload: Optional[SweepRequest] = None):
    if sweep_lock.locked():
        return {"status": "busy", "message": "Ya hay un barrido en ejecución. Espera unos segundos.", "jobs_found": 0, "jobs_added": 0}
    req = payload or SweepRequest()
    async with sweep_lock:
        return await discovery_pipeline.run_sweep(
            europe_only=req.europe_only,
            include_web_search=req.include_web_search,
            max_new_jobs=req.max_new_jobs,
        )


@app.post("/api/jobs/web-search")
async def live_web_search(payload: WebSearchRequest):
    loop = asyncio.get_event_loop()
    result_text = await loop.run_in_executor(
        None,
        lambda: web_search_europe_jobs.invoke({
            "query": payload.query,
            "location": payload.location,
            "max_results": payload.max_results,
        }),
    )
    return {"message": "Búsqueda web completada", "result": result_text}


@app.post("/api/jobs/analyze-url")
async def analyze_url_endpoint(payload: AnalyzeUrlRequest):
    loop = asyncio.get_event_loop()
    try:
        result_text = await loop.run_in_executor(None, lambda: analyze_job_url.invoke({"url": payload.url}))
        return {"message": "URL analizada y guardada", "result": result_text}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/jobs/cleanup")
async def cleanup_invalid_jobs():
    """Removes any non-company, aggregator, or broken-link rows from SQLite and Qdrant."""
    from backend.database import COLLECTION_NAME, get_qdrant_client
    from backend.scrapers.web_search import is_valid_company_name, is_valid_job_url

    removed_ids: List[int] = []
    async with AsyncSessionLocal() as session:
        all_jobs = (await session.execute(select(Job))).scalars().all()
        for j in all_jobs:
            if not is_valid_job_url(j.url) or not is_valid_company_name(j.company):
                removed_ids.append(j.id)
                await session.delete(j)
        await session.commit()

    if removed_ids:
        try:
            qclient = get_qdrant_client()
            qclient.delete(collection_name=COLLECTION_NAME, points_selector=removed_ids)
        except Exception as e:
            logger.warning(f"Qdrant cleanup notice: {e}")

    return {"removed_count": len(removed_ids), "removed_ids": removed_ids}


@app.post("/api/jobs/{job_id}/tailor-cv")
async def tailor_cv_endpoint(job_id: int):
    loop = asyncio.get_event_loop()
    result_text = await loop.run_in_executor(None, lambda: tailor_cv_for_job.invoke({"job_id": job_id}))
    return {"message": "Recomendaciones generadas", "result": result_text}


# ==========================================
# MULTI-AGENT CHAT (SSE STREAMING & REST)
# ==========================================
@app.get("/api/chat/stream")
async def chat_stream_endpoint(
    message: str = Query(...),
    active_job_id: Optional[int] = Query(None),
):
    async def event_gen():
        try:
            async for event in stream_multi_agent_chat(message=message, history=[], active_job_id=active_job_id):
                yield {"event": "message", "data": json.dumps(event, ensure_ascii=False)}
        except Exception as e:
            logger.error(f"SSE stream error: {e}")
            yield {"event": "message", "data": json.dumps({"type": "error", "message": str(e)})}

    return EventSourceResponse(event_gen())


@app.post("/api/chat")
async def chat_rest_endpoint(payload: ChatRequest):
    chunks: List[str] = []
    tools_run: List[str] = []
    async for event in stream_multi_agent_chat(
        message=payload.message,
        history=[],
        active_job_id=payload.active_job_id,
    ):
        if event.get("type") == "content_chunk":
            chunks.append(event.get("chunk", ""))
        elif event.get("type") == "tool_start":
            tools_run.append(event.get("tool", ""))

    return {"reply": "".join(chunks), "tools_executed": tools_run}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host=settings.APP_HOST, port=settings.APP_PORT, reload=True)
