import html
import os
import re
import sys
import urllib.parse
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
from bs4 import BeautifulSoup

from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

# Ensure project root is on sys.path so `modules` imports cleanly
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

load_dotenv(os.path.join(BASE_DIR, ".env"), override=True)

from modules.ai_generator import (
    check_ollama_status,
    generate_cover_letter,
    match_cv_to_job,
)
from modules.database import (
    create_or_update_application,
    get_application_stats,
    get_candidate_profile,
    get_job,
    init_db,
    list_applications,
    list_jobs,
    make_job_id,
    prune_unapplied_jobs,
    save_single_job,
    update_application_status,
    update_job_email,
    update_job_match,
    upsert_candidate_profile,
)
from modules.email_sender import send_job_application, test_gmail_connection
from modules.job_searcher import deep_scan_job_url_for_email, search_jobs
from modules.resume_parser import extract_text_from_pdf

RESUMES_DIR = os.path.join(BASE_DIR, "resumes")
os.makedirs(RESUMES_DIR, exist_ok=True)

app = FastAPI(
    title="JobPilot AI REST API",
    description="FastAPI + LangChain + SQLite backend for automated job discovery, CV matching, and human-approved email applications.",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    prune_unapplied_jobs()
    # Refresh stored ambitionbox URLs in SQLite
    for j in list_jobs(limit=500):
        new_ab = _resolve_ambitionbox_url(j.get("company", ""))
        if j.get("ambitionbox_url") != new_ab:
            j["ambitionbox_url"] = new_ab
            save_single_job(j)
    # Seed candidate profile from .env if DB is empty
    existing = get_candidate_profile()
    if not existing:
        resume_filename = ""
        resume_text = ""
        default_pdf = os.path.join(RESUMES_DIR, "resume.pdf")
        if os.path.exists(default_pdf):
            try:
                with open(default_pdf, "rb") as f:
                    resume_text = extract_text_from_pdf(f)
                resume_filename = "resume.pdf"
            except Exception:
                pass
        upsert_candidate_profile(
            name=os.getenv("CANDIDATE_NAME", ""),
            email=os.getenv("CANDIDATE_EMAIL", os.getenv("GMAIL_SENDER_EMAIL", "")),
            phone=os.getenv("CANDIDATE_PHONE", ""),
            linkedin=os.getenv("CANDIDATE_LINKEDIN", ""),
            portfolio=os.getenv("CANDIDATE_PORTFOLIO", ""),
            resume_filename=resume_filename,
            resume_text=resume_text,
        )


# ---------------------------------------------------------
# Pydantic Schemas
# ---------------------------------------------------------
class ProfileUpdateRequest(BaseModel):
    name: str = ""
    email: str = ""
    phone: str = ""
    linkedin: str = ""
    portfolio: str = ""
    resume_text: Optional[str] = None


class JobSearchRequest(BaseModel):
    search_terms: str
    location: str = "India"
    sites: List[str] = ["infopark", "technopark", "naukri", "indeed", "glassdoor", "linkedin"]
    results_wanted: int = 10
    is_remote: bool = False
    experience_level: str = "All Experience Levels"
    min_salary_inr: int = 0
    strict_role_relevance: bool = True
    allow_qa_roles: bool = False


class ScanEmailRequest(BaseModel):
    job: Optional[Dict[str, Any]] = None


class MatchRequest(BaseModel):
    provider: str = "Local (Ollama)"
    model_name: str = "qwen2.5-coder:7b"
    api_key: Optional[str] = None
    ollama_base_url: Optional[str] = None
    job: Optional[Dict[str, Any]] = None


class GenerateLetterRequest(BaseModel):
    job_id: str
    provider: str = "Local (Ollama)"
    model_name: str = "qwen2.5-coder:7b"
    api_key: Optional[str] = None
    ollama_base_url: Optional[str] = None
    job: Optional[Dict[str, Any]] = None


class SendApplicationRequest(BaseModel):
    recipient_email: str
    subject: str
    cover_letter: str
    sender_email: Optional[str] = None
    app_password: Optional[str] = None


class RejectApplicationRequest(BaseModel):
    reason: str = "Rejected by user during human review."


class GmailTestRequest(BaseModel):
    sender_email: Optional[str] = None
    app_password: Optional[str] = None


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------
def _resolve_ai_creds(provider: str, api_key: Optional[str], ollama_base_url: Optional[str]):
    base_url = (ollama_base_url or os.getenv("OLLAMA_BASE_URL") or "http://localhost:11434").strip()
    key = (api_key or "").strip()
    if not key:
        if provider in ("Google Gemini", "gemini"):
            key = os.getenv("GEMINI_API_KEY", "").strip()
        elif provider in ("OpenAI", "openai"):
            key = os.getenv("OPENAI_API_KEY", "").strip()
    return key or None, base_url


def _resolve_gmail_creds(sender_email: Optional[str], app_password: Optional[str]):
    sender = (sender_email or os.getenv("GMAIL_SENDER_EMAIL") or "").strip()
    pw = (app_password or os.getenv("GMAIL_APP_PASSWORD") or "").strip()
    return sender, pw


def _format_salary_display(row) -> str:
    """Formats salary cleanly in LPA or Monthly (matching app.py)."""
    min_a = row.get("min_amount")
    max_a = row.get("max_amount")
    interval = str(row.get("interval") or "").lower()
    currency = str(row.get("currency") or "$").strip()

    if pd.isna(min_a) and pd.isna(max_a):
        return "Undisclosed"

    is_inr = (currency.upper() in ["INR", "₹", "RS", "RS."]) or (pd.notna(min_a) and min_a > 10000)

    if is_inr:
        if interval == "monthly" or (pd.notna(min_a) and min_a <= 50000 and (pd.isna(max_a) or max_a <= 50000)):
            if pd.notna(min_a) and pd.notna(max_a) and min_a != max_a:
                return f"₹{int(min_a):,} - ₹{int(max_a):,} / mo"
            elif pd.notna(min_a):
                return f"₹{int(min_a):,} / mo"
        else:
            if pd.notna(min_a) and min_a >= 100000:
                lpa_min = f"₹{min_a / 100000:.1f} LPA".replace(".0 LPA", " LPA")
                if pd.notna(max_a) and max_a >= 100000:
                    lpa_max = f"₹{max_a / 100000:.1f} LPA".replace(".0 LPA", " LPA")
                    return f"{lpa_min} - {lpa_max}" if lpa_min != lpa_max else lpa_min
                return lpa_min

    curr_sym = "₹" if is_inr else currency
    if pd.notna(min_a) and pd.notna(max_a):
        return f"{curr_sym}{int(min_a):,} - {curr_sym}{int(max_a):,}"
    elif pd.notna(min_a):
        return f"{curr_sym}{int(min_a):,}"
    elif pd.notna(max_a):
        return f"Up to {curr_sym}{int(max_a):,}"
    return "Undisclosed"


_AMBITIONBOX_CACHE: Dict[str, str] = {}
_GENERIC_COMPANY_WORDS = {
    "software", "technologies", "technology", "solutions", "solution", "services",
    "service", "systems", "system", "private", "limited", "pvt", "ltd", "llp",
    "inc", "corp", "corporation", "india", "global", "group", "tech", "labs",
    "lab", "consulting", "consultancy", "digital", "ventures", "studio", "studios",
    "the", "and", "of", "by", "co", "company", "ai", "data",
    "training", "institute", "institutes", "academy", "center", "centre",
}


def _resolve_ambitionbox_url(company: str) -> str:
    """
    Resolves a company's exact AmbitionBox reviews URL via AmbitionBox's search API,
    verifying name overlap so unrelated promoted companies (e.g. HCLTech) are rejected.
    Falls back to https://www.ambitionbox.com/search?q=<company>.
    """
    comp_clean = str(company or "").strip()
    if not comp_clean or comp_clean.lower() == "unknown company":
        return "https://www.ambitionbox.com/"

    cache_key = comp_clean.lower()
    if cache_key in _AMBITIONBOX_CACHE:
        return _AMBITIONBOX_CACHE[cache_key]

    fallback = f"https://www.ambitionbox.com/search?q={urllib.parse.quote(comp_clean)}"
    raw_words = [w for w in re.findall(r"[a-z0-9]+", cache_key) if len(w) >= 2]
    distinctive = [w for w in raw_words if w not in _GENERIC_COMPANY_WORDS]
    if not distinctive:
        distinctive = raw_words

    try:
        resp = requests.get(
            f"https://www.ambitionbox.com/api/v2/search?category=company&query={urllib.parse.quote(comp_clean)}",
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            timeout=3,
        )
        if resp.status_code == 200:
            items = resp.json().get("data") or []
            for item in items[:5]:
                slug = str(item.get("url") or "").strip()
                cand_name = str(item.get("name") or "").lower()
                if not slug:
                    continue
                cand_tokens = set(re.findall(r"[a-z0-9]+", f"{cand_name} {slug.lower()}"))
                if distinctive and any(w in cand_tokens for w in distinctive):
                    resolved = f"https://www.ambitionbox.com/reviews/{slug}-reviews"
                    _AMBITIONBOX_CACHE[cache_key] = resolved
                    return resolved
    except Exception:
        pass

    _AMBITIONBOX_CACHE[cache_key] = fallback
    return fallback


def _clean_html_description(raw_desc: str) -> str:
    """Converts HTML job descriptions (from Jobicy/RemoteOK/Arbeitnow) into clean readable text."""
    text = str(raw_desc or "").strip()
    if not text or text.lower() == "nan":
        return ""
    text = html.unescape(text)
    if "<" in text and ">" in text:
        soup = BeautifulSoup(text, "html.parser")
        for li in soup.find_all("li"):
            li.insert_before("• ")
            li.append("\n")
        for tag in soup.find_all(["p", "h1", "h2", "h3", "h4", "br", "div"]):
            tag.append("\n")
        text = soup.get_text()
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def _df_to_job_dicts(df) -> List[Dict[str, Any]]:
    if df is None or df.empty:
        return []
    records: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        def _clean(val, default=""):
            if val is None or (isinstance(val, float) and val != val):
                return default
            s = str(val)
            return default if s.lower() == "nan" else val

        company = str(_clean(row.get("company"), "Unknown Company"))
        comp_q = urllib.parse.quote(company.strip())
        rating_val = _clean(row.get("company_rating"), None)
        reviews_val = _clean(row.get("company_reviews_count"), None)
        hr_email = str(_clean(row.get("contact_email"), "") or _clean(row.get("hr_email"), ""))
        exp_level = str(_clean(row.get("detected_level"), "") or _clean(row.get("experience_level"), "All Levels"))

        item: Dict[str, Any] = {
            "title": str(_clean(row.get("title"), "Untitled Role")),
            "company": company,
            "location": str(_clean(row.get("location"), "")),
            "site": str(_clean(row.get("site"), "")),
            "job_url": str(_clean(row.get("job_url"), "")),
            "description": _clean_html_description(str(_clean(row.get("description"), ""))),
            "hr_email": hr_email,
            "salary_display": _format_salary_display(row),
            "experience_level": exp_level,
            "date_posted": str(_clean(row.get("date_posted"), "")),
            "is_remote": bool(_clean(row.get("is_remote"), False)),
            "company_rating": float(rating_val) if rating_val not in (None, "") else None,
            "company_reviews_count": int(float(reviews_val)) if reviews_val not in (None, "") else None,
            "ambitionbox_url": _resolve_ambitionbox_url(company),
            "glassdoor_url": f"https://www.glassdoor.co.in/Search/results.htm?keyword={comp_q}",
            "match_score": None,
            "match_summary": "",
            "matching_skills": [],
            "missing_skills": [],
        }
        item["id"] = make_job_id(item)
        records.append(item)
    return records


# ---------------------------------------------------------
# Endpoints
# ---------------------------------------------------------
@app.get("/api/health")
def health_check() -> Dict[str, Any]:
    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_ok, ollama_models = check_ollama_status(ollama_url)
    sender, pw = _resolve_gmail_creds(None, None)
    return {
        "status": "ok",
        "ollama_connected": ollama_ok,
        "ollama_models": ollama_models,
        "gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip()),
        "openai_configured": bool(os.getenv("OPENAI_API_KEY", "").strip()),
        "gmail_configured": bool(sender and pw),
        "gmail_sender_email": sender,
        "stats": get_application_stats(),
    }


@app.get("/api/profile")
def api_get_profile() -> Dict[str, Any]:
    profile = get_candidate_profile() or {}
    return {"profile": profile}


@app.put("/api/profile")
def api_update_profile(payload: ProfileUpdateRequest) -> Dict[str, Any]:
    updated = upsert_candidate_profile(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        linkedin=payload.linkedin,
        portfolio=payload.portfolio,
        resume_text=payload.resume_text,
    )
    return {"profile": updated}


@app.post("/api/profile/resume")
async def api_upload_resume(file: UploadFile = File(...)) -> Dict[str, Any]:
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty.")

    safe_name = os.path.basename(file.filename)
    save_path = os.path.join(RESUMES_DIR, safe_name)
    with open(save_path, "wb") as f:
        f.write(content)

    # Also keep resume.pdf synced as the active default attachment
    default_path = os.path.join(RESUMES_DIR, "resume.pdf")
    if save_path != default_path:
        with open(default_path, "wb") as f:
            f.write(content)

    import io
    resume_text = extract_text_from_pdf(io.BytesIO(content))
    existing = get_candidate_profile() or {}
    updated = upsert_candidate_profile(
        name=existing.get("name", ""),
        email=existing.get("email", ""),
        phone=existing.get("phone", ""),
        linkedin=existing.get("linkedin", ""),
        portfolio=existing.get("portfolio", ""),
        resume_filename=safe_name,
        resume_text=resume_text,
    )
    return {"profile": updated, "extracted_chars": len(resume_text)}


@app.post("/api/jobs/search")
def api_search_jobs(payload: JobSearchRequest) -> Dict[str, Any]:
    terms = [t.strip() for t in payload.search_terms.split(",") if t.strip()]
    if not terms:
        raise HTTPException(status_code=400, detail="Provide at least one job designation or keyword.")

    df = search_jobs(
        search_term=payload.search_terms,
        location=payload.location,
        sites=payload.sites,
        results_wanted=payload.results_wanted,
        is_remote=payload.is_remote,
        min_salary=float(payload.min_salary_inr) if payload.min_salary_inr > 0 else None,
        experience_level=payload.experience_level,
        strict_relevance=payload.strict_role_relevance,
        allow_qa=payload.allow_qa_roles,
    )
    job_dicts = _df_to_job_dicts(df)
    return {"count": len(job_dicts), "jobs": job_dicts}


@app.get("/api/jobs")
def api_list_jobs(limit: int = 200) -> Dict[str, Any]:
    jobs = list_jobs(limit=limit)
    return {"count": len(jobs), "jobs": jobs}


def _get_or_persist_job(job_id: str, job_payload: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    job = get_job(job_id)
    if not job and job_payload:
        job_payload["id"] = job_id
        job = save_single_job(job_payload)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found.")
    return job


@app.post("/api/jobs/{job_id}/scan-email")
def api_scan_job_email(job_id: str, payload: Optional[ScanEmailRequest] = None) -> Dict[str, Any]:
    job = _get_or_persist_job(job_id, payload.job if payload else None)
    email = deep_scan_job_url_for_email(job.get("job_url", ""), timeout=6)
    if email:
        job = update_job_email(job_id, email) or job
    return {"found": bool(email), "hr_email": email, "job": job}


@app.post("/api/jobs/{job_id}/match")
def api_match_job(job_id: str, payload: MatchRequest) -> Dict[str, Any]:
    job = _get_or_persist_job(job_id, payload.job)
    profile = get_candidate_profile() or {}
    resume_text = profile.get("resume_text", "")
    api_key, base_url = _resolve_ai_creds(payload.provider, payload.api_key, payload.ollama_base_url)

    result = match_cv_to_job(
        job_title=job["title"],
        company=job["company"],
        job_description=job.get("description", ""),
        resume_text=resume_text,
        provider=payload.provider,
        model_name=payload.model_name,
        api_key=api_key,
        ollama_base_url=base_url,
    )
    updated_job = update_job_match(
        job_id=job_id,
        match_score=result["match_score"],
        match_summary=result["match_summary"],
        matching_skills=result["matching_skills"],
        missing_skills=result["missing_skills"],
    )
    return {"match": result, "job": updated_job}


@app.post("/api/applications/generate")
def api_generate_application(payload: GenerateLetterRequest) -> Dict[str, Any]:
    job = _get_or_persist_job(payload.job_id, payload.job)

    profile = get_candidate_profile() or {}
    candidate_info = {
        "name": profile.get("name", ""),
        "email": profile.get("email", ""),
        "phone": profile.get("phone", ""),
        "linkedin": profile.get("linkedin", ""),
        "portfolio": profile.get("portfolio", ""),
    }
    api_key, base_url = _resolve_ai_creds(payload.provider, payload.api_key, payload.ollama_base_url)

    try:
        letter = generate_cover_letter(
            job_title=job["title"],
            company=job["company"],
            job_description=job.get("description", ""),
            resume_text=profile.get("resume_text", ""),
            candidate_info=candidate_info,
            location=job.get("location", ""),
            provider=payload.provider,
            model_name=payload.model_name,
            api_key=api_key,
            ollama_base_url=base_url,
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI generation failed: {e}")

    subject = f"Application for {job['title']} - {candidate_info.get('name') or 'Candidate'}"
    app_record = create_or_update_application(
        job_id=job["id"],
        job_title=job["title"],
        company=job["company"],
        recipient_email=job.get("hr_email", ""),
        subject=subject,
        cover_letter=letter,
        status="draft",
    )
    return {"application": app_record}


@app.post("/api/applications/{app_id}/reject")
def api_reject_application(app_id: int, payload: RejectApplicationRequest) -> Dict[str, Any]:
    updated = update_application_status(
        app_id=app_id,
        status="rejected",
        error_message=payload.reason,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Application draft not found.")
    return {"application": updated}


@app.post("/api/applications/{app_id}/send")
def api_send_application(app_id: int, payload: SendApplicationRequest) -> Dict[str, Any]:
    sender, pw = _resolve_gmail_creds(payload.sender_email, payload.app_password)
    if not sender or not pw:
        raise HTTPException(
            status_code=400,
            detail="Gmail sender email and App Password are required (configure in .env or Settings).",
        )
    if not payload.recipient_email or "@" not in payload.recipient_email:
        raise HTTPException(status_code=400, detail="Valid target HR/recruiter email is required.")

    # Mark explicitly approved by human first
    updated = update_application_status(
        app_id=app_id,
        status="approved",
        recipient_email=payload.recipient_email.strip(),
        subject=payload.subject.strip(),
        cover_letter=payload.cover_letter,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Application draft not found.")

    # Load resume attachment if available
    profile = get_candidate_profile() or {}
    resume_filename = profile.get("resume_filename") or "resume.pdf"
    resume_bytes: Optional[bytes] = None
    candidate_path = os.path.join(RESUMES_DIR, resume_filename)
    if not os.path.exists(candidate_path):
        candidate_path = os.path.join(RESUMES_DIR, "resume.pdf")
        resume_filename = "resume.pdf"
    if os.path.exists(candidate_path):
        with open(candidate_path, "rb") as f:
            resume_bytes = f.read()

    ok, msg = send_job_application(
        sender_email=sender,
        app_password=pw,
        recipient_email=payload.recipient_email.strip(),
        subject=payload.subject.strip(),
        body_text=payload.cover_letter,
        resume_bytes=resume_bytes,
        resume_filename=resume_filename if resume_bytes else None,
    )

    if ok:
        final_app = update_application_status(app_id=app_id, status="sent", error_message="")
        return {"success": True, "message": msg, "application": final_app}
    else:
        final_app = update_application_status(app_id=app_id, status="failed", error_message=msg)
        raise HTTPException(status_code=502, detail=msg)


@app.get("/api/applications")
def api_list_applications(limit: int = 200) -> Dict[str, Any]:
    apps = list_applications(limit=limit)
    return {"count": len(apps), "applications": apps, "stats": get_application_stats()}


@app.post("/api/gmail/test")
def api_test_gmail(payload: GmailTestRequest) -> Dict[str, Any]:
    sender, pw = _resolve_gmail_creds(payload.sender_email, payload.app_password)
    ok, msg = test_gmail_connection(sender, pw)
    return {"success": ok, "message": msg}
