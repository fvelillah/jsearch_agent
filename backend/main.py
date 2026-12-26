import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional
import yaml
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sse_starlette.sse import EventSourceResponse
from sqlalchemy import desc, or_, select
from backend.agent.graph import stream_chat_response
from backend.agent.nodes import sweep_pipeline
from backend.agent.tools import (
    analyze_specific_job_url,
    load_cv_and_profile,
    tailor_cv_for_job,
)
from backend.config import CV_PATH, PROFILE_PATH, settings
from backend.database import AsyncSessionLocal, init_db
from backend.llm_router import router
from backend.models import (
    AnalyzeUrlRequest,
    ChatMessage,
    ChatRequest,
    CVTailoring,
    Evaluation,
    EvaluationOut,
    Job,
    JobDetailOut,
    JobOut,
    ModelConfigResponse,
    ModelConfigUpdate,
    StatusUpdateInput,
    SweepTriggerResponse,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("jsearch.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Initializing jsearch agent backend...")
    await init_db()
    yield
    logger.info("Shutting down jsearch agent backend...")


app = FastAPI(
    title="jsearch agent API",
    description="Autonomous Agentic Job Hunter for Physical AI, Robotics & Cyber-Physical Systems",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
async def health_check():
    status = router.get_status()
    return {
        "status": "healthy",
        "llm_router": status,
        "database": "sqlite_connected",
    }


@app.get("/api/config/models", response_model=ModelConfigResponse)
async def get_model_config():
    status = router.get_status()
    return ModelConfigResponse(
        active_provider=status["active_provider"],
        active_model_name=status["active_model_name"],
        ollama_online=status["ollama_online"],
        ollama_models=status["ollama_models"],
        api_providers_available=status["api_providers_available"],
    )


@app.post("/api/config/models")
async def update_model_config(payload: ModelConfigUpdate):
    router.set_config(provider=payload.provider, model_name=payload.model_name)
    return {"message": "Model configuration updated", "config": router.get_status()}


@app.get("/api/profile")
async def get_profile_data():
    cv_text, profile_text, profile_dict = load_cv_and_profile()
    return {
        "cv_markdown": cv_text,
        "profile": profile_dict,
    }


@app.get("/api/jobs")
async def list_jobs(
    search: Optional[str] = Query(None),
    min_score: int = Query(0, ge=0, le=100),
    domain: Optional[str] = Query(None),
    company_tier: Optional[str] = Query(None),
    location_type: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    async with AsyncSessionLocal() as session:
        stmt = (
            select(Job, Evaluation)
            .outerjoin(Evaluation, Job.id == Evaluation.job_id)
        )

        conditions = []
        if min_score > 0:
            conditions.append(Evaluation.match_score >= min_score)
        if domain and domain != "All":
            conditions.append(Job.domain_category == domain)
        if company_tier and company_tier != "All":
            conditions.append(Job.company_tier == company_tier)
        if location_type and location_type != "All":
            conditions.append(Job.location_type == location_type)
        if status and status != "All":
            conditions.append(Job.status == status)
        if search:
            search_pattern = f"%{search}%"
            conditions.append(
                or_(
                    Job.title.ilike(search_pattern),
                    Job.company.ilike(search_pattern),
                    Job.description.ilike(search_pattern),
                    Evaluation.matched_skills_json.ilike(search_pattern),
                )
            )

        if conditions:
            stmt = stmt.where(*conditions)

        # Sort by match score descending, then by created_at descending
        stmt = stmt.order_by(desc(Evaluation.match_score), desc(Job.created_at)).offset(offset).limit(limit)

        result = await session.execute(stmt)
        rows = result.all()

        output = []
        for job_row, eval_row in rows:
            evaluation_out = None
            if eval_row:
                evaluation_out = EvaluationOut(
                    match_score=eval_row.match_score,
                    domain_category=eval_row.domain_category,
                    seniority_fit=eval_row.seniority_fit,
                    matched_skills=eval_row.matched_skills,
                    missing_skills=eval_row.missing_skills,
                    red_flags=eval_row.red_flags,
                    reasoning_summary=eval_row.reasoning_summary,
                )

            output.append(
                JobOut(
                    id=job_row.id,
                    title=job_row.title,
                    company=job_row.company,
                    company_tier=job_row.company_tier,
                    domain_category=job_row.domain_category,
                    location=job_row.location,
                    location_type=job_row.location_type,
                    url=job_row.url,
                    source=job_row.source,
                    description=job_row.description,
                    status=job_row.status,
                    created_at=job_row.created_at,
                    evaluation=evaluation_out,
                )
            )

        return output


@app.get("/api/jobs/{job_id}", response_model=JobDetailOut)
async def get_job_detail(job_id: int):
    async with AsyncSessionLocal() as session:
        stmt = (
            select(Job, Evaluation, CVTailoring)
            .outerjoin(Evaluation, Job.id == Evaluation.job_id)
            .outerjoin(CVTailoring, Job.id == CVTailoring.job_id)
            .where(Job.id == job_id)
        )
        result = await session.execute(stmt)
        row = result.first()
        if not row:
            raise HTTPException(status_code=404, detail="Job not found")

        job_row, eval_row, tailor_row = row

        eval_out = None
        if eval_row:
            eval_out = EvaluationOut(
                match_score=eval_row.match_score,
                domain_category=eval_row.domain_category,
                seniority_fit=eval_row.seniority_fit,
                matched_skills=eval_row.matched_skills,
                missing_skills=eval_row.missing_skills,
                red_flags=eval_row.red_flags,
                reasoning_summary=eval_row.reasoning_summary,
            )

        tailor_out = None
        if tailor_row:
            try:
                projects = json.loads(tailor_row.highlighted_projects_json or "[]")
                skills = json.loads(tailor_row.emphasized_skills_json or "[]")
            except Exception:
                projects, skills = [], []
            tailor_out = {
                "tailored_summary": tailor_row.tailored_summary,
                "highlighted_projects": projects,
                "emphasized_skills": skills,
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
            url=job_row.url,
            source=job_row.source,
            description=job_row.description,
            status=job_row.status,
            created_at=job_row.created_at,
            evaluation=eval_out,
            cv_tailoring=tailor_out,
        )


@app.patch("/api/jobs/{job_id}/status")
async def update_job_status(job_id: int, payload: StatusUpdateInput):
    async with AsyncSessionLocal() as session:
        stmt = select(Job).where(Job.id == job_id)
        res = await session.execute(stmt)
        job = res.scalar_one_or_none()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")

        job.status = payload.status.value
        await session.commit()
        return {"message": "Status updated successfully", "job_id": job_id, "new_status": job.status}


# Global lock to avoid overlapping sweeps
sweep_lock = asyncio.Lock()


@app.post("/api/jobs/trigger-sweep", response_model=SweepTriggerResponse)
async def trigger_sweep():
    if sweep_lock.locked():
        return SweepTriggerResponse(
            status="busy",
            message="Un barrido ya se encuentra en ejecución activa. Por favor espera a que termine.",
            jobs_found=0,
            jobs_added=0,
        )

    async with sweep_lock:
        res = await sweep_pipeline.run_discovery_sweep()
        return SweepTriggerResponse(
            status=res["status"],
            message=res["message"],
            jobs_found=res.get("jobs_found", 0),
            jobs_added=res.get("jobs_added", 0),
        )


@app.post("/api/jobs/analyze-url")
async def analyze_url_endpoint(payload: AnalyzeUrlRequest):
    result_text = analyze_specific_job_url.invoke({"url": payload.url})
    return {"message": "Job URL analyzed", "result": result_text}


@app.post("/api/jobs/{job_id}/tailor-cv")
async def tailor_cv_endpoint(job_id: int):
    result_text = tailor_cv_for_job.invoke({"job_id": job_id})
    return {"message": "CV tailoring completed", "result": result_text}


@app.get("/api/chat/stream")
async def chat_stream_endpoint(
    message: str = Query(...),
    session_id: str = Query("default"),
    active_job_id: Optional[int] = Query(None)
):
    """
    Server-Sent Events endpoint streaming the agent tokens and tool events in real time.
    """
    async def event_generator():
        try:
            async for event in stream_chat_response(
                message=message,
                history=[],
                active_job_id=active_job_id
            ):
                yield {
                    "event": "message",
                    "data": json.dumps(event)
                }
        except Exception as e:
            logger.error(f"SSE error: {e}")
            yield {
                "event": "message",
                "data": json.dumps({"type": "error", "message": str(e)})
            }

    return EventSourceResponse(event_generator())


@app.post("/api/chat")
async def chat_standard_endpoint(payload: ChatRequest):
    chunks = []
    tools_executed = []
    async for event in stream_chat_response(
        message=payload.message,
        history=[],
        active_job_id=payload.active_job_id
    ):
        if event.get("type") == "content_chunk":
            chunks.append(event.get("chunk", ""))
        elif event.get("type") == "tool_start":
            tools_executed.append(event.get("tool"))

    return {
        "reply": "".join(chunks),
        "tools_executed": tools_executed
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)

