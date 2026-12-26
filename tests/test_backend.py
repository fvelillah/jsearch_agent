import asyncio
import pytest
from httpx import AsyncClient, ASGITransport
from backend.main import app

@pytest.mark.asyncio
async def test_health_check():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "healthy"
        assert "llm_router" in data

@pytest.mark.asyncio
async def test_model_config():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/config/models")
        assert res.status_code == 200
        data = res.json()
        assert "active_provider" in data
        assert "active_model_name" in data

@pytest.mark.asyncio
async def test_list_jobs():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/jobs?limit=10")
        assert res.status_code == 200
        jobs = res.json()
        assert isinstance(jobs, list)
        assert len(jobs) > 0
        job = jobs[0]
        assert "title" in job
        assert "company" in job
        assert "evaluation" in job
        assert job["evaluation"]["match_score"] >= 0

@pytest.mark.asyncio
async def test_job_detail_and_status():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # 1. Fetch first job
        jobs_res = await client.get("/api/jobs?limit=1")
        job_id = jobs_res.json()[0]["id"]

        # 2. Detail
        detail_res = await client.get(f"/api/jobs/{job_id}")
        assert detail_res.status_code == 200
        detail = detail_res.json()
        assert detail["id"] == job_id

        # 3. Patch status
        patch_res = await client.patch(f"/api/jobs/{job_id}/status", json={"status": "saved"})
        assert patch_res.status_code == 200
        assert patch_res.json()["new_status"] == "saved"

@pytest.mark.asyncio
async def test_cv_tailoring():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        jobs_res = await client.get("/api/jobs?limit=1")
        job_id = jobs_res.json()[0]["id"]

        tailor_res = await client.post(f"/api/jobs/{job_id}/tailor-cv")
        assert tailor_res.status_code == 200
        data = tailor_res.json()
        assert "result" in data
        assert len(data["result"]) > 50

@pytest.mark.asyncio
async def test_chat_endpoint():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/chat", json={"message": "Investiga Figure AI"})
        assert res.status_code == 200
        data = res.json()
        assert "reply" in data
        assert len(data["reply"]) > 20

