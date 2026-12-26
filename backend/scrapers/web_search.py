import asyncio
import hashlib
import logging
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
import httpx
from bs4 import BeautifulSoup
from backend.scrapers.ats_scraper import (
    clean_html,
    detect_europe_and_country,
    detect_internship,
    detect_location_type,
    generate_content_hash,
)

logger = logging.getLogger(__name__)


class WebJobSearcher:
    """
    Live internet job search engine combining:
      1) DuckDuckGo live web search (ddgs) targeting European robotics/Physical AI openings
      2) Optional Gemini Google Search Grounding (when enabled on a billed Gemini tier)
      3) JobSpy aggregator (Indeed/LinkedIn Europe)
      4) Direct URL HTML->text extractor for arbitrary job links
    """

    def __init__(self, timeout: float = 12.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.7",
        }

    def search_web_sync(self, query: str, max_results: int = 8) -> List[Dict[str, Any]]:
        """Runs a live internet search via DuckDuckGo (ddgs) and returns clean structured hits."""
        results: List[Dict[str, Any]] = []
        try:
            from ddgs import DDGS
            raw_hits = list(DDGS().text(query, max_results=max_results))
            for hit in raw_hits:
                title = (hit.get("title") or "").strip()
                href = (hit.get("href") or "").strip()
                body = (hit.get("body") or "").strip()
                if not title or not href:
                    continue
                if href.startswith("/"):
                    href = f"https://duckduckgo.com{href}"
                results.append({
                    "title": title,
                    "url": href,
                    "snippet": body,
                })
        except Exception as e:
            logger.warning(f"DDGS web search error for '{query}': {e}")
        return results

    async def search_web(self, query: str, max_results: int = 8) -> List[Dict[str, Any]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.search_web_sync, query, max_results)

    def search_gemini_grounding_sync(self, query: str) -> Optional[str]:
        """Uses native Gemini Google Search Grounding if enabled by user settings."""
        from backend.config import settings
        from backend.gemini_client import gemini_service

        if not settings.GEMINI_USE_SEARCH_GROUNDING:
            return None
        client = gemini_service.get_genai_sdk_client()
        if not client:
            return None
        try:
            from google.genai import types
            res = client.models.generate_content(
                model=gemini_service.active_model,
                contents=query,
                config=types.GenerateContentConfig(
                    tools=[types.Tool(google_search=types.GoogleSearch())]
                ),
            )
            return (res.text or "").strip()
        except Exception as e:
            logger.warning(f"Gemini Google Search Grounding unavailable (falling back to DDGS): {e}")
            return None

    def scrape_jobspy_sync(
        self,
        search_term: str,
        location: str = "Europe",
        results_wanted: int = 6,
        sites: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        if sites is None:
            sites = ["indeed", "linkedin"]
        try:
            from jobspy import scrape_jobs
            df = scrape_jobs(
                site_name=sites,
                search_term=search_term,
                location=location,
                results_wanted=results_wanted,
                country_indeed="italy",
            )
            if df is None or df.empty:
                return []
            out: List[Dict[str, Any]] = []
            for _, row in df.iterrows():
                title = str(row.get("title") or "").strip()
                company = str(row.get("company") or "").strip()
                loc = str(row.get("location") or location).strip()
                url = str(row.get("job_url") or "").strip()
                desc = str(row.get("description") or f"{title} at {company}").strip()
                site = str(row.get("site") or "jobspy")
                if not title or not company or not url:
                    continue
                is_eu, country = detect_europe_and_country(loc, desc)
                out.append({
                    "content_hash": generate_content_hash(company, title, loc),
                    "title": title,
                    "company": company,
                    "location": loc,
                    "location_type": detect_location_type(loc, desc),
                    "country_region": country,
                    "is_europe": is_eu or ("europe" in location.lower()),
                    "is_internship": detect_internship(title),
                    "url": url,
                    "source": f"jobspy_{site}",
                    "description": desc[:7000],
                })
            return out
        except Exception as e:
            logger.warning(f"JobSpy scrape error for '{search_term}': {e}")
            return []

    async def scrape_jobspy(
        self,
        search_term: str,
        location: str = "Europe",
        results_wanted: int = 6,
        sites: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(
            None, self.scrape_jobspy_sync, search_term, location, results_wanted, sites
        )

    def extract_job_from_url_sync(self, url: str) -> Dict[str, Any]:
        domain = urlparse(url).netloc.replace("www.", "")
        html: Optional[str] = None
        try:
            with httpx.Client(timeout=self.timeout, headers=self.headers, follow_redirects=True) as client:
                res = client.get(url)
                if res.status_code == 200:
                    html = res.text
        except Exception as e:
            logger.warning(f"Error fetching URL {url}: {e}")

        if not html:
            company = domain.split(".")[0].title() if domain else "Web"
            return {
                "content_hash": hashlib.md5(url.encode("utf-8")).hexdigest(),
                "title": f"Robotics / AI Position ({company})",
                "company": company,
                "location": "Europe",
                "location_type": "Hybrid",
                "country_region": "Europe",
                "is_europe": True,
                "is_internship": False,
                "url": url,
                "source": "direct_url",
                "description": f"Job posting extracted from {url}. Visit the original URL for full job specification.",
            }

        soup = BeautifulSoup(html, "html.parser")
        title = ""
        h1 = soup.find("h1")
        if h1 and len(h1.get_text().strip()) > 3:
            title = h1.get_text().strip()
        elif soup.title:
            title = soup.title.get_text().strip().split("|")[0].split(" - ")[0].strip()
        if not title:
            title = f"Engineering Role at {domain.split('.')[0].title()}"

        company = domain.split(".")[0].title() if domain else "Company"
        og_site = soup.find("meta", property="og:site_name")
        if og_site and og_site.get("content"):
            company = og_site.get("content").strip()

        main_el = (
            soup.find("main")
            or soup.find("article")
            or soup.find("div", class_=re.compile(r"job|description|posting|content", re.I))
        )
        desc = clean_html(str(main_el) if main_el else html)[:7000]

        location = "Europe"
        loc_match = re.search(r"(?:location|ubicaci[oó]n|office):\s*([^\n\r]{2,60})", desc[:1200], re.I)
        if loc_match:
            location = loc_match.group(1).strip()

        is_eu, country = detect_europe_and_country(location, desc)
        return {
            "content_hash": generate_content_hash(company, title, location),
            "title": title[:220],
            "company": company[:120],
            "location": location[:120],
            "location_type": detect_location_type(location, desc),
            "country_region": country,
            "is_europe": is_eu,
            "is_internship": detect_internship(title),
            "url": url,
            "source": "direct_url",
            "description": desc,
        }

    def convert_web_hits_to_raw_jobs(self, hits: List[Dict[str, Any]], default_location: str = "Europe") -> List[Dict[str, Any]]:
        """Converts live internet search results into candidate job postings for evaluation & dashboard storage."""
        jobs: List[Dict[str, Any]] = []
        for h in hits:
            title = h.get("title", "").strip()
            url = h.get("url", "").strip()
            snippet = h.get("snippet", "").strip()
            if not title or not url:
                continue
            domain = urlparse(url).netloc.replace("www.", "")
            # Infer company from title separator or domain
            company = domain.split(".")[0].title() if domain else "Web Lead"
            if " - " in title:
                parts = title.split(" - ")
                if len(parts) >= 2 and len(parts[-1]) < 40:
                    company = parts[-1].strip()
            elif " | " in title:
                parts = title.split(" | ")
                if len(parts) >= 2 and len(parts[-1]) < 40:
                    company = parts[-1].strip()

            is_eu, country = detect_europe_and_country(f"{default_location} {title}", snippet)
            jobs.append({
                "content_hash": generate_content_hash(company, title, default_location),
                "title": title[:220],
                "company": company[:120],
                "location": default_location,
                "location_type": detect_location_type(default_location, snippet),
                "country_region": country if is_eu else default_location,
                "is_europe": is_eu or ("europe" in default_location.lower()),
                "is_internship": detect_internship(title),
                "url": url,
                "source": "web_search",
                "description": f"{title}\n\n{snippet}\n\nFuente web: {url}",
            })
        return jobs


web_searcher = WebJobSearcher()
