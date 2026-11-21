# AutoJob Finder & Applicator

An intelligent, full-stack automated job discovery, filtering, and application platform built with **Streamlit**, **JobSpy**, **BeautifulSoup4**, **Ollama** (Local AI), and **Gmail SMTP**.

Search across **Infopark, Technopark, Naukri, LinkedIn, Indeed, Glassdoor, Wellfound, Google Jobs, Internshala, RemoteOK, and Arbeitnow**, filter by precise seniority tiers (including Strict Freshers / New Grads), inspect company ratings from AmbitionBox & Glassdoor, generate tailored cover letters using **local AI** (`qwen2.5-coder:7b`, `phi4-mini`) or Cloud APIs (Gemini, OpenAI), and dispatch job applications directly to verified recruiter emails with human-in-the-loop approval.

---

## Key Features

1. **Multi-Role & Multi-Platform Aggregation:**
   - Search multiple roles simultaneously by separating designations with commas (e.g. `AI Developer, Data Scientist, Python Developer`).
   - Query 15+ job sources and regional IT tech parks:
     - **Kerala Tech Parks:** Infopark (Kochi), Technopark (Trivandrum)
     - **Indian & Global Portals:** Naukri, LinkedIn, Indeed, Glassdoor, Google Jobs, Wellfound, Internshala
     - **Remote & Global Boards:** RemoteOK, Arbeitnow, Remotive, Jobicy, Himalayas, ZipRecruiter, Bayt, Seek, BDJobs
     - **Enterprise Career Portals:** Target listings from Workday, Superset, Oracle, TCS, Infosys, Wipro

2. **Precise Seniority & Experience Classification:**
   - **Strict Freshers (0 exp / Intern / Trainee / New Grad)**: Strict filtering ensuring listings requiring 2+ years of experience are completely excluded.
   - **Junior (1-2 yrs exp)**
   - **Mid-Level (2-5 yrs exp)**
   - **Senior / Lead (5+ yrs exp)**

3. **Strict Role Relevance & Geolocation Safeguards:**
   - Automated exclusion of misclassified non-tech roles (HR, BPO, Sales, Telecaller, Finance) from tech and AI results.
   - Location compatibility checks prevent irrelevant overseas listings from leaking into regional Indian searches.

4. **Deep Recruiter Email Extraction:**
   - Detects emails inside job descriptions.
   - Automatically crawls company career and contact pages if the job board does not list an email directly.

5. **Company Reputation & Ratings Integration:**
   - Instant AmbitionBox and Glassdoor rating indicators (highlighting low-rated or well-regarded companies) with one-click links to reviews.

6. **Indian Salary Formatting:**
   - Full support for LPA (e.g., `3.6 LPA - 6 LPA`), per-month figures, and INR currency normalization.

7. **Local AI Cover Letter Generation (100% Free & Private):**
   - Pairs the exact job requirements with your uploaded PDF resume to draft professional, role-specific cover letters using **Ollama** (`qwen2.5-coder:7b`, `phi4-mini`, etc.) or cloud providers (Google Gemini / OpenAI).

8. **Human-in-the-Loop Email Dispatch:**
   - Review, edit, and approve every application and cover letter before dispatching via secure Gmail App Passwords.

---

## Quickstart & Installation

Follow these instructions to set up and run the application on your local machine:

### 1. Clone the Repository

```bash
git clone https://github.com/<your-username>/<repo-name>.git
cd <repo-name>
```

### 2. Create and Activate a Virtual Environment

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```
*(If PowerShell restricts script execution, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` first)*

**macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment Variables (`.env`)

Create your `.env` file from the provided example template:

**Windows (PowerShell / CMD):**
```powershell
copy .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Open `.env` in your text editor and fill in your details:
```env
CANDIDATE_NAME="Your Full Name"
CANDIDATE_EMAIL="your.email@gmail.com"
CANDIDATE_PHONE="+91 9876543210"
CANDIDATE_LINKEDIN="https://www.linkedin.com/in/yourprofile"
CANDIDATE_PORTFOLIO="https://yourportfolio.dev"

# Gmail Credentials (Use a 16-character App Password, NOT your regular password)
# Generate one at: Google Account -> Security -> 2-Step Verification -> App Passwords
GMAIL_SENDER_EMAIL=your.email@gmail.com
GMAIL_APP_PASSWORD="abcd efgh ijkl mnop"

# Local Ollama Settings (Optional, defaults to http://localhost:11434)
OLLAMA_BASE_URL=http://localhost:11434

# Cloud AI (Optional: only needed if not using local Ollama)
GEMINI_API_KEY=""
OPENAI_API_KEY=""
```

### 5. Add Your Resume

Place your resume (`resume.pdf`) inside the `resumes/` folder, or upload it directly through the application sidebar once launched.

### 6. (Optional) Start Local Ollama AI

If you want to use local AI for cover letter generation:
```bash
ollama run qwen2.5-coder:7b
```

### 7. Run the Application

```bash
streamlit run app.py
```

The application will open automatically in your browser at `http://localhost:8501`.

---

## Repository Structure

```
.
├── app.py                     # Streamlit frontend & interactive workflow
├── modules/
│   ├── ai_generator.py        # Cover letter generation via Ollama / Gemini / OpenAI
│   ├── email_sender.py        # Secure Gmail SMTP sender with resume attachments
│   ├── job_searcher.py        # Multi-platform scraper, relevance filter, deep email finder
│   └── resume_parser.py       # PDF resume text extraction
├── resumes/
│   └── .gitkeep               # Git placeholder (candidate PDFs are ignored)
├── .env.example               # Sanitized template for environment variables
├── .gitignore                 # Excludes secrets, venvs, and personal documents
├── requirements.txt           # Python package dependencies
└── README.md                  # Setup & usage documentation
```

---

## Security & Privacy Notice

- **Never commit your `.env` file or personal resumes.** The included `.gitignore` is pre-configured to strictly ignore `.env`, `.env.*`, and all `*.pdf`/`*.docx` files in `resumes/`.
- **Google App Password:** Always use a designated 16-character Google App Password with 2-Step Verification enabled. Never provide your master Google account password.
- **Local AI:** Running Ollama models (`qwen2.5-coder`, `phi4-mini`) ensures your resume details and job queries remain 100% private on your local machine.

---

## License

This project is open-source and available under the [MIT License](LICENSE).
