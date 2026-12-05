import os
import urllib.parse
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

# Load local environment variables from .env
load_dotenv(override=True)

import importlib
import modules.job_searcher
importlib.reload(modules.job_searcher)
from modules.job_searcher import search_jobs, deep_scan_job_url_for_email
from modules.ai_generator import check_ollama_status, generate_cover_letter
from modules.email_sender import test_gmail_connection, send_job_application
from modules.resume_parser import extract_text_from_pdf

# ---------------------------------------------------------
# Page Setup
# ---------------------------------------------------------
st.set_page_config(
    page_title="AutoJob Assistant",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional SaaS Styling
st.markdown("""
<style>
    /* Typography & Layout */
    .block-container {
        padding-top: 2rem;
        padding-bottom: 3rem;
    }
    
    /* Modern Badges */
    .badge-site {
        background-color: rgba(148, 163, 184, 0.12);
        color: inherit;
        border: 1px solid rgba(148, 163, 184, 0.25);
        font-size: 0.73rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.4px;
        display: inline-block;
    }
    .badge-level {
        background-color: rgba(59, 130, 246, 0.1);
        color: #3b82f6;
        border: 1px solid rgba(59, 130, 246, 0.25);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 500;
        display: inline-block;
    }
    .badge-level-fresher {
        background-color: rgba(16, 185, 129, 0.1);
        color: #10b981;
        border: 1px solid rgba(16, 185, 129, 0.25);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 500;
        display: inline-block;
    }
    .badge-email-found {
        background-color: rgba(16, 185, 129, 0.12);
        color: #10b981;
        border: 1px solid rgba(16, 185, 129, 0.28);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 500;
        display: inline-block;
    }
    .badge-email-missing {
        background-color: rgba(148, 163, 184, 0.08);
        color: #94a3b8;
        border: 1px solid rgba(148, 163, 184, 0.2);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        display: inline-block;
    }
    .badge-date {
        background-color: rgba(148, 163, 184, 0.08);
        color: inherit;
        border: 1px solid rgba(148, 163, 184, 0.2);
        font-size: 0.73rem;
        padding: 2px 7px;
        border-radius: 4px;
        display: inline-block;
        opacity: 0.9;
    }
    .badge-rating-good {
        background-color: rgba(245, 158, 11, 0.1);
        color: #d97706;
        border: 1px solid rgba(245, 158, 11, 0.3);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 600;
        display: inline-block;
    }
    .badge-rating-low {
        background-color: rgba(239, 68, 68, 0.1);
        color: #ef4444;
        border: 1px solid rgba(239, 68, 68, 0.3);
        font-size: 0.74rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 600;
        display: inline-block;
    }
    .badge-remote {
        background-color: rgba(99, 102, 241, 0.1);
        color: #6366f1;
        border: 1px solid rgba(99, 102, 241, 0.25);
        font-size: 0.73rem;
        padding: 2px 7px;
        border-radius: 4px;
        font-weight: 500;
        display: inline-block;
    }
    .salary-tag {
        font-weight: 600;
        color: #0ea5e9;
        background-color: rgba(14, 165, 233, 0.08);
        border: 1px solid rgba(14, 165, 233, 0.2);
        padding: 2px 7px;
        border-radius: 4px;
        font-size: 0.75rem;
        display: inline-block;
    }
    .step-box {
        border-left: 3px solid #3b82f6;
        padding: 8px 12px;
        background-color: rgba(128, 128, 128, 0.05);
        border-radius: 0 6px 6px 0;
        margin-bottom: 12px;
        font-size: 0.88rem;
    }
    
    /* Clean Cards */
    .job-card {
        border: 1px solid rgba(128, 128, 128, 0.2);
        background-color: rgba(128, 128, 128, 0.03);
        border-radius: 8px;
        padding: 16px;
        margin-bottom: 14px;
        transition: border-color 0.15s ease-in-out;
    }
    .job-card:hover {
        border-color: rgba(59, 130, 246, 0.4);
    }
</style>
<div id="top-anchor"></div>
<a href="#top-anchor" id="back-to-top" style="
    position: fixed;
    bottom: 20px;
    right: 20px;
    z-index: 9999;
    background: #1e293b;
    color: #f1f5f9 !important;
    border: 1px solid #475569;
    padding: 7px 16px;
    border-radius: 20px;
    font-weight: 600;
    font-size: 0.82rem;
    text-decoration: none;
    box-shadow: 0 4px 12px rgba(0,0,0,0.25);
    display: inline-flex;
    align-items: center;
    cursor: pointer;
">Top</a>
""", unsafe_allow_html=True)


def format_relative_date(date_val) -> str:
    """Computes clean relative time (e.g. Posted today, 3d ago, 2w ago)."""
    if not date_val or pd.isna(date_val):
        return "Active"
    try:
        dt = pd.to_datetime(date_val, errors='coerce', dayfirst=True)
        if pd.isna(dt):
            return "Active"
        today = pd.Timestamp.now().normalize()
        if dt.tzinfo is not None:
            dt = dt.tz_localize(None)
        diff_days = (today - dt.normalize()).days
        if diff_days <= 0:
            return "Posted today"
        elif diff_days == 1:
            return "Yesterday"
        elif diff_days <= 6:
            return f"{diff_days}d ago"
        elif diff_days <= 13:
            return "1w ago"
        elif diff_days <= 27:
            return f"{diff_days // 7}w ago"
        elif diff_days <= 60:
            return "1mo ago"
        elif diff_days <= 120:
            return f"{diff_days // 30}mo ago"
        else:
            return "3mo+ ago"
    except Exception:
        return "Active"


def get_date_badge_html(date_val) -> str:
    """Returns clean styled HTML badge for posting date."""
    rel_text = format_relative_date(date_val)
    return f'<span class="badge-date">{rel_text}</span>'


def get_rating_badge_html(rating, reviews_count=None) -> str:
    """Returns professional rating indicator."""
    if pd.isna(rating) or rating is None:
        return ""
    try:
        r_val = float(rating)
        rc_str = f" ({int(reviews_count)})" if (reviews_count and pd.notna(reviews_count)) else ""
        if r_val < 3.0:
            return f'<span class="badge-rating-low">★ {r_val:.1f} (Low rating{rc_str})</span>'
        else:
            return f'<span class="badge-rating-good">★ {r_val:.1f}{rc_str}</span>'
    except Exception:
        return ""


def get_ambitionbox_url(company: str) -> str:
    """Generates direct search URL for company employee reviews on AmbitionBox."""
    comp_clean = str(company or "").strip()
    return f"https://www.ambitionbox.com/search?keyword={urllib.parse.quote(comp_clean)}&type=companies"


def get_glassdoor_url(company: str) -> str:
    """Generates direct search URL for company employee reviews on Glassdoor."""
    comp_clean = str(company or "").strip()
    return f"https://www.glassdoor.co.in/Search/results.htm?keyword={urllib.parse.quote(comp_clean)}"


def format_salary_display(row):
    """Formats salary cleanly in LPA or Monthly."""
    min_a = row.get('min_amount')
    max_a = row.get('max_amount')
    interval = str(row.get('interval') or "").lower()
    currency = str(row.get('currency') or "$").strip()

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


def get_site_badge_html(site: str) -> str:
    """Returns styled HTML pill badge for the job portal."""
    site_upper = str(site or "WEB").upper()
    return f'<span class="badge-site">{site_upper}</span>'


def get_level_badge_html(detected_level: str, tier: str = "mid") -> str:
    """Returns styled HTML pill badge for the detected experience level."""
    t = str(tier or "mid").lower()
    lbl = str(detected_level or "Mid-Level")
    if t == "fresher_only":
        return f'<span class="badge-level-fresher">{lbl}</span>'
    elif t == "junior":
        return f'<span class="badge-level">{lbl}</span>'
    else:
        return f'<span class="badge-level">{lbl}</span>'


# ---------------------------------------------------------
# Session State & Resume Auto-Persistence
# ---------------------------------------------------------
RESUME_PERSIST_PATH = "resumes/resume.pdf"

if "jobs_df" not in st.session_state:
    st.session_state.jobs_df = pd.DataFrame()
if "selected_job_idx" not in st.session_state:
    st.session_state.selected_job_idx = None
if "cover_letters" not in st.session_state:
    st.session_state.cover_letters = {}
if "applied_jobs" not in st.session_state:
    st.session_state.applied_jobs = set()
if "resume_text" not in st.session_state:
    st.session_state.resume_text = ""
if "resume_bytes" not in st.session_state:
    st.session_state.resume_bytes = None
if "resume_filename" not in st.session_state:
    st.session_state.resume_filename = None

# Automatically restore saved resume if available on startup
if not st.session_state.resume_text and os.path.exists(RESUME_PERSIST_PATH):
    try:
        with open(RESUME_PERSIST_PATH, "rb") as f:
            st.session_state.resume_bytes = f.read()
            st.session_state.resume_filename = "resume.pdf"
            st.session_state.resume_text = extract_text_from_pdf(st.session_state.resume_bytes)
    except Exception as e:
        print(f"Error auto-loading resume: {e}")

# ---------------------------------------------------------
# Sidebar: Configuration
# ---------------------------------------------------------
with st.sidebar:
    st.title("Configuration")
    st.caption("Settings are loaded automatically from `.env` on launch.")

    # 1. Candidate Profile
    with st.expander("1. Candidate Profile", expanded=True):
        candidate_name = st.text_input("Full Name", value=os.getenv("CANDIDATE_NAME", "Steve Samuel"))
        candidate_email = st.text_input("Email Address", value=os.getenv("CANDIDATE_EMAIL", os.getenv("GMAIL_SENDER_EMAIL", "stevesamuel.cse@gmail.com")))
        candidate_phone = st.text_input("Phone Number", value=os.getenv("CANDIDATE_PHONE", "8848172665"))
        candidate_linkedin = st.text_input("LinkedIn Profile URL", value=os.getenv("CANDIDATE_LINKEDIN", "https://linkedin.com/in/steve-samuel"))
        candidate_portfolio = st.text_input("Portfolio / GitHub URL", value=os.getenv("CANDIDATE_PORTFOLIO", "https://stevesamuel.vercel.app/"))

        if st.session_state.resume_filename:
            st.info(f"Active Resume: `{st.session_state.resume_filename}`")

        uploaded_resume = st.file_uploader("Upload Resume (PDF or TXT)", type=["pdf", "txt"])
        if uploaded_resume is not None:
            st.session_state.resume_bytes = uploaded_resume.getvalue()
            st.session_state.resume_filename = uploaded_resume.name
            
            os.makedirs("resumes", exist_ok=True)
            with open(RESUME_PERSIST_PATH, "wb") as f:
                f.write(st.session_state.resume_bytes)

            if uploaded_resume.name.lower().endswith(".pdf"):
                st.session_state.resume_text = extract_text_from_pdf(uploaded_resume)
            else:
                st.session_state.resume_text = uploaded_resume.getvalue().decode("utf-8", errors="ignore")
            st.success(f"Loaded: {uploaded_resume.name}")

        if st.session_state.resume_text:
            with st.expander("Resume Text Preview"):
                st.text_area("Content", st.session_state.resume_text[:1000] + ("..." if len(st.session_state.resume_text) > 1000 else ""), height=140, disabled=True)

    candidate_info = {
        "name": candidate_name or "Applicant",
        "email": candidate_email,
        "phone": candidate_phone,
        "linkedin": candidate_linkedin,
        "portfolio": candidate_portfolio
    }

    # 2. AI Model Provider
    with st.expander("2. AI Model Configuration", expanded=True):
        provider = st.selectbox(
            "AI Provider",
            ["Local (Ollama)", "Google Gemini", "OpenAI"],
            index=0,
            help="Default is Local Ollama (private and free). Switch to cloud API if preferred."
        )

        ollama_base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
        selected_model = None
        api_key = None

        if provider == "Local (Ollama)":
            is_up, installed_models = check_ollama_status(ollama_base_url)
            if is_up and installed_models:
                st.caption(f"Connected to Ollama (`{ollama_base_url}`)")
                default_idx = 0
                for idx, m in enumerate(installed_models):
                    if "qwen2.5-coder:7b" in m:
                        default_idx = idx
                        break
                    elif "phi4" in m:
                        default_idx = idx

                selected_model = st.selectbox("Model", installed_models, index=default_idx)
            else:
                st.error("Ollama service not detected.")
                st.info("Start Ollama via terminal:\n`ollama run qwen2.5-coder:7b`")
        
        elif provider == "Google Gemini":
            api_key = st.text_input("Gemini API Key", value=os.getenv("GEMINI_API_KEY", ""), type="password")
            selected_model = st.selectbox("Model", ["gemini-3.5-flash-lite", "gemini-2.5-flash", "gemini-2.0-flash"])
        
        elif provider == "OpenAI":
            api_key = st.text_input("OpenAI API Key", value=os.getenv("OPENAI_API_KEY", ""), type="password")
            selected_model = st.selectbox("Model", ["gpt-4o-mini", "gpt-4o"])

    # 3. Gmail Dispatch Settings
    with st.expander("3. Gmail SMTP Dispatch", expanded=True):
        gmail_sender = st.text_input("Sender Gmail Address", value=os.getenv("GMAIL_SENDER_EMAIL", candidate_email))
        gmail_password = st.text_input(
            "App Password (16 characters)",
            value=os.getenv("GMAIL_APP_PASSWORD", ""),
            type="password",
            help="16-character App Password generated from Google Account > Security > App Passwords."
        )

        if not gmail_password.strip():
            st.caption("Enter App Password to enable direct email dispatch.")

        if st.button("Test SMTP Connection", use_container_width=True):
            if not gmail_sender or not gmail_password:
                st.warning("Please provide both Gmail address and App Password.")
            else:
                with st.spinner("Connecting to Gmail SMTP server..."):
                    success, msg = test_gmail_connection(gmail_sender, gmail_password)
                    if success:
                        st.success(msg)
                    else:
                        st.error(msg)

# ---------------------------------------------------------
# Main Page: Search & Filters
# ---------------------------------------------------------
st.markdown("### Automated Job Search & Application Assistant")
st.caption("Aggregate opportunities across regional IT hubs (Infopark, Technopark), enterprise career portals, and job boards.")

with st.container():
    col1, col2, col3 = st.columns([3, 2, 1.2])

    with col1:
        default_roles = os.getenv("DEFAULT_DESIGNATIONS", "AI developer, Data Scientist")
        search_role = st.text_input(
            "Job Designation(s) (Comma-separated)",
            value=default_roles,
            help="Enter one or more designations separated by commas to search in batch."
        )

    with col2:
        default_loc = os.getenv("DEFAULT_LOCATION", "India, Kochi, Kerala")
        search_location = st.text_input(
            "Location",
            value=default_loc,
            placeholder="e.g. India, Kochi, Kerala, Bangalore, Remote"
        )

    with col3:
        results_count = st.number_input("Max Results / Role", min_value=3, max_value=30, value=10, step=1)

    # Secondary Filter Row: Platforms & Experience Level
    fcol1, fcol2 = st.columns([3, 2])
    with fcol1:
        ALL_SITES = [
            "infopark", "technopark",
            "naukri", "indeed", "linkedin", "glassdoor", "google",
            "wellfound", "superset", "workday", "internshala",
            "tcs", "oracle", "infosys", "wipro",
            "remotive", "jobicy", "himalayas", "remoteok", "arbeitnow",
            "zip_recruiter", "bayt", "seek", "bdjobs"
        ]
        selected_sites = st.multiselect(
            "Platforms & Portals",
            ALL_SITES,
            default=["infopark", "technopark", "naukri", "indeed", "glassdoor", "wellfound"],
            help="Select platforms to query."
        )
    with fcol2:
        experience_filter = st.selectbox(
            "Seniority / Experience Tier",
            [
                "All Experience Levels",
                "Strict Freshers Only (0 yrs / Intern / Trainee / Graduate)",
                "Junior / Early Career (1-2 yrs exp)",
                "All Fresher & Junior (0-2 yrs)",
                "Mid-Level (2-5 yrs)",
                "Senior / Lead Only (5+ yrs)"
            ],
            index=0,
            help="Filters out positions requiring higher experience than desired."
        )

    # Salary Filter Row (LPA / Monthly / Annual)
    scol1, scol2, scol3 = st.columns([2, 2, 1])
    with scol1:
        salary_unit = st.selectbox(
            "Minimum Compensation Filter",
            ["No Minimum Filter", "LPA (Lakhs / Year)", "Monthly (₹ / month)", "Annual (₹ or $ / year)"],
            index=0
        )

    with scol2:
        annual_salary_cutoff = None
        if salary_unit == "LPA (Lakhs / Year)":
            lpa_val = st.number_input("Min LPA", min_value=0.0, max_value=80.0, value=3.0, step=0.5)
            if lpa_val > 0:
                annual_salary_cutoff = lpa_val * 100000
                st.caption(f"Minimum threshold: ₹{lpa_val:.1f} LPA")
        elif salary_unit == "Monthly (₹ / month)":
            mo_val = st.number_input("Min Monthly (₹)", min_value=0, max_value=1000000, value=25000, step=5000)
            if mo_val > 0:
                annual_salary_cutoff = mo_val * 12
                st.caption(f"Equivalent: ₹{annual_salary_cutoff / 100000:.1f} LPA")
        elif salary_unit == "Annual (₹ or $ / year)":
            yr_val = st.number_input("Min Annual", min_value=0, max_value=20000000, value=300000, step=50000)
            if yr_val > 0:
                annual_salary_cutoff = yr_val
        else:
            st.write("")
            st.caption("Undisclosed salaries will be retained.")

    with scol3:
        st.write("")
        st.write("")
        is_remote_filter = st.checkbox("Remote Only", value=False)

    # Advanced Relevance Options
    rcol1, rcol2 = st.columns([1.6, 2.4])
    with rcol1:
        strict_role_relevance = st.checkbox(
            "Strict role relevance filter (Exclude HR, Sales, Non-tech)",
            value=True,
            help="Filters out non-technical roles like HR, Logistics, and Sales."
        )
    with rcol2:
        allow_qa_roles = st.checkbox(
            "Include QA / Software Testing roles",
            value=False,
            help="Enable if you are also interested in QA and Testing positions."
        )

    search_btn = st.button("Search Jobs", type="primary", use_container_width=True)

# Execute Search
if search_btn:
    if not search_role.strip():
        st.error("Please specify at least one Job Designation.")
    elif not selected_sites:
        st.error("Please select at least one platform.")
    else:
        with st.spinner(f"Querying listings for '{search_role}'..."):
            df = search_jobs(
                search_term=search_role,
                location=search_location,
                sites=selected_sites,
                results_wanted=int(results_count),
                is_remote=is_remote_filter,
                min_salary=annual_salary_cutoff,
                experience_level=experience_filter,
                strict_relevance=strict_role_relevance,
                allow_qa=allow_qa_roles
            )
            st.session_state.jobs_df = df
            st.session_state.selected_job_idx = None

            if df.empty:
                st.warning("No listings matched your criteria. Consider broadening location or filters.")
            else:
                st.success(f"Found {len(df)} jobs matching your criteria.")

# ---------------------------------------------------------
# Display Discovered Jobs & Action Panel
# ---------------------------------------------------------
df = st.session_state.jobs_df

if not df.empty:
    st.divider()

    # Summary Metrics
    m1, m2, m3, m4 = st.columns(4)
    with m1:
        st.metric("Total Jobs Found", len(df))
    with m2:
        remote_count = int(df['is_remote'].fillna(False).sum()) if 'is_remote' in df.columns else 0
        st.metric("Remote Roles", remote_count)
    with m3:
        email_count = int(df['contact_email'].apply(lambda x: 1 if isinstance(x, str) and len(x) > 3 else 0).sum())
        st.metric("Direct Emails Detected", email_count)
    with m4:
        st.metric("Applications Sent", len(st.session_state.applied_jobs))

    st.write("")

    # =========================================================================
    # VIEW 1: A specific job IS selected -> Show Focused Review & Approval Center
    # =========================================================================
    if st.session_state.selected_job_idx is not None and st.session_state.selected_job_idx < len(df):
        curr_idx = st.session_state.selected_job_idx
        curr_job = df.iloc[curr_idx]
        curr_job_id = f"job_{curr_idx}"
        cover_letter_key = f"cl_{curr_job_id}"

        # Top Bar with Back Button
        top_c1, top_c2 = st.columns([1, 4])
        with top_c1:
            if st.button("Back to All Jobs", use_container_width=True):
                st.session_state.selected_job_idx = None
                st.rerun()
        with top_c2:
            st.markdown(f"#### Review Application: **{curr_job.get('title')}** at *{curr_job.get('company')}*")

        st.write("")

        col_details, col_action = st.columns([1.1, 1.4], gap="large")

        # --- LEFT: Job Details & Description ---
        with col_details:
            st.markdown("##### Job Details")

            site_name = str(curr_job.get('site', 'web')).upper()
            contact_email = curr_job.get('contact_email') or "Not publicly disclosed"
            salary_display = format_salary_display(curr_job)
            rel_date_badge = get_date_badge_html(curr_job.get('date_posted'))
            rating_badge = get_rating_badge_html(curr_job.get('company_rating'), curr_job.get('company_reviews_count'))
            comp_name = str(curr_job.get("company", "Company"))

            detail_box_html = (
                f'<div style="background-color: rgba(128,128,128,0.05); border-radius: 8px; padding: 14px; border: 1px solid rgba(128,128,128,0.18);">'
                f'<div style="font-size: 1.15rem; font-weight: 600; margin-bottom: 4px;">{curr_job.get("title")}</div>'
                f'<div style="font-size: 0.95rem; opacity: 0.9; margin-bottom: 6px;">{comp_name} &nbsp; {rating_badge}</div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Location: {curr_job.get("location")}</div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Experience Tier: {get_level_badge_html(curr_job.get("detected_level", "Mid-Level"), curr_job.get("experience_tier", "mid"))}</div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Posted: {rel_date_badge} ({str(curr_job.get("date_posted") or "Active")})</div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Contact Email: {contact_email}</div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Salary: <span class="salary-tag">{salary_display}</span></div>'
                f'<div style="font-size: 0.88rem; opacity: 0.85; margin-bottom: 4px;">Source: {get_site_badge_html(site_name)}</div>'
                f'</div>'
            )
            st.markdown(detail_box_html, unsafe_allow_html=True)

            # Company Review Links
            st.write("")
            st.caption("Check Employee Reviews & Ratings:")
            rev_col1, rev_col2 = st.columns(2)
            with rev_col1:
                st.link_button("AmbitionBox Reviews", url=get_ambitionbox_url(comp_name), use_container_width=True)
            with rev_col2:
                st.link_button("Glassdoor Reviews", url=get_glassdoor_url(comp_name), use_container_width=True)

            st.write("")
            st.markdown("##### Job Description")
            raw_desc = curr_job.get('description')
            desc_text = str(raw_desc) if pd.notna(raw_desc) and str(raw_desc).lower() != "nan" else "No description provided by the job board."
            st.text_area("Description Text", value=desc_text, height=300, disabled=True)

            curr_url = curr_job.get('job_url') or curr_job.get('job_url_direct')
            if curr_url:
                st.link_button("Open Job Posting", url=curr_url, use_container_width=True)

        # --- RIGHT: Review & Approval Center ---
        with col_action:
            st.markdown("##### Application & Dispatch")

            # Step 1: Cover Letter
            st.markdown("""
            <div class="step-box">
                <strong>Step 1:</strong> Draft and customize cover letter.
            </div>
            """, unsafe_allow_html=True)

            if cover_letter_key not in st.session_state:
                st.session_state[cover_letter_key] = st.session_state.cover_letters.get(curr_job_id, "")

            c_btn1, c_btn2 = st.columns([1.5, 1])
            with c_btn1:
                has_content = bool(st.session_state.get(cover_letter_key, "").strip())
                gen_label = "Regenerate Cover Letter" if has_content else "Generate Cover Letter"
                if st.button(gen_label, key=f"btn_gen_{curr_idx}", type="primary", use_container_width=True):
                    if provider == "Local (Ollama)" and not selected_model:
                        st.error("Please connect Ollama or select a local model in the sidebar.")
                    elif provider in ["Google Gemini", "OpenAI"] and not api_key:
                        st.error(f"Please provide your {provider} API key in the sidebar.")
                    else:
                        with st.spinner(f"Generating cover letter with {selected_model}..."):
                            try:
                                generated_text = generate_cover_letter(
                                    job_title=str(curr_job.get('title')),
                                    company=str(curr_job.get('company')),
                                    job_description=desc_text,
                                    resume_text=st.session_state.resume_text,
                                    candidate_info=candidate_info,
                                    location=str(curr_job.get('location') or ''),
                                    provider=provider,
                                    model_name=selected_model,
                                    api_key=api_key,
                                    ollama_base_url=ollama_base_url
                                )
                                st.session_state[cover_letter_key] = generated_text
                                st.session_state.cover_letters[curr_job_id] = generated_text
                                st.rerun()
                            except Exception as e:
                                st.error(f"Generation failed: {str(e)}")

            with c_btn2:
                if st.session_state.resume_filename:
                    st.caption(f"Attached: `{st.session_state.resume_filename}`")
                else:
                    st.caption("No resume attached. Upload in sidebar.")

            edited_cover_letter = st.text_area(
                "Cover Letter",
                height=250,
                placeholder="Click 'Generate Cover Letter' above to create draft...",
                key=cover_letter_key
            )
            st.session_state.cover_letters[curr_job_id] = edited_cover_letter

            # Step 2: Recipient Email
            st.markdown("""
            <div class="step-box">
                <strong>Step 2:</strong> Verify recipient email and dispatch.
            </div>
            """, unsafe_allow_html=True)

            detected_email = curr_job.get('contact_email') or ""
            target_input_key = f"target_email_{curr_idx}"
            if target_input_key not in st.session_state:
                st.session_state[target_input_key] = detected_email

            target_url_to_scan = curr_job.get('job_url_direct') or curr_job.get('job_url')
            if target_url_to_scan and st.button("Scan Career Site for HR Email", key=f"deep_scan_{curr_idx}", use_container_width=True):
                with st.spinner("Inspecting employer career page for recruiter contacts..."):
                    found_email = deep_scan_job_url_for_email(target_url_to_scan, timeout=6)
                    if found_email:
                        st.session_state[target_input_key] = found_email
                        st.session_state.jobs_df.at[curr_idx, 'contact_email'] = found_email
                        st.success(f"Discovered email: {found_email}")
                        st.rerun()
                    else:
                        st.info("No recruiter email found in page HTML. Enter email manually below.")

            target_email = st.text_input(
                "Recipient HR Email",
                value=st.session_state[target_input_key],
                placeholder="e.g. career@company.com or hr@company.com",
                key=f"text_target_email_{curr_idx}"
            )
            st.session_state[target_input_key] = target_email

            subject_default = f"Application for {curr_job.get('title')} - {candidate_info.get('name')}"
            email_subject = st.text_input("Subject Line", value=subject_default)

            # Verification Checklist
            has_email = bool(target_email.strip())
            has_letter = bool(edited_cover_letter.strip())
            has_pw = bool(gmail_password.strip())

            status_checks = []
            status_checks.append(f"Recipient: `{target_email.strip()}`" if has_email else "Recipient: Not specified")
            status_checks.append("Cover Letter: Ready" if has_letter else "Cover Letter: Empty")
            status_checks.append("SMTP: Configured" if has_pw else "SMTP: Password missing")

            st.caption(" • ".join(status_checks))

            st.write("")
            col_send, col_ext = st.columns([1.3, 1])

            with col_send:
                if st.button("Approve & Send Application", type="primary", use_container_width=True):
                    if not has_email:
                        st.error("Please enter a recipient HR email.")
                    elif not has_letter:
                        st.error("Please generate or enter a cover letter first.")
                    elif not has_pw:
                        st.error("Please enter your Gmail App Password in the sidebar.")
                    else:
                        with st.spinner(f"Dispatching application to {target_email}..."):
                            success, result_msg = send_job_application(
                                sender_email=gmail_sender,
                                app_password=gmail_password,
                                recipient_email=target_email.strip(),
                                subject=email_subject,
                                body_text=edited_cover_letter,
                                resume_bytes=st.session_state.resume_bytes,
                                resume_filename=st.session_state.resume_filename
                            )
                            if success:
                                st.success(result_msg)
                                st.session_state.applied_jobs.add(curr_job_id)
                                st.rerun()
                            else:
                                st.error(result_msg)

            with col_ext:
                if curr_url:
                    st.link_button("Apply on Portal", url=curr_url, use_container_width=True)

    # =========================================================================
    # VIEW 2: No job selected yet -> Show All Discovered Jobs in Clean Grid
    # =========================================================================
    else:
        st.markdown("#### Discovered Job Listings")

        # Sorting Controls
        sort_col1, sort_col2 = st.columns([1.5, 3])
        with sort_col1:
            sort_choice = st.selectbox(
                "Sort Listings",
                ["Most Recent First", "Highest Company Rating", "Highest Salary"],
                index=0
            )

        # Apply Instant Sorting
        display_df = df.copy()
        if sort_choice == "Most Recent First":
            try:
                display_df['_dt'] = pd.to_datetime(display_df['date_posted'], errors='coerce', dayfirst=True)
                display_df = display_df.sort_values(by='_dt', ascending=False, na_position='last').drop(columns=['_dt'])
            except Exception:
                pass
        elif sort_choice == "Highest Company Rating":
            display_df = display_df.sort_values(by='company_rating', ascending=False, na_position='last')
        elif sort_choice == "Highest Salary":
            display_df = display_df.sort_values(by='max_amount', ascending=False, na_position='last')

        cols = st.columns(2, gap="medium")

        for idx, row in display_df.iterrows():
            col_target = cols[idx % 2]
            job_id = f"job_{idx}"
            is_applied = job_id in st.session_state.applied_jobs

            with col_target:
                site_name = str(row.get('site', 'web')).upper()
                email = row.get('contact_email') or ""
                salary_display = format_salary_display(row)
                comp_name = str(row.get("company", "Company"))
                rel_date_html = get_date_badge_html(row.get('date_posted'))
                rating_badge_html = get_rating_badge_html(row.get('company_rating'), row.get('company_reviews_count'))

                email_badge = f'<span class="badge-email-found">{email.split(",")[0]}</span>' if email else '<span class="badge-email-missing">Email not listed</span>'
                remote_badge = '<span class="badge-remote">Remote</span>' if row.get('is_remote') else ""
                applied_badge = '<span style="background-color:rgba(16, 185, 129, 0.15);color:#10b981;border:1px solid rgba(16, 185, 129, 0.3);padding:2px 7px;border-radius:4px;font-size:0.72rem;font-weight:600;">Applied</span>' if is_applied else ""

                card_html = (
                    f'<div class="job-card">'
                    f'<div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:6px;">'
                    f'<div style="font-size:1.02rem; font-weight:600; line-height:1.35;">{row.get("title")}</div>'
                    f'{applied_badge}'
                    f'</div>'
                    f'<div style="font-size:0.9rem; opacity:0.85; margin-bottom:4px;">'
                    f'<strong>{comp_name}</strong> &nbsp;{rating_badge_html}'
                    f'</div>'
                    f'<div style="font-size:0.84rem; opacity:0.75; margin-bottom:8px;">'
                    f'{row.get("location")}'
                    f'</div>'
                    f'<div style="display:flex; gap:6px; flex-wrap:wrap; align-items:center; margin-bottom:12px;">'
                    f'{get_level_badge_html(row.get("detected_level", "Mid-Level"), row.get("experience_tier", "mid"))}'
                    f'{rel_date_html}'
                    f'{get_site_badge_html(site_name)}'
                    f'{remote_badge}'
                    f'{email_badge}'
                    f'<span class="salary-tag">{salary_display}</span>'
                    f'</div>'
                    f'</div>'
                )
                st.markdown(card_html, unsafe_allow_html=True)

                btn_c1, btn_c2, btn_c3 = st.columns([1.2, 1, 1])
                with btn_c1:
                    if st.button("Review & Apply", key=f"select_grid_{idx}", type="primary", use_container_width=True):
                        st.session_state.selected_job_idx = idx
                        st.rerun()
                with btn_c2:
                    job_url = row.get('job_url') or row.get('job_url_direct')
                    if job_url:
                        st.link_button("View Posting", url=job_url, use_container_width=True)
                with btn_c3:
                    st.link_button("AmbitionBox", url=get_ambitionbox_url(comp_name), use_container_width=True)
                
                st.write("")

        # Bottom Back to Top Link
        st.write("")
        st.markdown("""
        <div style="text-align: center; margin: 25px 0 15px 0;">
            <a href="#top-anchor" style="
                display: inline-block;
                background-color: rgba(128,128,128,0.08);
                border: 1px solid rgba(128,128,128,0.2);
                color: inherit;
                padding: 8px 22px;
                border-radius: 20px;
                text-decoration: none;
                font-weight: 500;
                font-size: 0.85rem;
            ">Back to top</a>
        </div>
        """, unsafe_allow_html=True)
