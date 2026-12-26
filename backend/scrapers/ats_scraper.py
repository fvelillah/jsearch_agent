import asyncio
import hashlib
import logging
import re
from typing import Any, Dict, List, Optional
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def clean_html(html_content: str) -> str:
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.decompose()
    text = soup.get_text(separator="\n")
    # Clean whitespace
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def generate_content_hash(company: str, title: str, location: str) -> str:
    norm = f"{company.strip().lower()}_{title.strip().lower()}_{location.strip().lower()}"
    return hashlib.md5(norm.encode("utf-8")).hexdigest()


class ATSScraper:
    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36"
        }

    async def fetch_greenhouse_board(self, board_token: str, company_name: Optional[str] = None) -> List[Dict[str, Any]]:
        display_name = company_name or board_token.replace("-", " ").title()
        url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
        jobs = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.warning(f"Greenhouse board {board_token} returned status {res.status_code}")
                    return []
                data = res.json()
                items = data.get("jobs", [])

                for item in items:
                    title = item.get("title", "").strip()
                    loc_obj = item.get("location", {})
                    location = loc_obj.get("name", "Remote") if isinstance(loc_obj, dict) else str(loc_obj)
                    job_url = item.get("absolute_url", "")
                    content_html = item.get("content", "")
                    clean_desc = clean_html(content_html)

                    # Determine location type
                    loc_lower = location.lower()
                    if "remote" in loc_lower:
                        loc_type = "Remote"
                    elif "hybrid" in loc_lower:
                        loc_type = "Hybrid"
                    else:
                        loc_type = "Onsite"

                    content_hash = generate_content_hash(display_name, title, location)

                    jobs.append({
                        "content_hash": content_hash,
                        "title": title,
                        "company": display_name,
                        "location": location,
                        "location_type": loc_type,
                        "url": job_url,
                        "source": "greenhouse",
                        "description": clean_desc or f"Job position: {title} at {display_name}",
                        "raw_html": content_html,
                    })
        except Exception as e:
            logger.error(f"Error fetching Greenhouse board {board_token}: {e}")

        return jobs

    async def fetch_lever_board(self, company_token: str, company_name: Optional[str] = None) -> List[Dict[str, Any]]:
        display_name = company_name or company_token.replace("-", " ").title()
        url = f"https://api.lever.co/v0/postings/{company_token}?mode=json"
        jobs = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.warning(f"Lever board {company_token} returned status {res.status_code}")
                    return []
                items = res.json()
                if not isinstance(items, list):
                    return []

                for item in items:
                    title = item.get("text", "").strip()
                    categories = item.get("categories", {}) or {}
                    location = categories.get("location", "Remote") or "Remote"
                    commitment = categories.get("commitment", "")
                    job_url = item.get("hostedUrl", "")
                    desc_plain = item.get("descriptionPlain", "")
                    desc_html = item.get("description", "")

                    clean_desc = desc_plain or clean_html(desc_html)

                    loc_lower = f"{location} {commitment}".lower()
                    if "remote" in loc_lower:
                        loc_type = "Remote"
                    elif "hybrid" in loc_lower:
                        loc_type = "Hybrid"
                    else:
                        loc_type = "Onsite"

                    content_hash = generate_content_hash(display_name, title, location)

                    jobs.append({
                        "content_hash": content_hash,
                        "title": title,
                        "company": display_name,
                        "location": location,
                        "location_type": loc_type,
                        "url": job_url,
                        "source": "lever",
                        "description": clean_desc or f"Job position: {title} at {display_name}",
                        "raw_html": desc_html,
                    })
        except Exception as e:
            logger.error(f"Error fetching Lever board {company_token}: {e}")

        return jobs

    async def fetch_ashby_board(self, board_token: str, company_name: Optional[str] = None) -> List[Dict[str, Any]]:
        display_name = company_name or board_token.replace("-", " ").title()
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board_token}"
        jobs = []

        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.warning(f"Ashby board {board_token} returned status {res.status_code}")
                    return []
                data = res.json()
                items = data.get("jobs", [])

                for item in items:
                    title = item.get("title", "").strip()
                    location = item.get("location", "Remote") or "Remote"
                    is_remote = item.get("isRemote", False)
                    job_url = item.get("jobUrl", "")
                    desc_html = item.get("descriptionHtml", "")
                    clean_desc = clean_html(desc_html)

                    loc_type = "Remote" if is_remote or "remote" in location.lower() else "Onsite"

                    content_hash = generate_content_hash(display_name, title, location)

                    jobs.append({
                        "content_hash": content_hash,
                        "title": title,
                        "company": display_name,
                        "location": location,
                        "location_type": loc_type,
                        "url": job_url,
                        "source": "ashby",
                        "description": clean_desc or f"Job position: {title} at {display_name}",
                        "raw_html": desc_html,
                    })
        except Exception as e:
            logger.error(f"Error fetching Ashby board {board_token}: {e}")

        return jobs

    async def sweep_all_seed_boards(self, profile: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Runs concurrent fetches across all seed greenhouse, lever, and ashby boards.
        """
        seed = profile.get("seed_companies", {})
        greenhouse_boards = seed.get("greenhouse_boards", [
            "figureai", "bostondynamics", "agilityrobotics", "sanctuaryai", "skildai", "waymo"
        ])
        ashby_boards = seed.get("ashby_boards", [
            "physicalintelligence", "1x"
        ])
        lever_boards = seed.get("lever_boards", [])

        tasks = []
        for b in greenhouse_boards:
            tasks.append(self.fetch_greenhouse_board(b))
        for b in ashby_boards:
            tasks.append(self.fetch_ashby_board(b))
        for b in lever_boards:
            tasks.append(self.fetch_lever_board(b))

        results = await asyncio.gather(*tasks, return_exceptions=True)

        all_jobs = []
        for r in results:
            if isinstance(r, list):
                all_jobs.extend(r)
            elif isinstance(r, Exception):
                logger.error(f"Exception during board scrape: {r}")

        logger.info(f"ATS sweep finished: found {len(all_jobs)} candidate jobs across {len(tasks)} boards.")
        return all_jobs


ats_scraper = ATSScraper()

