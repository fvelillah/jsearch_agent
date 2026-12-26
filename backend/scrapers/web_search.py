import asyncio
import hashlib
import json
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

# Domains that are search engines, redirectors, news blogs, recruiting agencies, or generic directory listings (NOT hiring companies)
BLOCKED_DOMAINS = (
    "duckduckgo.com",
    "bing.com",
    "google.com",
    "yahoo.com",
    "gradcracker.com",
    "totaljobs.com",
    "jobteaser.com",
    "tech-internships.eu",
    "robostart.eu",
    "physicalai.jobs",
    "physicalaijobs.co",
    "deeprec.ai",
    "industriaitaliana.it",
    "wikipedia.org",
    "reddit.com",
    "youtube.com",
    "facebook.com",
    "instagram.com",
    "x.com",
    "twitter.com",
    "medium.com",
    "substack.com",
    "techcrunch.com",
    "indeed.com",
    "indeed.it",
    "indeed.de",
    "glassdoor.com",
    "glassdoor.de",
    "ziprecruiter.com",
    "simplyhired.com",
    "jooble.org",
    "adzuna.",
    "talent.com",
    "stepstone.",
    "xing.com",
    "monster.",
    "euractiv.com",
)

# Known direct company ATS hosts where individual job postings live
TRUSTED_ATS_HOSTS = (
    "boards.greenhouse.io",
    "job-boards.greenhouse.io",
    "job-boards.eu.greenhouse.io",
    "jobs.lever.co",
    "jobs.eu.lever.co",
    "jobs.ashbyhq.com",
    "jobs.personio.de",
    "jobs.personio.com",
    "apply.workable.com",
    "jobs.smartrecruiters.com",
    "jobs.recruitee.com",
    "breezy.hr",
    "myworkdayjobs.com",
)

BAD_COMPANY_NAMES = {
    "duckduckgo",
    "indeed",
    "gradcracker",
    "totaljobs",
    "jobteaser",
    "linkedin",
    "google",
    "bing",
    "yahoo",
    "web",
    "web lead",
    "company",
    "jobs",
    "careers",
    "glassdoor",
    "physicalai",
    "robostart",
    "deeprec",
}

DIRECTORY_PATH_PATTERNS = (
    "/search",
    "/locations/",
    "/category/",
    "/tag/",
    "/blog/",
    "/news/",
    "/article/",
    "/q-",
    "/jobs-in-",
    "/go/v1/",
)


def is_valid_job_url(url: str) -> bool:
    """
    Strictly validates that a URL points to a real external job posting page,
    rejecting search engine redirectors (e.g. duckduckgo.com/go/v1/...),
    directory/aggregator search result pages, and non-job websites.
    """
    if not url or not isinstance(url, str):
        return False
    url = url.strip()
    if not (url.startswith("https://") or url.startswith("http://")):
        return False

    parsed = urlparse(url)
    host = (parsed.netloc or "").lower().replace("www.", "")
    path = (parsed.path or "").lower().rstrip("/")

    if not host or "." not in host:
        return False

    # Reject blocked redirector / aggregator / news domains
    if any(b in host for b in BLOCKED_DOMAINS):
        return False

    # Reject LinkedIn generic search pages (allow only specific /jobs/view/<id>)
    if "linkedin.com" in host and "/jobs/view/" not in path:
        return False

    # Reject directory / search / news paths
    if any(p in path for p in DIRECTORY_PATH_PATTERNS):
        return False

    # If it's a known ATS host, require an actual job posting path (not just the empty root board)
    segments = [s for s in path.split("/") if s]
    if "jobs.ashbyhq.com" in host and len(segments) < 2:
        return False
    if ("boards.greenhouse.io" in host or "job-boards.greenhouse.io" in host or "job-boards.eu.greenhouse.io" in host) and "jobs" not in segments:
        return False
    if ("jobs.lever.co" in host or "jobs.eu.lever.co" in host) and len(segments) < 2:
        return False
    if ("jobs.personio.de" in host or "jobs.personio.com" in host) and "job" not in segments:
        return False

    return True


def infer_company_from_ats_url(url: str) -> Optional[str]:
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower().replace("www.", "")
    segments = [s for s in (parsed.path or "").split("/") if s]

    if "jobs.ashbyhq.com" in host and len(segments) >= 1:
        return segments[0].replace("-", " ").title()
    if ("greenhouse.io" in host) and len(segments) >= 1:
        return segments[0].replace("-", " ").title()
    if ("lever.co" in host) and len(segments) >= 1:
        return segments[0].replace("-", " ").title()
    if "jobs.personio." in host:
        slug = host.split(".jobs.personio")[0]
        if slug:
            return slug.replace("-", " ").title()
    if "apply.workable.com" in host and len(segments) >= 1:
        return segments[0].replace("-", " ").title()
    if "jobs.smartrecruiters.com" in host and len(segments) >= 1:
        return segments[0].replace("-", " ").title()
    return None


def is_valid_company_name(company: str) -> bool:
    if not company:
        return False
    c = company.strip().lower()
    if len(c) < 2 or c in BAD_COMPANY_NAMES:
        return False
    if any(b in c for b in ("duckduckgo", "indeed", "gradcracker", "totaljobs", "jobteaser", "ottobre", "recruitment agency", "manufacturing careers", "physical ai jobs")):
        return False
    return True


class WebJobSearcher:
    """
    Verified internet job search engine:
      1) Searches real company ATS portals via targeted site: queries (Ashby, Greenhouse, Lever, Personio, Workable, SmartRecruiters)
      2) Verifies every URL via live HTTP GET (must return 200 OK with real job content, zero broken/redirect links)
      3) Extracts true company name (JSON-LD JobPosting, ATS slug, or og:site_name) and full job description
      4) Supports direct URL inspection and general company research (without polluting the Jobs table with blogs/aggregators)
    """

    def __init__(self, timeout: float = 10.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.7",
        }

    def search_web_sync(self, query: str, max_results: int = 8) -> List[Dict[str, Any]]:
        """General live web search (used for company research), filtering out broken relative redirectors."""
        results: List[Dict[str, Any]] = []
        try:
            from ddgs import DDGS
            raw_hits = list(DDGS().text(query, max_results=max_results))
            for hit in raw_hits:
                title = (hit.get("title") or "").strip()
                href = (hit.get("href") or "").strip()
                body = (hit.get("body") or "").strip()
                if not title or not href.startswith("http"):
                    continue
                if "duckduckgo.com/go/" in href:
                    continue
                results.append({"title": title, "url": href, "snippet": body})
        except Exception as e:
            logger.warning(f"DDGS search error for '{query}': {e}")
        return results

    async def search_web(self, query: str, max_results: int = 8) -> List[Dict[str, Any]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.search_web_sync, query, max_results)

    def search_verified_ats_jobs_sync(
        self,
        query: str,
        location: str = "Europe",
        max_results: int = 6,
    ) -> List[Dict[str, Any]]:
        """
        Searches ONLY real company ATS portals on the live web (Ashby, Greenhouse, Lever, Workable, SmartRecruiters),
        verifies each link with a real HTTP 200 fetch, extracts real company + title + full description,
        and discards any dead links or non-job directory pages.
        """
        q_clean = " ".join(query.strip().split()[:6])
        loc_tok = location.strip() if location else "Europe"
        base_terms = q_clean if loc_tok.lower() in q_clean.lower() else f"{q_clean} {loc_tok}"

        ats_queries = [
            f"site:jobs.ashbyhq.com {base_terms}",
            f"site:boards.greenhouse.io {base_terms}",
            f"site:jobs.lever.co {base_terms}",
            f"site:apply.workable.com {base_terms}",
        ]

        candidate_urls: List[str] = []
        seen_urls = set()

        try:
            from ddgs import DDGS
            ddgs = DDGS()
            for aq in ats_queries:
                if len(candidate_urls) >= max_results * 2:
                    break
                try:
                    hits = list(ddgs.text(aq, max_results=4))
                except Exception:
                    continue
                for h in hits:
                    href = (h.get("href") or "").strip()
                    if href in seen_urls:
                        continue
                    if is_valid_job_url(href):
                        seen_urls.add(href)
                        candidate_urls.append(href)
        except Exception as e:
            logger.warning(f"ATS web search failed: {e}")

        verified_jobs: List[Dict[str, Any]] = []
        for url in candidate_urls:
            if len(verified_jobs) >= max_results:
                break
            job = self.verify_and_extract_job_sync(url, default_location=loc_tok, source="web_ats")
            if job:
                verified_jobs.append(job)

        logger.info(f"Verified ATS web search for '{base_terms}': {len(verified_jobs)} real live postings (from {len(candidate_urls)} valid URLs).")
        return verified_jobs

    async def search_verified_ats_jobs(
        self,
        query: str,
        location: str = "Europe",
        max_results: int = 6,
    ) -> List[Dict[str, Any]]:
        loop = asyncio.get_event_loop()
        return await loop.run_in_executor(None, self.search_verified_ats_jobs_sync, query, location, max_results)

    def verify_and_extract_job_sync(
        self,
        url: str,
        default_location: str = "Europe",
        source: str = "direct_url",
        allow_non_ats: bool = False,
    ) -> Optional[Dict[str, Any]]:
        """
        Fetches the URL live, confirms HTTP 200 and non-blocked final destination,
        and extracts structured job fields (real company, title, location, description).
        Returns None if the link is broken, redirected to a blocker, or not a real company job.
        """
        if not allow_non_ats and not is_valid_job_url(url):
            return None
        if allow_non_ats and (not url.startswith("http") or "duckduckgo.com/go/" in url):
            return None

        try:
            with httpx.Client(timeout=self.timeout, headers=self.headers, follow_redirects=True) as client:
                res = client.get(url)
                if res.status_code != 200:
                    logger.debug(f"Discarding non-200 URL ({res.status_code}): {url}")
                    return None
                final_url = str(res.url)
                if not allow_non_ats and not is_valid_job_url(final_url):
                    return None
                html = res.text
        except Exception as e:
            logger.debug(f"Discarding unreachable URL ({e}): {url}")
            return None

        if not html or len(html) < 400:
            return None

        soup = BeautifulSoup(html, "html.parser")

        # 1. Try JSON-LD JobPosting schema (gold standard used by Greenhouse, Lever, Ashby, Personio, Workable, etc.)
        ld_title, ld_company, ld_location, ld_desc = self._extract_json_ld_job(soup)

        # 2. Title
        title = ld_title or ""
        if not title:
            h1 = soup.find("h1")
            if h1 and 4 <= len(h1.get_text().strip()) <= 180:
                title = h1.get_text().strip()
            elif soup.title:
                raw_t = soup.title.get_text().strip()
                title = re.split(r"\s[@|\-–—]\s", raw_t)[0].strip()

        if not title or len(title) < 4:
            return None

        # Reject generic listing/error titles
        tl = title.lower()
        if any(bad in tl for bad in ("page not found", "404", "job not found", "sign in", "log in", "duckduckgo", "offerte di lavoro", "jobs in europe")):
            return None

        # 3. Real Hiring Company
        company = ld_company or infer_company_from_ats_url(final_url) or ""
        if not company:
            og_site = soup.find("meta", property="og:site_name")
            if og_site and og_site.get("content"):
                company = og_site.get("content").strip()
        if not company and soup.title and " @ " in soup.title.get_text():
            company = soup.title.get_text().split(" @ ")[-1].strip()
        if not company:
            domain = urlparse(final_url).netloc.replace("www.", "")
            company = domain.split(".")[0].title()

        if not is_valid_company_name(company):
            return None

        # 4. Full clean description
        if ld_desc and len(ld_desc) > 120:
            desc = clean_html(ld_desc)[:7000]
        else:
            main_el = (
                soup.find("main")
                or soup.find("article")
                or soup.find("div", class_=re.compile(r"job|description|posting|content", re.I))
            )
            desc = clean_html(str(main_el) if main_el else html)[:7000]

        if len(desc) < 100:
            return None

        # 5. Location
        location = ld_location or ""
        if not location:
            loc_match = re.search(r"(?:location|office|standort|ubicaci[oó]n)[:\s]+([^\n\r]{2,60})", desc[:1500], re.I)
            if loc_match:
                location = loc_match.group(1).strip()
        if not location:
            location = default_location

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
            "url": final_url,
            "source": source,
            "description": desc,
        }

    def extract_job_from_url_sync(self, url: str) -> Dict[str, Any]:
        """Used when the user explicitly pastes a specific job URL to analyze."""
        verified = self.verify_and_extract_job_sync(url, default_location="Europe", source="direct_url", allow_non_ats=True)
        if verified:
            return verified
        raise ValueError(f"No se pudo acceder a la oferta en {url} (enlace roto, bloqueado o sin descripción válida).")

    def search_gemini_grounding_sync(self, query: str) -> Optional[str]:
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
                config=types.GenerateContentConfig(tools=[types.Tool(google_search=types.GoogleSearch())]),
            )
            return (res.text or "").strip()
        except Exception as e:
            logger.debug(f"Gemini Search Grounding skipped: {e}")
            return None

    @staticmethod
    def _extract_json_ld_job(soup: BeautifulSoup) -> tuple[str, str, str, str]:
        for script in soup.find_all("script", type="application/ld+json"):
            try:
                data = json.loads(script.string or "")
                items = data if isinstance(data, list) else [data]
                for obj in items:
                    if not isinstance(obj, dict):
                        continue
                    if obj.get("@type") == "JobPosting":
                        title = str(obj.get("title") or "").strip()
                        org = obj.get("hiringOrganization") or {}
                        company = str(org.get("name") if isinstance(org, dict) else org or "").strip()
                        desc = str(obj.get("description") or "").strip()
                        loc = ""
                        jl = obj.get("jobLocation")
                        if isinstance(jl, list) and jl:
                            jl = jl[0]
                        if isinstance(jl, dict):
                            addr = jl.get("address") or {}
                            if isinstance(addr, dict):
                                parts = [addr.get("addressLocality"), addr.get("addressRegion"), addr.get("addressCountry")]
                                loc = ", ".join([str(p) for p in parts if p])
                            elif isinstance(addr, str):
                                loc = addr
                        return title, company, loc, desc
            except Exception:
                continue
        return "", "", "", ""


web_searcher = WebJobSearcher()
