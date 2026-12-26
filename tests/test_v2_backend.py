import pytest
from httpx import ASGITransport, AsyncClient
from backend.database import init_db
from backend.gemini_client import extract_text_content, gemini_service
from backend.main import app
from backend.scrapers.ats_scraper import detect_europe_and_country, detect_internship


def test_europe_and_internship_detection():
    is_eu, country = detect_europe_and_country("Zurich, Switzerland")
    assert is_eu is True
    assert "Switzerland" in country

    is_eu2, country2 = detect_europe_and_country("Turin, Italy")
    assert is_eu2 is True
    assert "Italy" in country2

    is_eu3, country3 = detect_europe_and_country("San Francisco, CA, USA")
    assert is_eu3 is False
    assert country3 == "USA"

    assert detect_internship("Robotics Software Engineering Intern - Summer 2027") is True
    assert detect_internship("Werkstudent Physical AI & ROS2") is True
    assert detect_internship("Senior Robotics Control Engineer") is False


def test_gemini_content_block_extractor():
    assert extract_text_content("hola mundo") == "hola mundo"
    blocks = [{"type": "text", "text": "Hola "}, {"type": "text", "text": "Europa"}]
    assert extract_text_content(blocks) == "Hola Europa"
    assert extract_text_content(None) == ""


def test_gemini_only_no_local_models():
    status = gemini_service.get_status()
    assert status["provider"] == "google_gemini"
    assert "ollama" not in str(status).lower()


@pytest.mark.asyncio
async def test_api_health_and_configs():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["version"] == "2.0.0"
        assert body["gemini"]["provider"] == "google_gemini"
        assert "telegram" in body["messaging"]
        assert "whatsapp" in body["messaging"]
        assert "enabled" in body["scheduler"]

        stats_res = await client.get("/api/stats")
        assert stats_res.status_code == 200
        assert "europe_jobs" in stats_res.json()

        prev_res = await client.get("/api/reports/preview")
        assert prev_res.status_code == 200
        assert "report_preview" in prev_res.json()


@pytest.mark.asyncio
async def test_scheduler_update_and_report_preview_only():
    await init_db()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        upd = await client.post(
            "/api/config/scheduler",
            json={"enabled": False, "time": "08:30", "timezone": "Europe/Rome", "europe_only": True, "min_score": 70},
        )
        assert upd.status_code == 200
        assert upd.json()["config"]["time"] == "08:30"

        rep = await client.post("/api/reports/send-now?run_sweep_first=false")
        assert rep.status_code == 200
        data = rep.json()
        assert data["status"] in ("preview_only", "sent", "partial", "failed")
        assert "report_preview" in data

        hist = await client.get("/api/reports/history")
        assert hist.status_code == 200
        assert len(hist.json()) >= 1
