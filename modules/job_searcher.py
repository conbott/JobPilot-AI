import re
import urllib.parse
import requests
import pandas as pd
from typing import List, Optional
from bs4 import BeautifulSoup
from jobspy import scrape_jobs

EMAIL_REGEX = r'[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+'

# Country detector for Indeed and portal compatibility
COUNTRY_MAPPING = {
    "india": "india",
    "kochi": "india",
    "cochin": "india",
    "kerala": "india",
    "ernakulam": "india",
    "trivandrum": "india",
    "thiruvananthapuram": "india",
    "bangalore": "india",
    "bengaluru": "india",
    "delhi": "india",
    "mumbai": "india",
    "hyderabad": "india",
    "pune": "india",
    "chennai": "india",
    "noida": "india",
    "gurgaon": "india",
    "gurugram": "india",
    "uk": "uk",
    "united kingdom": "uk",
    "london": "uk",
    "canada": "canada",
    "toronto": "canada",
    "germany": "germany",
    "france": "france",
    "australia": "australia",
    "singapore": "singapore",
    "uae": "united arab emirates",
    "dubai": "united arab emirates",
    "usa": "usa",
    "united states": "usa",
    "remote": "usa"
}

SENIOR_REGEX = re.compile(r'\b(sr|sr\.|senior|lead|principal|staff|architect|manager|head|director|vp|chief)\b', re.IGNORECASE)
FRESHER_TITLE_REGEX = re.compile(r'\b(fresher|intern|internship|trainee|fresh graduate|campus|apprentice|entry)\b', re.IGNORECASE)
JUNIOR_TITLE_REGEX = re.compile(r'\b(junior|jr|jr\.|associate)\b', re.IGNORECASE)

# Off-domain non-tech job titles that leak into search results
OFF_DOMAIN_REGEX = re.compile(
    r'\b(hr|human resources|recruiter|recruitment|talent acquisition|'
    r'supply chain|procurement|logistics|warehouse|'
    r'sales|business development|telecaller|bpo|voice process|call center|'
    r'accountant|accounts|finance|audit|tax|payroll|'
    r'graphic designer|video editor|content creator|social media|'
    r'legal|counsel|lawyer|compliance officer|'
    r'nurse|pharmacist|medical officer|doctor)\b',
    re.IGNORECASE
)

# QA / Testing roles (frequently "AI-washed" by recruiters adding "AI-Powered" to manual tester listings)
QA_REGEX = re.compile(
    r'\b(qa|quality assurance|software testing|test engineer|qa engineer|tester|manual testing|quality engineering|test lead)\b',
    re.IGNORECASE
)

TARGETED_PORTALS = {
    "infopark": {
        "query_suffix": "Infopark Kochi",
        "company_name": None,
        "site_label": "INFOPARK"
    },
    "technopark": {
        "query_suffix": "Technopark Trivandrum",
        "company_name": None,
        "site_label": "TECHNOPARK"
    },
    "tcs": {
        "query_suffix": "Tata Consultancy Services TCS",
        "company_name": "Tata Consultancy Services",
        "site_label": "TCS"
    },
    "oracle": {
        "query_suffix": "Oracle",
        "company_name": "Oracle",
        "site_label": "ORACLE"
    },
    "wellfound": {
        "query_suffix": "Wellfound startup",
        "company_name": None,
        "site_label": "WELLFOUND"
    },
    "superset": {
        "query_suffix": "Superset campus tech fresher",
        "company_name": None,
        "site_label": "SUPERSET"
    },
    "workday": {
        "query_suffix": "Workday",
        "company_name": None,
        "site_label": "WORKDAY"
    },
    "internshala": {
        "query_suffix": "Internshala tech developer",
        "company_name": None,
        "site_label": "INTERNSHALA"
    },
    "infosys": {
        "query_suffix": "Infosys",
        "company_name": "Infosys",
        "site_label": "INFOSYS"
    },
    "wipro": {
        "query_suffix": "Wipro",
        "company_name": "Wipro",
        "site_label": "WIPRO"
    }
}


def detect_country(location: str) -> str:
    """Infers the country for Indeed based on location keywords."""
    if not location:
        return "usa"
    loc_lower = location.lower()
    for keyword, country in COUNTRY_MAPPING.items():
        if keyword in loc_lower:
            return country
    return "usa"


def clean_location_for_search(location_str: str) -> str:
    """Cleans location input, combining specific city/state with country."""
    if not location_str:
        return ""
    parts = [p.strip() for p in location_str.split(",") if p.strip()]
    if len(parts) > 1:
        return f"{parts[1]}, {parts[0]}" if len(parts) >= 2 else parts[0]
    return location_str.strip()


def find_emails_in_text(text: str) -> List[str]:
    """Helper to detect potential HR/recruiter emails in job descriptions."""
    if not isinstance(text, str):
        return []
    matches = re.findall(EMAIL_REGEX, text)
    cleaned = []
    for email in matches:
        lower = email.lower()
        if not lower.endswith(('.png', '.jpg', '.jpeg', '.gif', '.svg', '.webp')) and '@' in lower:
            cleaned.append(email)
    return list(set(cleaned))


def deep_scan_job_url_for_email(url: str, timeout: int = 5) -> Optional[str]:
    """
    Directly scrapes the company job page or career site to find contact/HR emails.
    Prioritizes career@, hr@, jobs@, and info@ emails.
    """
    if not url or not isinstance(url, str):
        return None
    url_lower = url.lower()
    # Skip aggregator search results where company emails are not hosted
    if any(agg in url_lower for agg in ['linkedin.com/jobs', 'indeed.com/viewjob', 'indeed.com/rc', 'google.com/search']):
        return None

    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, timeout=timeout, headers=headers)
        if resp.status_code == 200:
            found = re.findall(EMAIL_REGEX, resp.text)
            valid = []
            for em in found:
                e_low = em.lower()
                if any(ext in e_low for ext in ['.png', '.jpg', '.jpeg', '.svg', '.webp', '.gif', 'sentry.io', 'wixpress', 'example', 'domain']):
                    continue
                valid.append(em)

            if not valid:
                return None

            # Prioritize recruitment emails
            hr_emails = [e for e in valid if any(k in e.lower() for k in ['career', 'hr', 'job', 'talent', 'recruit', 'hire', 'join'])]
            if hr_emails:
                return hr_emails[0]
            info_emails = [e for e in valid if any(k in e.lower() for k in ['info', 'contact', 'office'])]
            if info_emails:
                return info_emails[0]
            return valid[0]
    except Exception:
        pass
    return None


EXP_PATTERNS = [
    re.compile(r'(\d+)\s*(?:\+|plus)?\s*(?:-|to)?\s*(\d+)?\s*(?:years?|yrs?)\s*(?:of\s+)?(?:[a-zA-Z\-/]+\s+){0,3}(?:experience|exp)', re.IGNORECASE),
    re.compile(r'(?:experience|exp)(?:[^\n.]{0,20})?(\d+)\s*(?:\+|plus)?\s*(?:-|to)?\s*(\d+)?\s*(?:years?|yrs?)', re.IGNORECASE),
    re.compile(r'(?:minimum|at least|min\.?)\s*(?:of\s*)?(\d+)\s*(?:\+|plus)?\s*(?:years?|yrs?)', re.IGNORECASE)
]


def extract_experience_years(text: str) -> Optional[int]:
    """Extracts minimum required years of experience from job description text."""
    if not isinstance(text, str) or not text.strip():
        return None
    found_years = []
    for p in EXP_PATTERNS:
        for m in p.finditer(text):
            val = int(m.group(1))
            if 0 <= val <= 25:
                found_years.append(val)
    if found_years:
        return min(found_years)
    return None


def classify_job_level(title: str, description: str, job_level: str = "") -> dict:
    """
    Accurately classifies a job into:
    - 'fresher_only': Strict freshers with 0 years exp, interns, trainees, fresh graduates.
    - 'junior': 1-2 years experience, junior titles.
    - 'mid': 2-5 years experience (e.g. 3+ years).
    - 'senior': 5+ years experience, senior/lead titles.
    """
    t_str = str(title or "").strip()
    desc_str = str(description or "").strip()
    jl_str = str(job_level or "").strip().lower()

    min_yrs = extract_experience_years(desc_str)

    # Check for Senior keywords in title
    is_senior_title = bool(SENIOR_REGEX.search(t_str)) or any(k in jl_str for k in ["senior", "director", "executive", "lead"])
    # Check for Fresher/Intern keywords in title
    is_fresher_title = bool(FRESHER_TITLE_REGEX.search(t_str)) or any(k in jl_str for k in ["intern", "trainee", "entry"])
    # Check for Junior keywords in title
    is_junior_title = bool(JUNIOR_TITLE_REGEX.search(t_str)) or any(k in jl_str for k in ["junior", "associate"])

    # 1. Senior Qualification
    if is_senior_title or (min_yrs is not None and min_yrs >= 5):
        yrs_text = f" ({min_yrs}+ yrs exp)" if min_yrs else " (5+ yrs)"
        return {
            "tier": "senior",
            "label": f"Senior / Lead{yrs_text}",
            "min_years": min_yrs
        }

    # 2. Mid-Level Exclusions (3+ years experience is strictly Mid/Senior, never Fresher or Junior)
    if min_yrs is not None and min_yrs >= 3:
        return {
            "tier": "mid" if min_yrs < 5 else "senior",
            "label": f"Mid-Level ({min_yrs}+ yrs exp)",
            "min_years": min_yrs
        }

    # 3. Check for explicit 0-exp / fresher phrases in description
    has_zero_exp_phrase = bool(re.search(r'\b(freshers can apply|freshers welcome|no prior experience|0 years|recent graduate|campus hire)\b', desc_str, re.IGNORECASE))

    # 4. Strict Fresher (0 yrs / Intern / Trainee / New Grad)
    # Must NOT require 1 or more years of experience!
    if (min_yrs == 0 or (min_yrs is None and (is_fresher_title or has_zero_exp_phrase))) and not (min_yrs is not None and min_yrs >= 1):
        return {
            "tier": "fresher_only",
            "label": "Fresher (0 exp / Graduate)",
            "min_years": 0
        }

    # 5. Junior / Early Career (1-2 years experience or junior title)
    if (min_yrs is not None and 1 <= min_yrs <= 2) or is_junior_title or is_fresher_title:
        yrs_str = f"{min_yrs} yrs exp" if (min_yrs is not None and min_yrs > 0) else "1-2 yrs exp"
        return {
            "tier": "junior",
            "label": f"Junior ({yrs_str})",
            "min_years": min_yrs or 1
        }

    # 6. Default Mid-Level for general roles
    return {
        "tier": "mid",
        "label": "Mid-Level (2-5 yrs)",
        "min_years": min_yrs
    }


def filter_by_experience(df: pd.DataFrame, experience_level: str) -> pd.DataFrame:
    """Filters DataFrame according to desired seniority/experience tier."""
    if df.empty or experience_level == "All Experience Levels":
        return df

    if "Strict Freshers" in experience_level:
        return df[df['experience_tier'] == 'fresher_only']
    elif "Junior / Early Career" in experience_level:
        return df[df['experience_tier'] == 'junior']
    elif "All Fresher & Junior" in experience_level:
        return df[df['experience_tier'].isin(['fresher_only', 'junior'])]
    elif "Mid-Level" in experience_level:
        return df[df['experience_tier'] == 'mid']
    elif "Senior" in experience_level:
        return df[df['experience_tier'] == 'senior']

    return df


def is_role_relevant(title: str, search_roles: List[str], allow_qa: bool = False) -> bool:
    """
    Ensures that discovered jobs belong to the desired technical/development domains,
    filtering out unrelated non-tech departments (HR, Supply Chain, Sales, etc.)
    and filtering out QA/Software Testing roles when the user didn't request them.
    """
    t = str(title or "").lower().strip()
    if not t:
        return False

    # 1. Strictly exclude off-domain non-tech roles (HR, Supply Chain, Sales, etc.)
    if OFF_DOMAIN_REGEX.search(t):
        return False

    # 2. QA / Testing Check (Filter out if user didn't specifically search for QA/Testing)
    user_searched_qa = any(QA_REGEX.search(r.lower()) for r in search_roles)
    if not user_searched_qa and not allow_qa:
        if QA_REGEX.search(t):
            return False

    return True


def is_location_compatible(job_location: str, search_location: str, is_remote_requested: bool = False, is_job_remote: bool = False) -> bool:
    """
    Ensures that if the user searches for India/Kochi/Kerala, on-site jobs in Germany/Munich/Berlin
    from international APIs are not falsely included.
    """
    if not search_location:
        return True

    if is_job_remote or is_remote_requested:
        return True

    s_lower = search_location.lower()
    j_lower = str(job_location or "").lower()

    # If searching for an Indian location
    is_search_india = any(k in s_lower for k in [
        "india", "kochi", "cochin", "kerala", "ernakulam", "trivandrum",
        "thiruvananthapuram", "bangalore", "bengaluru", "delhi", "mumbai",
        "hyderabad", "chennai", "pune", "noida", "gurgaon"
    ])

    if is_search_india:
        foreign_locs = [
            "germany", "munich", "berlin", "bavaria", "frankfurt", "hamburg",
            "uk", "london", "manchester", "canada", "toronto", "vancouver",
            "france", "paris", "australia", "sydney", "melbourne",
            "poland", "warsaw", "spain", "madrid", "barcelona"
        ]
        if any(f in j_lower for f in foreign_locs) and not any(ind in j_lower for ind in ["india", "remote"]):
            return False

    return True


def scrape_infopark(search_term: str, limit: int = 15) -> pd.DataFrame:
    """
    Directly scrapes live tech jobs from Infopark Kochi (https://infopark.in/companies/job-search).
    Returns real Kerala IT listings with direct dates and links.
    """
    records = []
    try:
        url = "https://infopark.in/companies/job-search"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        resp = requests.get(url, timeout=10, headers=headers)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            table = soup.find('table')
            if table:
                rows = table.find_all('tr')
                # Whole-word regex token matchers (avoiding 2-letter substring accidents)
                term_tokens = [t.lower() for t in search_term.replace(',', ' ').split() if len(t) >= 2]
                for r in rows[1:]:
                    cols = r.find_all('td')
                    if len(cols) >= 3:
                        date_posted_str = cols[0].get_text(strip=True)
                        title_col = cols[1].get_text(strip=True)
                        company_col = cols[2].get_text(strip=True)
                        closing_date = cols[3].get_text(strip=True) if len(cols) > 3 else ""

                        # Extract link
                        link = ""
                        btn_a = r.find('a')
                        if btn_a and 'href' in btn_a.attrs:
                            link = btn_a['href']
                            if not link.startswith('http'):
                                link = 'https://infopark.in' + link

                        text_to_match = f"{title_col} {company_col}".lower()
                        # Use word boundaries so 'ai' doesn't match 'chain'
                        matches = False
                        for tok in term_tokens:
                            if re.search(rf'\b{re.escape(tok)}\b', text_to_match):
                                matches = True
                                break

                        if not term_tokens or matches:
                            records.append({
                                "title": title_col,
                                "company": company_col,
                                "location": "Infopark Kochi, Kerala",
                                "site": "infopark",
                                "job_url": link or "https://infopark.in/companies/job-search",
                                "job_url_direct": link,
                                "min_amount": None,
                                "max_amount": None,
                                "currency": "₹",
                                "is_remote": False,
                                "emails": None,
                                "description": f"Infopark Kochi opportunity at {company_col}. Closing Date: {closing_date}. Apply directly at {link}",
                                "date_posted": date_posted_str,
                                "company_rating": None,
                                "company_reviews_count": None
                            })
                            if len(records) >= limit:
                                break
    except Exception as e:
        print(f"Infopark scraper error: {e}")

    return pd.DataFrame(records)


def scrape_remoteok(search_term: str, limit: int = 10) -> pd.DataFrame:
    """Scrapes free remote tech jobs from RemoteOK API."""
    try:
        url = f"https://remoteok.com/api?tag={search_term.lower().replace(' ', '-')}"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if resp.status_code == 200:
            data = resp.json()
            jobs = [j for j in data if isinstance(j, dict) and "position" in j][:limit]
            records = []
            for j in jobs:
                records.append({
                    "title": j.get("position"),
                    "company": j.get("company"),
                    "location": "Remote",
                    "site": "remoteok",
                    "job_url": j.get("url"),
                    "job_url_direct": j.get("apply_url") or j.get("url"),
                    "min_amount": None,
                    "max_amount": None,
                    "currency": "$",
                    "is_remote": True,
                    "emails": None,
                    "description": j.get("description", ""),
                    "date_posted": j.get("date", ""),
                    "company_rating": None,
                    "company_reviews_count": None
                })
            return pd.DataFrame(records)
    except Exception:
        pass
    return pd.DataFrame()


def scrape_remotive(search_term: str, limit: int = 10) -> pd.DataFrame:
    """Scrapes curated tech jobs from Remotive API."""
    try:
        clean_tag = requests.utils.quote(search_term.lower())
        url = f"https://remotive.com/api/remote-jobs?search={clean_tag}"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if resp.status_code == 200:
            data = resp.json().get("jobs", [])
            records = []
            for j in data[:limit]:
                records.append({
                    "title": j.get("title"),
                    "company": j.get("company_name"),
                    "location": j.get("candidate_required_location") or "Remote",
                    "site": "remotive",
                    "job_url": j.get("url"),
                    "job_url_direct": j.get("url"),
                    "min_amount": None,
                    "max_amount": None,
                    "currency": "$",
                    "is_remote": True,
                    "emails": None,
                    "description": j.get("description", ""),
                    "date_posted": str(j.get("publication_date", ""))[:10],
                    "company_rating": None,
                    "company_reviews_count": None
                })
            return pd.DataFrame(records)
    except Exception:
        pass
    return pd.DataFrame()


def scrape_jobicy(search_term: str, limit: int = 10) -> pd.DataFrame:
    """Scrapes engineering & tech jobs from Jobicy API."""
    try:
        clean_tag = search_term.lower().split()[0]
        url = f"https://jobicy.com/api/v2/remote-jobs?count={limit}&tag={clean_tag}"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if resp.status_code == 200:
            data = resp.json().get("jobs", [])
            records = []
            for j in data[:limit]:
                records.append({
                    "title": j.get("jobTitle"),
                    "company": j.get("companyName"),
                    "location": j.get("jobGeo") or "Remote",
                    "site": "jobicy",
                    "job_url": j.get("url"),
                    "job_url_direct": j.get("url"),
                    "min_amount": j.get("annualSalaryMin"),
                    "max_amount": j.get("annualSalaryMax"),
                    "currency": j.get("salaryCurrency") or "$",
                    "is_remote": True,
                    "emails": None,
                    "description": j.get("jobDescription") or j.get("jobExcerpt") or "",
                    "date_posted": str(j.get("pubDate", ""))[:10],
                    "company_rating": None,
                    "company_reviews_count": None
                })
            return pd.DataFrame(records)
    except Exception:
        pass
    return pd.DataFrame()


def scrape_himalayas(search_term: str, limit: int = 10) -> pd.DataFrame:
    """Scrapes modern tech & startup jobs from Himalayas API."""
    try:
        clean_tag = requests.utils.quote(search_term.lower())
        url = f"https://himalayas.app/jobs/api?q={clean_tag}&limit={limit}"
        resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
        if resp.status_code == 200:
            data = resp.json().get("jobs", [])
            records = []
            for j in data[:limit]:
                records.append({
                    "title": j.get("title"),
                    "company": j.get("companyName"),
                    "location": "Remote",
                    "site": "himalayas",
                    "job_url": j.get("applicationLink") or f"https://himalayas.app/companies/{j.get('companySlug')}",
                    "job_url_direct": j.get("applicationLink"),
                    "min_amount": j.get("minSalary"),
                    "max_amount": j.get("maxSalary"),
                    "currency": j.get("currency") or "$",
                    "is_remote": True,
                    "emails": None,
                    "description": j.get("description") or j.get("excerpt") or "",
                    "date_posted": str(j.get("pubDate", ""))[:10],
                    "company_rating": None,
                    "company_reviews_count": None
                })
            return pd.DataFrame(records)
    except Exception:
        pass
    return pd.DataFrame()


def scrape_arbeitnow(search_term: str, limit: int = 10) -> pd.DataFrame:
    """Scrapes tech jobs from Arbeitnow API using strict word matching."""
    try:
        url = "https://www.arbeitnow.com/api/job-board-api"
        resp = requests.get(url, timeout=6)
        if resp.status_code == 200:
            data = resp.json().get("data", [])
            term_tokens = [t.lower() for t in search_term.split() if len(t) >= 2]
            matching = []
            for j in data:
                title = j.get("title", "").lower()
                # Strict whole-word regex check (prevents 'ai' matching 'chain' in 'supply chain')
                matches = False
                for t in term_tokens:
                    if re.search(rf'\b{re.escape(t)}\b', title):
                        matches = True
                        break

                if matches:
                    matching.append({
                        "title": j.get("title"),
                        "company": j.get("company_name"),
                        "location": j.get("location", "Remote"),
                        "site": "arbeitnow",
                        "job_url": j.get("url"),
                        "job_url_direct": j.get("url"),
                        "min_amount": None,
                        "max_amount": None,
                        "currency": "EUR",
                        "is_remote": j.get("remote", False),
                        "emails": None,
                        "description": j.get("description", ""),
                        "date_posted": "",
                        "company_rating": None,
                        "company_reviews_count": None
                    })
                if len(matching) >= limit:
                    break
            return pd.DataFrame(matching)
    except Exception:
        pass
    return pd.DataFrame()


def search_jobs(
    search_term: str,
    location: str = "",
    sites: Optional[List[str]] = None,
    results_wanted: int = 15,
    is_remote: bool = False,
    min_salary: Optional[float] = None,
    experience_level: str = "All Experience Levels",
    strict_relevance: bool = True,
    allow_qa: bool = False
) -> pd.DataFrame:
    """
    Searches across:
    1. Kerala IT Parks: Infopark Kochi (direct scraper & targeted) & Technopark Trivandrum
    2. Core JobSpy aggregators (Naukri, Indeed, LinkedIn, Glassdoor, Google)
    3. Free open tech APIs (RemoteOK, Remotive, Jobicy, Himalayas, Arbeitnow)
    4. Targeted enterprise & startup portals (TCS, Oracle, Wellfound, Superset, Workday, Internshala, Infosys, Wipro)
    """
    roles = [r.strip() for r in search_term.split(",") if r.strip()]
    if not roles:
        return pd.DataFrame()

    if not sites:
        sites = ["naukri", "indeed", "linkedin", "glassdoor", "infopark", "technopark", "tcs", "wellfound"]

    all_dfs = []

    country_indeed = detect_country(location)
    cleaned_loc = clean_location_for_search(location)

    jobspy_core = {"linkedin", "indeed", "zip_recruiter", "glassdoor", "google", "bayt", "naukri", "bdjobs", "hellowork", "seek"}
    jobspy_sites = [s for s in sites if s in jobspy_core]

    # Incompatible regional portal protection for India searches
    if country_indeed == "india":
        for incompatible in ["zip_recruiter", "seek", "bdjobs", "bayt"]:
            if incompatible in jobspy_sites:
                jobspy_sites.remove(incompatible)

    # Kerala IT Park flags
    use_infopark_direct = "infopark" in sites

    # API flags
    use_remoteok = "remoteok" in sites
    use_remotive = "remotive" in sites
    use_jobicy = "jobicy" in sites
    use_himalayas = "himalayas" in sites
    use_arbeitnow = "arbeitnow" in sites

    # Targeted employer & portal flags
    active_targeted = [portal for portal in TARGETED_PORTALS if portal in sites]

    # Search engine base to use for targeted portal searches (prefer Naukri & Indeed)
    targeted_search_engines = [s for s in ["naukri", "indeed", "glassdoor"] if s in jobspy_sites]
    if not targeted_search_engines:
        targeted_search_engines = ["naukri", "indeed"]

    for role in roles:
        # 1. Direct Kerala Infopark Scraper
        if use_infopark_direct:
            df_info = scrape_infopark(role, limit=results_wanted)
            if not df_info.empty:
                all_dfs.append(df_info)

        # 2. Core JobSpy Scraper (General search)
        if jobspy_sites:
            try:
                df_jobspy = scrape_jobs(
                    site_name=jobspy_sites,
                    search_term=role,
                    location=cleaned_loc if cleaned_loc else None,
                    results_wanted=results_wanted,
                    is_remote=is_remote,
                    country_indeed=country_indeed
                )
                if df_jobspy is not None and not df_jobspy.empty:
                    all_dfs.append(df_jobspy)
            except Exception as e:
                print(f"JobSpy scrape error for role '{role}': {e}")

        # 3. Targeted Enterprise & Regional Hub Portals (Technopark, TCS, Oracle, Wellfound, Superset, etc.)
        for portal_key in active_targeted:
            portal_cfg = TARGETED_PORTALS[portal_key]
            portal_query = f"{role} {portal_cfg['query_suffix']}"
            try:
                df_targeted = scrape_jobs(
                    site_name=targeted_search_engines,
                    search_term=portal_query,
                    location=cleaned_loc if cleaned_loc else None,
                    results_wanted=max(3, results_wanted // 2),
                    is_remote=is_remote,
                    country_indeed=country_indeed
                )
                if df_targeted is not None and not df_targeted.empty:
                    df_targeted['site'] = portal_cfg['site_label']
                    if portal_cfg.get("company_name"):
                        df_targeted['company'] = df_targeted['company'].fillna(portal_cfg['company_name'])
                    all_dfs.append(df_targeted)
            except Exception as e:
                print(f"Targeted search error for portal '{portal_key}': {e}")

        # 4. Free Open Tech APIs
        if use_remoteok:
            df_rok = scrape_remoteok(role, limit=results_wanted)
            if not df_rok.empty:
                all_dfs.append(df_rok)

        if use_remotive:
            df_rem = scrape_remotive(role, limit=results_wanted)
            if not df_rem.empty:
                all_dfs.append(df_rem)

        if use_jobicy:
            df_jobicy = scrape_jobicy(role, limit=results_wanted)
            if not df_jobicy.empty:
                all_dfs.append(df_jobicy)

        if use_himalayas:
            df_hima = scrape_himalayas(role, limit=results_wanted)
            if not df_hima.empty:
                all_dfs.append(df_hima)

        if use_arbeitnow:
            df_arb = scrape_arbeitnow(role, limit=results_wanted)
            if not df_arb.empty:
                all_dfs.append(df_arb)

    if not all_dfs:
        return pd.DataFrame()

    combined_df = pd.concat(all_dfs, ignore_index=True)

    standard_cols = [
        'title', 'company', 'location', 'site', 'job_url', 'job_url_direct',
        'min_amount', 'max_amount', 'currency', 'is_remote', 'emails',
        'description', 'date_posted', 'job_level', 'detected_level', 'experience_tier',
        'company_rating', 'company_reviews_count'
    ]
    for col in standard_cols:
        if col not in combined_df.columns:
            combined_df[col] = None

    # Deduplicate by title and company
    combined_df['title_clean'] = combined_df['title'].astype(str).str.lower().str.strip()
    combined_df['comp_clean'] = combined_df['company'].astype(str).str.lower().str.strip()
    combined_df = combined_df.drop_duplicates(subset=['title_clean', 'comp_clean']).drop(columns=['title_clean', 'comp_clean'])

    # 1. Location Compatibility Check (Ensure on-site German/foreign jobs don't leak into India searches)
    if location and not is_remote:
        def loc_check(row):
            j_loc = row.get('location')
            j_rem = bool(row.get('is_remote'))
            return is_location_compatible(j_loc, location, is_remote_requested=is_remote, is_job_remote=j_rem)

        combined_df = combined_df[combined_df.apply(loc_check, axis=1)]

    # 2. Strict Role Relevance Filtering (Filter out HR, QA, Supply Chain, Sales, etc.)
    if strict_relevance:
        def role_check(row):
            t = row.get('title')
            return is_role_relevant(t, roles, allow_qa=allow_qa)

        combined_df = combined_df[combined_df.apply(role_check, axis=1)]

    # Resolve direct emails from JD or snippet
    def resolve_email(row):
        existing = row.get('emails')
        if isinstance(existing, list) and len(existing) > 0:
            return ", ".join(existing)
        elif isinstance(existing, str) and len(existing.strip()) > 0 and existing.lower() != 'nan':
            return existing.strip()

        desc = row.get('description') or ""
        found = find_emails_in_text(str(desc))
        return ", ".join(found) if found else ""

    combined_df['contact_email'] = combined_df.apply(resolve_email, axis=1)

    # Classify experience level for all discovered jobs
    def classify_row(row):
        t = row.get('title')
        d = row.get('description')
        jl = row.get('job_level')
        return classify_job_level(t, d, jl)

    level_results = combined_df.apply(classify_row, axis=1)
    combined_df['experience_tier'] = [item['tier'] for item in level_results]
    combined_df['detected_level'] = [item['label'] for item in level_results]

    # Salary filter
    if min_salary and min_salary > 0:
        def salary_matches(row):
            min_amt = row.get('min_amount')
            max_amt = row.get('max_amount')
            if pd.notna(min_amt) and min_amt >= min_salary:
                return True
            if pd.notna(max_amt) and max_amt >= min_salary:
                return True
            return pd.isna(min_amt) and pd.isna(max_amt)

        combined_df = combined_df[combined_df.apply(salary_matches, axis=1)]

    # Experience level filter (Fresher vs Junior vs Mid vs Senior)
    combined_df = filter_by_experience(combined_df, experience_level)

    # Sort by date posted (most recent first)
    try:
        combined_df['_sort_date'] = pd.to_datetime(combined_df['date_posted'], errors='coerce', dayfirst=True)
        combined_df = combined_df.sort_values(by='_sort_date', ascending=False, na_position='last').drop(columns=['_sort_date'])
    except Exception:
        pass

    combined_df['company'] = combined_df['company'].fillna("Undisclosed Company")
    combined_df['location'] = combined_df['location'].fillna("Location Not Specified")
    combined_df['title'] = combined_df['title'].fillna(roles[0])

    return combined_df.reset_index(drop=True)
