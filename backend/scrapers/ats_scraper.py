import asyncio
import hashlib
import logging
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

EUROPE_KEYWORDS = {
    "europe": "Europe",
    "eu ": "Europe",
    "emea": "Europe (EMEA)",
    "italy": "Italy",
    "italia": "Italy",
    "turin": "Italy (Turin)",
    "torino": "Italy (Turin)",
    "milan": "Italy (Milan)",
    "milano": "Italy (Milan)",
    "rome": "Italy (Rome)",
    "genoa": "Italy (Genoa)",
    "bologna": "Italy (Bologna)",
    "switzerland": "Switzerland",
    "zurich": "Switzerland (Zurich)",
    "zürich": "Switzerland (Zurich)",
    "lausanne": "Switzerland (Lausanne)",
    "geneva": "Switzerland (Geneva)",
    "basel": "Switzerland",
    "germany": "Germany",
    "deutschland": "Germany",
    "munich": "Germany (Munich)",
    "münchen": "Germany (Munich)",
    "berlin": "Germany (Berlin)",
    "stuttgart": "Germany (Stuttgart)",
    "hamburg": "Germany",
    "karlsruhe": "Germany",
    "dresden": "Germany (Dresden)",
    "augsburg": "Germany",
    "united kingdom": "UK",
    "uk": "UK",
    "london": "UK (London)",
    "cambridge": "UK (Cambridge)",
    "oxford": "UK (Oxford)",
    "edinburgh": "UK",
    "bristol": "UK",
    "france": "France",
    "paris": "France (Paris)",
    "lyon": "France",
    "toulouse": "France",
    "lille": "France",
    "netherlands": "Netherlands",
    "amsterdam": "Netherlands",
    "eindhoven": "Netherlands",
    "delft": "Netherlands",
    "norway": "Norway",
    "oslo": "Norway (Oslo)",
    "moss": "Norway (Moss)",
    "sweden": "Sweden",
    "stockholm": "Sweden",
    "gothenburg": "Sweden",
    "spain": "Spain",
    "madrid": "Spain",
    "barcelona": "Spain",
    "greece": "Greece",
    "athens": "Greece",
    "austria": "Austria",
    "vienna": "Austria",
    "belgium": "Belgium",
    "brussels": "Belgium",
    "denmark": "Denmark",
    "odense": "Denmark",
    "copenhagen": "Denmark",
    "finland": "Finland",
    "helsinki": "Finland",
    "ireland": "Ireland",
    "dublin": "Ireland",
    "poland": "Poland",
    "warsaw": "Poland",
    "portugal": "Portugal",
    "lisbon": "Portugal",
    "czech": "Czechia",
    "prague": "Czechia",
}

INTERNSHIP_KEYWORDS = (
    "intern",
    "internship",
    "working student",
    "werkstudent",
    "stage",
    "tirocinio",
    "thesis",
    "praktikum",
    "placement",
    "co-op",
    "summer 202",
    "graduate",
)


def clean_html(html_content: str) -> str:
    if not html_content:
        return ""
    soup = BeautifulSoup(html_content, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return "\n".join(lines)


def generate_content_hash(company: str, title: str, location: str) -> str:
    norm = f"{company.strip().lower()}_{title.strip().lower()}_{location.strip().lower()}"
    return hashlib.md5(norm.encode("utf-8")).hexdigest()


def detect_europe_and_country(location: str, description: str = "") -> Tuple[bool, str]:
    loc_l = f" {location or ''} ".lower()
    for kw, label in EUROPE_KEYWORDS.items():
        if kw in loc_l:
            return True, label
    if "remote" in loc_l:
        head = (description or "")[:400].lower()
        if any(k in head for k in ("europe", "emea", "eu ", "cet", "cest")):
            return True, "Europe (Remote)"
    if any(
        us in loc_l
        for us in (
            "california",
            "san francisco",
            "mountain view",
            "palo alto",
            "sunnyvale",
            "san jose",
            "seattle",
            "new york",
            "austin",
            "boston",
            "pittsburgh",
            "usa",
            "united states",
            " ca",
            " wa",
            " ny",
            " tx",
            " ma",
            " or",
        )
    ):
        return False, "USA"
    return False, (location.strip()[:40] if location else "Global")


def detect_location_type(location: str, text: str = "") -> str:
    combined = f"{location} {text[:300]}".lower()
    if "remote" in combined:
        return "Remote"
    if "hybrid" in combined:
        return "Hybrid"
    return "Onsite"


def detect_internship(title: str) -> bool:
    tl = (title or "").lower()
    return any(k in tl for k in INTERNSHIP_KEYWORDS)


class ATSScraper:
    """Async direct company ATS scrapers for Greenhouse, Lever, Ashby, and Personio XML feeds."""

    def __init__(self, timeout: float = 12.0):
        self.timeout = timeout
        self.headers = {
            "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36"
        }

    async def fetch_greenhouse(self, board_token: str, display_name: Optional[str] = None) -> List[Dict[str, Any]]:
        company = display_name or board_token.replace("-", " ").title()
        url = f"https://boards-api.greenhouse.io/v1/boards/{board_token}/jobs?content=true"
        jobs: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.debug(f"Greenhouse '{board_token}' returned {res.status_code}")
                    return []
                for item in res.json().get("jobs", []):
                    title = (item.get("title") or "").strip()
                    loc_obj = item.get("location") or {}
                    location = (loc_obj.get("name") if isinstance(loc_obj, dict) else str(loc_obj)) or "Global"
                    job_url = (item.get("absolute_url") or "").strip()
                    if not title or not job_url.startswith("http"):
                        continue
                    desc = clean_html(item.get("content") or "") or f"{title} at {company}"
                    is_eu, country = detect_europe_and_country(location, desc)
                    jobs.append({
                        "content_hash": generate_content_hash(company, title, location),
                        "title": title,
                        "company": company,
                        "location": location,
                        "location_type": detect_location_type(location, desc),
                        "country_region": country,
                        "is_europe": is_eu,
                        "is_internship": detect_internship(title),
                        "url": job_url,
                        "source": "greenhouse",
                        "description": desc[:7000],
                    })
        except Exception as e:
            logger.warning(f"Greenhouse fetch error ({board_token}): {e}")
        return jobs

    async def fetch_lever(self, company_token: str, display_name: Optional[str] = None) -> List[Dict[str, Any]]:
        company = display_name or company_token.replace("-", " ").title()
        url = f"https://api.lever.co/v0/postings/{company_token}?mode=json"
        jobs: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.debug(f"Lever '{company_token}' returned {res.status_code}")
                    return []
                items = res.json()
                if not isinstance(items, list):
                    return []
                for item in items:
                    title = (item.get("text") or "").strip()
                    cats = item.get("categories") or {}
                    location = cats.get("location") or "Europe"
                    commitment = cats.get("commitment") or ""
                    job_url = (item.get("hostedUrl") or "").strip()
                    if not title or not job_url.startswith("http"):
                        continue
                    desc = item.get("descriptionPlain") or clean_html(item.get("description") or "") or f"{title} at {company}"
                    is_eu, country = detect_europe_and_country(location, desc)
                    jobs.append({
                        "content_hash": generate_content_hash(company, title, location),
                        "title": title,
                        "company": company,
                        "location": location,
                        "location_type": detect_location_type(f"{location} {commitment}", desc),
                        "country_region": country,
                        "is_europe": is_eu,
                        "is_internship": detect_internship(title),
                        "url": job_url,
                        "source": "lever",
                        "description": desc[:7000],
                    })
        except Exception as e:
            logger.warning(f"Lever fetch error ({company_token}): {e}")
        return jobs

    async def fetch_ashby(self, board_token: str, display_name: Optional[str] = None) -> List[Dict[str, Any]]:
        company = display_name or board_token.replace("-", " ").title()
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board_token}"
        jobs: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers) as client:
                res = await client.get(url)
                if res.status_code != 200:
                    logger.debug(f"Ashby '{board_token}' returned {res.status_code}")
                    return []
                for item in res.json().get("jobs", []):
                    title = (item.get("title") or "").strip()
                    location = item.get("location") or "Global"
                    is_remote = bool(item.get("isRemote", False))
                    job_url = (item.get("jobUrl") or "").strip()
                    if not title or not job_url.startswith("http"):
                        continue
                    desc = clean_html(item.get("descriptionHtml") or "") or f"{title} at {company}"
                    is_eu, country = detect_europe_and_country(location, desc)
                    loc_type = "Remote" if is_remote else detect_location_type(location, desc)
                    jobs.append({
                        "content_hash": generate_content_hash(company, title, location),
                        "title": title,
                        "company": company,
                        "location": location,
                        "location_type": loc_type,
                        "country_region": country,
                        "is_europe": is_eu,
                        "is_internship": detect_internship(title),
                        "url": job_url,
                        "source": "ashby",
                        "description": desc[:7000],
                    })
        except Exception as e:
            logger.warning(f"Ashby fetch error ({board_token}): {e}")
        return jobs

    async def fetch_personio(self, company_slug: str, display_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetches official Personio XML job feed (widely used by German/Swiss/EU robotics startups)."""
        company = display_name or company_slug.replace("-", " ").title()
        jobs: List[Dict[str, Any]] = []
        base_host = f"https://{company_slug}.jobs.personio.de"
        try:
            async with httpx.AsyncClient(timeout=self.timeout, headers=self.headers, follow_redirects=True) as client:
                res = await client.get(f"{base_host}/xml")
                if res.status_code != 200 or "<position>" not in res.text:
                    base_host = f"https://{company_slug}.jobs.personio.com"
                    res = await client.get(f"{base_host}/xml")
                    if res.status_code != 200 or "<position>" not in res.text:
                        return []

                root = ET.fromstring(res.text)
                for pos in root.findall("position"):
                    pos_id = (pos.findtext("id") or "").strip()
                    title = (pos.findtext("name") or "").strip()
                    office = (pos.findtext("office") or "Germany").strip()
                    emp_type = (pos.findtext("employmentType") or "").strip()
                    schedule = (pos.findtext("schedule") or "").strip()
                    if not pos_id or not title:
                        continue

                    desc_parts: List[str] = []
                    for jd in pos.findall(".//jobDescription"):
                        section_name = (jd.findtext("name") or "").strip()
                        section_val = clean_html(jd.findtext("value") or "")
                        if section_name:
                            desc_parts.append(f"## {section_name}\n{section_val}")
                        elif section_val:
                            desc_parts.append(section_val)
                    desc = "\n\n".join(desc_parts) or f"{title} at {company} ({office})"

                    job_url = f"{base_host}/job/{pos_id}"
                    is_eu, country = detect_europe_and_country(office, desc)
                    if not is_eu and "personio.de" in base_host:
                        is_eu, country = True, f"Germany ({office})"

                    is_intern = detect_internship(f"{title} {emp_type} {schedule}")
                    jobs.append({
                        "content_hash": generate_content_hash(company, title, office),
                        "title": title,
                        "company": company,
                        "location": office,
                        "location_type": detect_location_type(f"{office} {schedule}", desc),
                        "country_region": country,
                        "is_europe": is_eu,
                        "is_internship": is_intern,
                        "url": job_url,
                        "source": "personio",
                        "description": desc[:7000],
                    })
        except Exception as e:
            logger.warning(f"Personio fetch error ({company_slug}): {e}")
        return jobs

    async def sweep_seed_boards(self, profile: Dict[str, Any]) -> List[Dict[str, Any]]:
        seed = profile.get("seed_companies", {})
        gh_boards = seed.get("greenhouse_boards", ["helsing", "dexory", "figureai", "agilityrobotics", "waymo"])
        ashby_boards = seed.get("ashby_boards", ["wayve", "1x", "sereact", "marsorobotics", "physicalintelligence", "sunday", "genesis", "generalist"])
        lever_boards = seed.get("lever_boards", ["anybotics"])
        personio_boards = seed.get("personio_boards", ["sewts", "magazino", "wandelbots"])

        pretty_names = {
            "helsing": "Helsing",
            "dexory": "Dexory",
            "figureai": "Figure AI",
            "agilityrobotics": "Agility Robotics",
            "waymo": "Waymo",
            "wayve": "Wayve",
            "1x": "1X Technologies",
            "sereact": "Sereact",
            "marsorobotics": "Marso Robotics",
            "physicalintelligence": "Physical Intelligence",
            "sunday": "Sunday Robotics",
            "genesis": "Genesis AI",
            "generalist": "Generalist AI",
            "anybotics": "ANYbotics",
            "sewts": "sewts",
            "magazino": "Magazino",
            "wandelbots": "Wandelbots",
        }

        tasks = []
        for b in gh_boards:
            tasks.append(self.fetch_greenhouse(b, pretty_names.get(b)))
        for b in ashby_boards:
            tasks.append(self.fetch_ashby(b, pretty_names.get(b)))
        for b in lever_boards:
            tasks.append(self.fetch_lever(b, pretty_names.get(b)))
        for b in personio_boards:
            tasks.append(self.fetch_personio(b, pretty_names.get(b)))

        results = await asyncio.gather(*tasks, return_exceptions=True)
        all_jobs: List[Dict[str, Any]] = []
        for r in results:
            if isinstance(r, list):
                all_jobs.extend(r)
        logger.info(f"ATS sweep collected {len(all_jobs)} verified company jobs across {len(tasks)} boards.")
        return all_jobs


ats_scraper = ATSScraper()
