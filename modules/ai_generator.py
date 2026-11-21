import re
import requests
from typing import Dict, List, Optional, Tuple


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


def build_cover_letter_prompt(
    job_title: str,
    company: str,
    job_description: str,
    resume_text: str,
    candidate_info: Dict[str, str],
    location: str = ""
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
    location: str = ""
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
        # Check if the text before 'Dear' looks like an address/date block
        if any(marker in header_part.lower() for marker in [
            "address", "zip code", "[date", "[your", "[company", "hiring team", "phone", "email"
        ]):
            text = text[dear_match.start():]

    # Replace any leftover bracketed placeholders with real info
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
        if repl:
            text = re.sub(pattern, repl, text, flags=re.IGNORECASE)
        else:
            text = re.sub(pattern, "", text, flags=re.IGNORECASE)

    # Clean up any leftover empty brackets like [Address], [ZIP Code], [City]
    text = re.sub(r"\[(?:Your |Company |City|State|Zip|Postal|Date|Street)[^\]]*\]", "", text, flags=re.IGNORECASE)

    # Clean up consecutive blank lines
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    return text


def generate_with_ollama(
    prompt: str,
    model_name: str = "qwen2.5-coder:7b",
    base_url: str = "http://localhost:11434"
) -> str:
    """Calls local Ollama API to generate text."""
    url = f"{base_url.rstrip('/')}/api/generate"
    payload = {
        "model": model_name,
        "prompt": prompt,
        "stream": False,
        "options": {
            "temperature": 0.5,
            "top_p": 0.9,
        }
    }
    response = requests.post(url, json=payload, timeout=90)
    if response.status_code == 200:
        return response.json().get("response", "").strip()
    else:
        raise RuntimeError(f"Ollama error {response.status_code}: {response.text}")


def generate_with_gemini(
    prompt: str,
    api_key: str,
    model_name: str = "gemini-1.5-flash"
) -> str:
    """Calls Google Gemini API to generate text."""
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_name)
    response = model.generate_content(prompt)
    if response and response.text:
        return response.text.strip()
    raise RuntimeError("Empty response from Gemini API.")


def generate_with_openai(
    prompt: str,
    api_key: str,
    model_name: str = "gpt-4o-mini"
) -> str:
    """Calls OpenAI API to generate text."""
    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model_name,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
    )
    return response.choices[0].message.content.strip()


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
    ollama_base_url: str = "http://localhost:11434"
) -> str:
    """
    Unified entry point for cover letter generation across Ollama, Gemini, and OpenAI.
    """
    prompt = build_cover_letter_prompt(
        job_title=job_title,
        company=company,
        job_description=job_description,
        resume_text=resume_text,
        candidate_info=candidate_info,
        location=location
    )

    if provider == "Local (Ollama)":
        raw = generate_with_ollama(prompt, model_name=model_name, base_url=ollama_base_url)
    elif provider == "Google Gemini":
        if not api_key:
            raise ValueError("Gemini API key is required.")
        raw = generate_with_gemini(prompt, api_key=api_key, model_name=model_name)
    elif provider == "OpenAI":
        if not api_key:
            raise ValueError("OpenAI API key is required.")
        raw = generate_with_openai(prompt, api_key=api_key, model_name=model_name)
    else:
        raise ValueError(f"Unknown AI provider: {provider}")

    return clean_cover_letter(raw, candidate_info, company=company, location=location)
