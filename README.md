# JobPilot AI — Automated Job Finder & Application System

An intelligent, full-stack AI-powered job discovery, CV matching, and automated application platform built with **React**, **FastAPI (REST API)**, **LangChain**, **SQLite**, **Gmail SMTP**, and **Docker** (plus an optional **Streamlit** UI).

---

## Architecture & Tech Stack

- **Frontend:** React + Vite (`frontend/`) in a dark mode + light lemon-green SaaS theme, with an optional Streamlit UI (`app.py`)
- **Backend / REST API:** FastAPI (`backend/main.py`)
- **AI Framework & LLMs:** LangChain (`langchain-core`, `langchain-ollama`, `langchain-google-genai`, `langchain-openai`) supporting Ollama (local open-source models), Google Gemini, and OpenAI
- **Database:** SQLite (`modules/database.py` -> `data/jobpilot.db`) persisting candidate profile, discovered jobs, CV match scores, and application history (`draft`, `approved`, `rejected`, `sent`, `failed`)
- **Job Search Integrations:** `python-jobspy`, `requests`, and `BeautifulSoup4` across Infopark, Technopark, Naukri, Indeed, Glassdoor, LinkedIn, Wellfound, Google Jobs, Internshala, RemoteOK, Arbeitnow, and more
- **Email Automation:** Gmail SMTP with PDF resume attachment (`modules/email_sender.py`) — **strictly gated by explicit human-in-the-loop approval**
- **Deployment:** `Dockerfile.backend`, `Dockerfile.frontend`, and `docker-compose.yml`

---

## Quickstart (Local Development)

### 1. Clone & Set Up Python Environment

```bash
git clone https://github.com/conbott/JobPilot-AI.git
cd JobPilot-AI

python -m venv venv
# Windows PowerShell:
.\venv\Scripts\Activate.ps1
# macOS / Linux:
source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Configure `.env`

```powershell
copy .env.example .env
```

Fill in your candidate profile, Gmail App Password, and optional cloud AI keys in `.env`.

### 3. Run the Full Stack (FastAPI + React)

**Option A — One-Click Windows Launcher (`start.bat`):**
Double-click `start.bat` (or run `.\start.bat` in PowerShell) to launch both the FastAPI backend (`:8000`) and React frontend (`:5173`) and open the UI automatically.

**Option B — Manual Terminals:**

**Terminal 1 — FastAPI REST Backend (`http://localhost:8000`):**
```powershell
uvicorn backend.main:app --reload --port 8000
```

**Terminal 2 — React Frontend (`http://localhost:5173`):**
```powershell
cd frontend
npm install
npm run dev
```

*(Optional) Run the legacy Streamlit UI instead:*
```powershell
streamlit run app.py
```

---

## Docker Deployment

```bash
docker compose up --build
```
- React Frontend: `http://localhost:3000`
- FastAPI Backend & Swagger Docs: `http://localhost:8000/docs`
