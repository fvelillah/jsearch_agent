import pytest
from httpx import ASGITransport, AsyncClient
from backend.database import init_db
from backend.gemini_client import extract_text_content, gemini_service
from backend.main import app
from backend.scrapers.ats_scraper import detect_europe_and_country, detect_internship
from backend.scrapers.web_search import is_valid_company_name, is_valid_job_url


def test_url_and_company_quality_gate():
    # Reject broken redirectors, directories, and aggregators
    assert is_valid_job_url("https://duckduckgo.com/go/v1/AbxvspSCkyUTay_UzAHk") is False
    assert is_valid_job_url("https://www.gradcracker.com/search/mechanical-manufacturing/mechatronics") is False
    assert is_valid_job_url("https://www.physicalai.jobs/locations/italy/torino") is False
    assert is_valid_job_url("https://www.totaljobs.com/jobs/robotics-intern/in-europe") is False
    assert is_valid_job_url("https://www.linkedin.com/jobs/software-engineer-intern-jobs") is False
    assert is_valid_job_url("https://jobs.ashbyhq.com/marsorobotics") is False  # Board root without job ID

    # Accept real individual company job postings
    assert is_valid_job_url("https://jobs.ashbyhq.com/sereact/a8755452-ace3-4d71-bdf1-4659feb43496") is True
    assert is_valid_job_url("https://boards.greenhouse.io/dexory/jobs/4567890") is True
    assert is_valid_job_url("https://jobs.lever.co/anybotics/12345-abcde") is True
    assert is_valid_job_url("https://sewts.jobs.personio.de/job/123456") is True

    # Company name validation
    assert is_valid_company_name("Duckduckgo") is False
    assert is_valid_company_name("17 ottobre 2026 | Indeed") is False
    assert is_valid_company_name("Jobteaser") is False
    assert is_valid_company_name("ANYbotics") is True
    assert is_valid_company_name("Sereact") is True
    assert is_valid_company_name("sewts") is True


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
