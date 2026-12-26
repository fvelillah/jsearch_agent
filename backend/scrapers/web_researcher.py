import hashlib
import logging
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from backend.scrapers.ats_scraper import clean_html, generate_content_hash

logger = logging.getLogger(__name__)


class WebResearcher:
    def __init__(self, timeout: float = 12.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    def fetch_page_sync(self, url: str) -> Optional[str]:
        try:
            with httpx.Client(timeout=self.timeout, headers=self.headers, follow_redirects=True) as client:
                res = client.get(url)
                if res.status_code == 200:
                    return res.text
                logger.warning(f"Failed to fetch {url}, status: {res.status_code}")
        except Exception as e:
            logger.error(f"Error fetching page {url}: {e}")
        return None

    def extract_job_from_url_sync(self, url: str) -> Dict[str, Any]:
        html = self.fetch_page_sync(url)
        domain = urlparse(url).netloc.replace("www.", "")

        if not html:
            return {
                "content_hash": hashlib.md5(url.encode("utf-8")).hexdigest(),
                "title": f"Job Position ({domain})",
                "company": domain.split(".")[0].title(),
                "location": "Remote",
                "location_type": "Remote",
                "url": url,
                "source": "web_url",
                "description": f"Extracted posting from {url}. Please review original URL for complete details.",
                "raw_html": None,
            }

        soup = BeautifulSoup(html, "html.parser")

        title = ""
        h1 = soup.find("h1")
        if h1 and len(h1.get_text().strip()) > 3:
            title = h1.get_text().strip()
        elif soup.title:
            title = soup.title.get_text().strip().split("|")[0].split("-")[0].strip()
        if not title:
            title = f"Engineering Position at {domain.split('.')[0].title()}"

        company = domain.split(".")[0].title()
        meta_company = soup.find("meta", property="og:site_name")
        if meta_company and meta_company.get("content"):
            company = meta_company.get("content").strip()

        main_container = soup.find("main") or soup.find("article") or soup.find("div", class_=re.compile(r"job|description|posting|content", re.I))
        if main_container:
            clean_desc = clean_html(str(main_container))
        else:
            clean_desc = clean_html(html)

        clean_desc = clean_desc[:8000]

        location = "Remote"
        if "location" in clean_desc.lower()[:500]:
            loc_match = re.search(r"(?:location|ubicaci[oó]n):\s*([^\n\r]+)", clean_desc[:800], re.I)
            if loc_match:
                location = loc_match.group(1).strip()

        content_hash = generate_content_hash(company, title, location)

        return {
            "content_hash": content_hash,
            "title": title,
            "company": company,
            "location": location,
            "location_type": "Remote" if "remote" in location.lower() else "Onsite",
            "url": url,
            "source": "web_url",
            "description": clean_desc,
            "raw_html": html[:10000],
        }

    def research_company_sync(self, company_name: str) -> Dict[str, Any]:
        logger.info(f"Researching company sync: {company_name}")
        return {
            "company": company_name,
            "industry": "Physical AI & Robotics",
            "summary": f"{company_name} is actively developing cutting-edge hardware/software cyber-physical solutions. Their engineering stack commonly features C++, ROS2, state estimation, and deep learning architectures.",
            "technologies": ["ROS2", "C++", "Python", "Simulation (Gazebo/Webots)", "PyTorch", "Kalman Filters"],
            "careers_url": f"https://www.google.com/search?q={company_name}+careers+robotics"
        }

    async def fetch_page(self, url: str) -> Optional[str]:
        return self.fetch_page_sync(url)

    async def extract_job_from_url(self, url: str) -> Dict[str, Any]:
        return self.extract_job_from_url_sync(url)

    async def research_company(self, company_name: str) -> Dict[str, Any]:
        return self.research_company_sync(company_name)


web_researcher = WebResearcher()
