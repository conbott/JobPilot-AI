import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "jobpilot.db")


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection() -> sqlite3.Connection:
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Initializes SQLite tables for candidate profile, discovered jobs, and applications."""
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS candidate_profile (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                name TEXT DEFAULT '',
                email TEXT DEFAULT '',
                phone TEXT DEFAULT '',
                linkedin TEXT DEFAULT '',
                portfolio TEXT DEFAULT '',
                resume_filename TEXT DEFAULT '',
                resume_text TEXT DEFAULT '',
                updated_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT DEFAULT '',
                site TEXT DEFAULT '',
                job_url TEXT DEFAULT '',
                description TEXT DEFAULT '',
                hr_email TEXT DEFAULT '',
                salary_display TEXT DEFAULT 'Undisclosed',
                experience_level TEXT DEFAULT 'All Levels',
                date_posted TEXT DEFAULT '',
                is_remote INTEGER DEFAULT 0,
                company_rating REAL,
                company_reviews_count INTEGER,
                ambitionbox_url TEXT DEFAULT '',
                glassdoor_url TEXT DEFAULT '',
                match_score INTEGER,
                match_summary TEXT DEFAULT '',
                matching_skills TEXT DEFAULT '[]',
                missing_skills TEXT DEFAULT '[]',
                created_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                job_title TEXT NOT NULL,
                company TEXT NOT NULL,
                recipient_email TEXT DEFAULT '',
                subject TEXT DEFAULT '',
                cover_letter TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'draft',
                error_message TEXT DEFAULT '',
                created_at TEXT,
                updated_at TEXT,
                sent_at TEXT
            )
        """)
        conn.commit()


def make_job_id(job: Dict[str, Any]) -> str:
    raw = str(job.get("job_url") or f"{job.get('title','')}|{job.get('company','')}|{job.get('location','')}")
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


def get_candidate_profile() -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM candidate_profile WHERE id = 1").fetchone()
        return dict(row) if row else None


def upsert_candidate_profile(
    name: str = "",
    email: str = "",
    phone: str = "",
    linkedin: str = "",
    portfolio: str = "",
    resume_filename: Optional[str] = None,
    resume_text: Optional[str] = None,
) -> Dict[str, Any]:
    init_db()
    existing = get_candidate_profile() or {}
    final_filename = resume_filename if resume_filename is not None else existing.get("resume_filename", "")
    final_text = resume_text if resume_text is not None else existing.get("resume_text", "")
    now = _utc_now()

    with get_connection() as conn:
        conn.execute("""
            INSERT INTO candidate_profile (
                id, name, email, phone, linkedin, portfolio, resume_filename, resume_text, updated_at
            ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                email = excluded.email,
                phone = excluded.phone,
                linkedin = excluded.linkedin,
                portfolio = excluded.portfolio,
                resume_filename = excluded.resume_filename,
                resume_text = excluded.resume_text,
                updated_at = excluded.updated_at
        """, (name, email, phone, linkedin, portfolio, final_filename, final_text, now))
        conn.commit()

    return get_candidate_profile() or {}


def _deserialize_job(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    d["is_remote"] = bool(d.get("is_remote"))
    for key in ("matching_skills", "missing_skills"):
        try:
            d[key] = json.loads(d.get(key) or "[]")
        except Exception:
            d[key] = []
    return d


def save_jobs(jobs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    init_db()
    now = _utc_now()
    saved: List[Dict[str, Any]] = []

    with get_connection() as conn:
        for job in jobs:
            job_id = str(job.get("id") or make_job_id(job))
            title = str(job.get("title") or "Untitled Role")
            company = str(job.get("company") or "Unknown Company")
            location = str(job.get("location") or "")
            site = str(job.get("site") or "")
            job_url = str(job.get("job_url") or "")
            description = str(job.get("description") or "")
            hr_email = str(job.get("hr_email") or "")
            salary_display = str(job.get("salary_display") or "Undisclosed")
            experience_level = str(job.get("experience_level") or "All Levels")
            date_posted = str(job.get("date_posted") or "")
            is_remote = 1 if job.get("is_remote") else 0
            rating = job.get("company_rating")
            if rating is not None:
                try:
                    rating = float(rating)
                except (TypeError, ValueError):
                    rating = None
            reviews = job.get("company_reviews_count")
            if reviews is not None:
                try:
                    reviews = int(reviews)
                except (TypeError, ValueError):
                    reviews = None
            ambitionbox_url = str(job.get("ambitionbox_url") or "")
            glassdoor_url = str(job.get("glassdoor_url") or "")

            conn.execute("""
                INSERT INTO jobs (
                    id, title, company, location, site, job_url, description, hr_email,
                    salary_display, experience_level, date_posted, is_remote,
                    company_rating, company_reviews_count, ambitionbox_url, glassdoor_url,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    company = excluded.company,
                    location = excluded.location,
                    site = excluded.site,
                    job_url = excluded.job_url,
                    description = CASE WHEN length(excluded.description) > length(jobs.description) THEN excluded.description ELSE jobs.description END,
                    hr_email = CASE WHEN excluded.hr_email != '' THEN excluded.hr_email ELSE jobs.hr_email END,
                    salary_display = excluded.salary_display,
                    experience_level = excluded.experience_level,
                    date_posted = excluded.date_posted,
                    is_remote = excluded.is_remote,
                    company_rating = COALESCE(excluded.company_rating, jobs.company_rating),
                    company_reviews_count = COALESCE(excluded.company_reviews_count, jobs.company_reviews_count),
                    ambitionbox_url = excluded.ambitionbox_url,
                    glassdoor_url = excluded.glassdoor_url
            """, (
                job_id, title, company, location, site, job_url, description, hr_email,
                salary_display, experience_level, date_posted, is_remote,
                rating, reviews, ambitionbox_url, glassdoor_url, now
            ))
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            if row:
                saved.append(_deserialize_job(row))
        conn.commit()

    return saved


def save_single_job(job: Dict[str, Any]) -> Dict[str, Any]:
    """Persists a single job into SQLite (used only when matching, scanning, or applying)."""
    res = save_jobs([job])
    return res[0] if res else job


def prune_unapplied_jobs() -> int:
    """Removes searched jobs that are not referenced by any application record to keep SQLite compact."""
    init_db()
    with get_connection() as conn:
        cur = conn.execute("""
            DELETE FROM jobs
            WHERE id NOT IN (SELECT DISTINCT job_id FROM applications)
        """)
        conn.commit()
        return cur.rowcount


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        return _deserialize_job(row) if row else None


def list_jobs(limit: int = 200) -> List[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
        return [_deserialize_job(r) for r in rows]


def update_job_email(job_id: str, hr_email: str) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        conn.execute("UPDATE jobs SET hr_email = ? WHERE id = ?", (hr_email, job_id))
        conn.commit()
    return get_job(job_id)


def update_job_match(
    job_id: str,
    match_score: int,
    match_summary: str,
    matching_skills: List[str],
    missing_skills: List[str],
) -> Optional[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        conn.execute("""
            UPDATE jobs
            SET match_score = ?, match_summary = ?, matching_skills = ?, missing_skills = ?
            WHERE id = ?
        """, (
            int(match_score),
            match_summary,
            json.dumps(matching_skills),
            json.dumps(missing_skills),
            job_id,
        ))
        conn.commit()
    return get_job(job_id)


def create_or_update_application(
    job_id: str,
    job_title: str,
    company: str,
    recipient_email: str,
    subject: str,
    cover_letter: str,
    status: str = "draft",
    app_id: Optional[int] = None,
) -> Dict[str, Any]:
    init_db()
    now = _utc_now()
    with get_connection() as conn:
        if app_id:
            conn.execute("""
                UPDATE applications
                SET recipient_email = ?, subject = ?, cover_letter = ?, status = ?, updated_at = ?
                WHERE id = ?
            """, (recipient_email, subject, cover_letter, status, now, app_id))
            target_id = app_id
        else:
            cur = conn.execute("""
                INSERT INTO applications (
                    job_id, job_title, company, recipient_email, subject, cover_letter,
                    status, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (job_id, job_title, company, recipient_email, subject, cover_letter, status, now, now))
            target_id = cur.lastrowid
        conn.commit()
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (target_id,)).fetchone()
        return dict(row) if row else {}


def update_application_status(
    app_id: int,
    status: str,
    error_message: str = "",
    recipient_email: Optional[str] = None,
    subject: Optional[str] = None,
    cover_letter: Optional[str] = None,
) -> Optional[Dict[str, Any]]:
    init_db()
    now = _utc_now()
    sent_at = now if status == "sent" else None
    with get_connection() as conn:
        existing = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        if not existing:
            return None
        conn.execute("""
            UPDATE applications
            SET status = ?,
                error_message = ?,
                recipient_email = COALESCE(?, recipient_email),
                subject = COALESCE(?, subject),
                cover_letter = COALESCE(?, cover_letter),
                updated_at = ?,
                sent_at = COALESCE(?, sent_at)
            WHERE id = ?
        """, (status, error_message, recipient_email, subject, cover_letter, now, sent_at, app_id))
        conn.commit()
        row = conn.execute("SELECT * FROM applications WHERE id = ?", (app_id,)).fetchone()
        return dict(row) if row else None


def list_applications(limit: int = 200) -> List[Dict[str, Any]]:
    init_db()
    with get_connection() as conn:
        rows = conn.execute("""
            SELECT
                a.*,
                j.location AS job_location,
                j.site AS job_site,
                j.job_url AS job_url,
                j.description AS job_description,
                j.salary_display AS salary_display,
                j.experience_level AS experience_level,
                j.ambitionbox_url AS ambitionbox_url,
                j.glassdoor_url AS glassdoor_url,
                j.match_score AS match_score
            FROM applications a
            LEFT JOIN jobs j ON a.job_id = j.id
            ORDER BY a.updated_at DESC, a.id DESC
            LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]


def get_application_stats() -> Dict[str, int]:
    init_db()
    with get_connection() as conn:
        total_jobs = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
        sent = conn.execute("SELECT COUNT(*) FROM applications WHERE status = 'sent'").fetchone()[0]
        drafts = conn.execute("SELECT COUNT(*) FROM applications WHERE status = 'draft'").fetchone()[0]
        rejected = conn.execute("SELECT COUNT(*) FROM applications WHERE status = 'rejected'").fetchone()[0]
        return {
            "total_jobs_stored": total_jobs,
            "applications_sent": sent,
            "applications_draft": drafts,
            "applications_rejected": rejected,
        }
