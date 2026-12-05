import json
import re
import requests
from typing import Any, Dict, List, Optional, Tuple

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate


def check_ollama_status(base_url: str = "http://localhost:11434") -> Tuple[bool, List[str]]:
    """
    Checks if Ollama service is reachable and returns the list of installed model names.
    """
    try:
        response = requests.get(f"{base_url.rstrip('/')}/api/tags", timeout=3)
        if response.status_code == 200:
            data = response.json()
            models = [m["name"] for m in data.get("models", [])]
            return True, models
        return False, []
    except Exception:
        return False, []


def _get_langchain_llm(
    provider: str = "Local (Ollama)",
    model_name: str = "qwen2.5-coder:7b",
    api_key: Optional[str] = None,
    ollama_base_url: str = "http://localhost:11434",
    temperature: float = 0.4,
):
    """Instantiates the requested LangChain chat model."""
    p = (provider or "Local (Ollama)").strip()
    if p in ("Local (Ollama)", "ollama"):
        from langchain_ollama import ChatOllama

        return ChatOllama(
            model=model_name,
            base_url=ollama_base_url.rstrip("/"),
            temperature=temperature,
        )
    elif p in ("Google Gemini", "gemini"):
        if not api_key:
            raise ValueError("Gemini API key is required.")
        from langchain_google_genai import ChatGoogleGenerativeAI

        return ChatGoogleGenerativeAI(
            model=model_name,
            google_api_key=api_key,
            temperature=temperature,
        )
    elif p in ("OpenAI", "openai"):
        if not api_key:
            raise ValueError("OpenAI API key is required.")
        from langchain_openai import ChatOpenAI

        return ChatOpenAI(
            model=model_name,
            api_key=api_key,
            temperature=temperature,
        )
    else:
        raise ValueError(f"Unknown AI provider: {provider}")


def build_cover_letter_prompt(
    job_title: str,
    company: str,
    job_description: str,
    resume_text: str,
    candidate_info: Dict[str, str],
    location: str = "",
) -> str:
    """Builds an optimized prompt for tailoring a clean, modern digital cover letter."""
    name = candidate_info.get("name", "Applicant").strip() or "Applicant"
    email = candidate_info.get("email", "").strip()
    phone = candidate_info.get("phone", "").strip()
    linkedin = candidate_info.get("linkedin", "").strip()
    portfolio = candidate_info.get("portfolio", "").strip()
    loc_str = location.strip() if location else ""

    clean_desc = (job_description or "")[:3500].strip()
    clean_resume = (resume_text or "")[:4000].strip()

    prompt = f"""You are an elite career coach and executive resume writer.
Write a targeted, high-impact digital application cover letter for {name} applying for the {job_title} position at {company}{f' in {loc_str}' if loc_str else ''}.

CANDIDATE DETAILS (Use these exact details; NEVER invent placeholders):
- Candidate Name: {name}
- Candidate Email: {email}
- Candidate Phone: {phone}
- LinkedIn: {linkedin}
- Portfolio/GitHub: {portfolio}

TARGET COMPANY DETAILS:
- Company Name: {company}
{f'- Location: {loc_str}' if loc_str else ''}

CANDIDATE RESUME / EXPERIENCE:
\"\"\"
{clean_resume if clean_resume else "Experienced software and AI professional."}
\"\"\"

JOB DESCRIPTION & REQUIREMENTS:
\"\"\"
{clean_desc if clean_desc else f"Responsibilities and requirements for {job_title} at {company}."}
\"\"\"

CRITICAL FORMATTING & CONTENT RULES:
1. START DIRECTLY with the greeting: "Dear Hiring Team at {company}," or "Dear {company} Team,".
2. DO NOT include ANY postal/snail-mail header block at the top. Absolutely NO street addresses, NO zip codes, NO postal codes, NO dates, and NO sender/recipient address blocks. This is an email application, not a postal letter.
3. ABSOLUTELY ZERO BRACKETED PLACEHOLDERS. NEVER output "[Your Name]", "[Your Address]", "[Company Address]", "[City, State, ZIP Code]", "[Date]", "[Recipient Name]", or any other text inside square brackets "[...]". All details you need are provided above.
4. CONTENT:
   - Paragraph 1: Enthusiastic opening stating excitement for the {job_title} role at {company} and a 1-sentence high-level summary of qualifications.
   - Paragraphs 2-3: Directly connect the candidate's actual projects, technical skills, and achievements from their resume to the requirements of the job.
   - Paragraph 4: Enthusiastic closing welcoming the opportunity for an interview.
5. SIGN-OFF: End with a professional sign-off using the candidate's actual details:
   Sincerely,
   {name}
   {email}{f' | {phone}' if phone else ''}
   {f'LinkedIn: {linkedin}' if linkedin else ''}
   {f'Portfolio: {portfolio}' if portfolio else ''}

Return ONLY the complete, ready-to-send cover letter text. Do NOT include markdown code fences (no ```), meta-commentary, or preamble.
"""
    return prompt


def clean_cover_letter(
    text: str,
    candidate_info: Dict[str, str],
    company: str = "",
    location: str = "",
) -> str:
    """
    Sanitizes generated cover letters to remove any hallucinated snail-mail headers,
    dates, or placeholder brackets.
    """
    if not text:
        return ""

    # Strip markdown code fences if wrapped in ```markdown or ```
    text = re.sub(r"^```(?:markdown)?\s*", "", text.strip(), flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text.strip())

    # If the text generated a snail-mail header before "Dear ...", strip everything before "Dear"
    dear_match = re.search(r"(Dear\s+[^,\n]+,)", text, flags=re.IGNORECASE)
    if dear_match:
        header_part = text[:dear_match.start()]
        if any(marker in header_part.lower() for marker in [
            "address", "zip code", "[date", "[your", "[company", "hiring team", "phone", "email"
        ]):
            text = text[dear_match.start():]

    name = candidate_info.get("name", "").strip()
    email = candidate_info.get("email", "").strip()
    phone = candidate_info.get("phone", "").strip()
    linkedin = candidate_info.get("linkedin", "").strip()
    portfolio = candidate_info.get("portfolio", "").strip()

    replacements = [
        (r"\[Your Name\]", name),
        (r"\[Candidate Name\]", name),
        (r"\[Your Email(?: Address)?\]", email),
        (r"\[Your Phone(?: Number)?\]", phone),
        (r"\[LinkedIn Profile(?: URL)?\]", linkedin),
        (r"\[Portfolio(?:/GitHub)?(?: URL)?\]", portfolio),
        (r"\[Company Name\]", company),
        (r"\[Company Address\]", location or company),
        (r"\[City, State, ZIP Code\]", location or ""),
        (r"\[Your Address\]", ""),
        (r"\[Date\]", ""),
        (r"\[Today's Date\]", ""),
        (r"\*\*\[Your Name\]\*\*", name),
    ]

    for pattern, repl in replacements:
        text = re.sub(pattern, repl or "", text, flags=re.IGNORECASE)

    text = re.sub(r"\[(?:Your |Company |City|State|Zip|Postal|Date|Street)[^\]]*\]", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    return text


def generate_cover_letter(
    job_title: str,
    company: str,
    job_description: str,
    resume_text: str,
    candidate_info: Dict[str, str],
    location: str = "",
    provider: str = "Local (Ollama)",
    model_name: str = "qwen2.5-coder:7b",
    api_key: Optional[str] = None,
    ollama_base_url: str = "http://localhost:11434",
) -> str:
    """
    LangChain-powered entry point for cover letter generation across Ollama, Gemini, and OpenAI.
    """
    prompt_text = build_cover_letter_prompt(
        job_title=job_title,
        company=company,
        job_description=job_description,
        resume_text=resume_text,
        candidate_info=candidate_info,
        location=location,
    )

    llm = _get_langchain_llm(
        provider=provider,
        model_name=model_name,
        api_key=api_key,
        ollama_base_url=ollama_base_url,
        temperature=0.5,
    )

    prompt = ChatPromptTemplate.from_messages([
        ("human", "{user_prompt}")
    ])
    chain = prompt | llm | StrOutputParser()
    raw = chain.invoke({"user_prompt": prompt_text})

    return clean_cover_letter(raw, candidate_info, company=company, location=location)


_TECH_SKILL_KEYWORDS = [
    "python", "sql", "machine learning", "deep learning", "nlp", "llm", "rag",
    "langchain", "pytorch", "tensorflow", "scikit-learn", "pandas", "numpy",
    "fastapi", "flask", "django", "react", "typescript", "javascript", "docker",
    "kubernetes", "aws", "gcp", "azure", "git", "postgresql", "mysql", "mongodb",
    "sqlite", "data analysis", "data science", "computer vision", "transformers",
    "hugging face", "streamlit", "rest api", "java", "c++", "spark", "airflow",
]


def _keyword_fallback_match(job_title: str, job_description: str, resume_text: str) -> Dict[str, Any]:
    """Deterministic fallback CV-to-JD matching if LLM is unavailable or fails to return JSON."""
    jd_lower = f"{job_title} {job_description}".lower()
    cv_lower = (resume_text or "").lower()

    if not cv_lower.strip():
        return {
            "match_score": 0,
            "match_summary": "Upload or paste your resume to compute CV-to-job skill matching.",
            "matching_skills": [],
            "missing_skills": [],
        }

    jd_skills = [s for s in _TECH_SKILL_KEYWORDS if re.search(rf"\b{re.escape(s)}\b", jd_lower)]
    cv_skills = [s for s in _TECH_SKILL_KEYWORDS if re.search(rf"\b{re.escape(s)}\b", cv_lower)]

    if not jd_skills:
        overlap = cv_skills[:5]
        return {
            "match_score": 65 if overlap else 40,
            "match_summary": "Job description had limited explicit tech keywords; scored using general resume skill alignment.",
            "matching_skills": overlap,
            "missing_skills": [],
        }

    matching = [s for s in jd_skills if s in cv_skills]
    missing = [s for s in jd_skills if s not in cv_skills]
    score = int(round((len(matching) / len(jd_skills)) * 100))
    return {
        "match_score": max(10, min(100, score)),
        "match_summary": f"Matched {len(matching)} of {len(jd_skills)} key technical skills found in the job listing.",
        "matching_skills": matching[:10],
        "missing_skills": missing[:10],
    }


def match_cv_to_job(
    job_title: str,
    company: str,
    job_description: str,
    resume_text: str,
    provider: str = "Local (Ollama)",
    model_name: str = "qwen2.5-coder:7b",
    api_key: Optional[str] = None,
    ollama_base_url: str = "http://localhost:11434",
) -> Dict[str, Any]:
    """
    Uses LangChain LLM to analyse the candidate's CV against a job description
    and return a structured match score, summary, matching_skills, and missing_skills.
    Falls back cleanly to deterministic skill matching if LLM is unreachable.
    """
    if not (resume_text or "").strip():
        return _keyword_fallback_match(job_title, job_description, resume_text)

    try:
        llm = _get_langchain_llm(
            provider=provider,
            model_name=model_name,
            api_key=api_key,
            ollama_base_url=ollama_base_url,
            temperature=0.1,
        )
        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a technical recruiter AI. Output ONLY valid JSON with no markdown or extra text."),
            ("human", (
                "Compare the candidate CV with the job posting and return JSON with exact keys:\n"
                "{{\"match_score\": <int 0-100>, \"match_summary\": \"<1-2 sentence assessment>\", "
                "\"matching_skills\": [\"skill1\", ...], \"missing_skills\": [\"skill1\", ...]}}\n\n"
                "Job Title: {job_title}\nCompany: {company}\n"
                "Job Description:\n{job_description}\n\n"
                "Candidate CV:\n{resume_text}"
            ))
        ])
        chain = prompt | llm | StrOutputParser()
        raw = chain.invoke({
            "job_title": job_title,
            "company": company,
            "job_description": (job_description or f"{job_title} at {company}")[:3000],
            "resume_text": resume_text[:3500],
        })

        # Extract JSON block even if model wraps it in markdown fences
        json_match = re.search(r"\{[\s\S]*\}", raw)
        if json_match:
            parsed = json.loads(json_match.group(0))
            score = int(max(0, min(100, int(parsed.get("match_score", 50)))))
            return {
                "match_score": score,
                "match_summary": str(parsed.get("match_summary", "")).strip() or "CV analysed against job requirements.",
                "matching_skills": [str(s) for s in (parsed.get("matching_skills") or [])][:10],
                "missing_skills": [str(s) for s in (parsed.get("missing_skills") or [])][:10],
            }
    except Exception:
        pass

    return _keyword_fallback_match(job_title, job_description, resume_text)
