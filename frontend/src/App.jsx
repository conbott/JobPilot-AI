import React, { useEffect, useMemo, useState } from "react";
import {
  ArrowUp,
  Briefcase,
  CheckCircle2,
  Cpu,
  Database,
  ExternalLink,
  FileText,
  History,
  Mail,
  MapPin,
  Search,
  Send,
  Sparkles,
  Star,
  Upload,
  User,
  XCircle,
  Zap,
} from "lucide-react";
import { api } from "./api";

const ALL_PORTALS = [
  "infopark",
  "technopark",
  "naukri",
  "indeed",
  "glassdoor",
  "linkedin",
  "wellfound",
  "google",
  "internshala",
  "workday",
  "superset",
  "tcs",
  "oracle",
  "infosys",
  "wipro",
  "remotive",
  "remoteok",
  "arbeitnow",
  "jobicy",
  "himalayas",
  "zip_recruiter",
  "bayt",
  "seek",
  "bdjobs",
];

const DEFAULT_PORTALS = [
  "infopark",
  "technopark",
  "naukri",
  "indeed",
  "glassdoor",
  "wellfound",
  "linkedin",
  "remoteok",
  "arbeitnow",
];

const EXPERIENCE_LEVELS = [
  "All Experience Levels",
  "Strict Freshers Only (0 yrs / Intern / Trainee / New Grad)",
  "Junior / Early Career (1-2 yrs)",
  "All Fresher & Junior (0-2 yrs)",
  "Mid-Level (2-5 yrs)",
  "Senior / Lead (5+ yrs)",
];

function getAmbitionBoxUrl(job) {
  const stored = String(job?.ambitionbox_url || "");
  if (stored && !stored.includes("keyword=") && !stored.includes("?query=")) {
    return stored;
  }
  const company = String(job?.company || "").trim();
  return company
    ? `https://www.ambitionbox.com/search?q=${encodeURIComponent(company)}`
    : "https://www.ambitionbox.com/";
}

function getGlassdoorUrl(company) {
  const c = String(company || "").trim();
  return c
    ? `https://www.glassdoor.co.in/Search/results.htm?keyword=${encodeURIComponent(c)}`
    : "https://www.glassdoor.co.in/";
}

function formatRelativeDate(dateStr) {
  if (!dateStr) return "Recently active";
  const parsed = new Date(dateStr);
  if (Number.isNaN(parsed.getTime())) return "Recently active";
  const diffDays = Math.max(0, Math.floor((Date.now() - parsed.getTime()) / (1000 * 60 * 60 * 24)));
  if (diffDays === 0) return "Posted today";
  if (diffDays === 1) return "Yesterday";
  if (diffDays < 7) return `${diffDays}d ago`;
  if (diffDays < 14) return "1w ago";
  if (diffDays < 30) return `${Math.floor(diffDays / 7)}w ago`;
  return `${Math.floor(diffDays / 30)}mo ago`;
}

export default function App() {
  const [activeTab, setActiveTab] = useState("discover");
  const [health, setHealth] = useState(null);
  const [toast, setToast] = useState(null);

  // Profile State
  const [profile, setProfile] = useState({
    name: "",
    email: "",
    phone: "",
    linkedin: "",
    portfolio: "",
    resume_filename: "",
    resume_text: "",
  });
  const [savingProfile, setSavingProfile] = useState(false);

  // AI & Gmail Config
  const [provider, setProvider] = useState("Local (Ollama)");
  const [modelName, setModelName] = useState("qwen2.5-coder:7b");
  const [apiKey, setApiKey] = useState("");
  const [gmailSender, setGmailSender] = useState("");
  const [gmailPassword, setGmailPassword] = useState("");

  // Search State
  const [searchTerms, setSearchTerms] = useState("AI Developer, Data Scientist");
  const [location, setLocation] = useState("India, Kochi, Kerala");
  const [selectedPortals, setSelectedPortals] = useState(DEFAULT_PORTALS);
  const [resultsWanted, setResultsWanted] = useState(10);
  const [experienceLevel, setExperienceLevel] = useState(EXPERIENCE_LEVELS[1]);
  const [salaryUnit, setSalaryUnit] = useState("None");
  const [salaryValue, setSalaryValue] = useState(4);
  const [isRemote, setIsRemote] = useState(false);
  const [strictRoleRelevance, setStrictRoleRelevance] = useState(true);
  const [allowQaRoles, setAllowQaRoles] = useState(false);
  const [sortBy, setSortBy] = useState("newest");
  const [searching, setSearching] = useState(false);

  // Data Lists
  const [jobs, setJobs] = useState([]);
  const [applications, setApplications] = useState([]);
  const [historyFilter, setHistoryFilter] = useState("all");
  const [expandedAppId, setExpandedAppId] = useState(null);

  // Selected Job & Review State
  const [selectedJob, setSelectedJob] = useState(null);
  const [currentApp, setCurrentApp] = useState(null);
  const [recipientEmail, setRecipientEmail] = useState("");
  const [subject, setSubject] = useState("");
  const [coverLetter, setCoverLetter] = useState("");
  const [generating, setGenerating] = useState(false);
  const [sending, setSending] = useState(false);
  const [matchingJobId, setMatchingJobId] = useState(null);
  const [scanningJobId, setScanningJobId] = useState(null);

  const showToast = (type, message) => {
    setToast({ type, message });
    setTimeout(() => {
      setToast((prev) => (prev?.message === message ? null : prev));
    }, 4500);
  };

  const loadInitialData = async () => {
    try {
      const [h, p, a] = await Promise.all([
        api.health(),
        api.getProfile(),
        api.listApplications(),
      ]);
      setHealth(h);
      if (h.ollama_models?.length && !h.ollama_models.includes(modelName)) {
        setModelName(h.ollama_models[0]);
      }
      if (h.gmail_sender_email) setGmailSender(h.gmail_sender_email);
      if (p.profile) setProfile((prev) => ({ ...prev, ...p.profile }));
      if (a.applications) setApplications(a.applications);
    } catch (err) {
      showToast("error", `Backend connection error: ${err.message}`);
    }
  };

  useEffect(() => {
    loadInitialData();
  }, []);

  const refreshHealthAndHistory = async () => {
    try {
      const [h, a] = await Promise.all([api.health(), api.listApplications()]);
      setHealth(h);
      setApplications(a.applications || []);
    } catch {
      // ignore transient refresh failure
    }
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      const res = await api.updateProfile(profile);
      setProfile((prev) => ({ ...prev, ...res.profile }));
      showToast("success", "Candidate profile saved to SQLite.");
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setSavingProfile(false);
    }
  };

  const handleResumeUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.uploadResume(file);
      setProfile((prev) => ({ ...prev, ...res.profile }));
      showToast("success", `Uploaded ${file.name} (${res.extracted_chars} chars extracted).`);
    } catch (err) {
      showToast("error", err.message);
    }
  };

  const handleTestGmail = async () => {
    try {
      const res = await api.testGmail({
        sender_email: gmailSender || undefined,
        app_password: gmailPassword || undefined,
      });
      showToast(res.success ? "success" : "error", res.message);
    } catch (err) {
      showToast("error", err.message);
    }
  };

  const togglePortal = (portal) => {
    setSelectedPortals((prev) =>
      prev.includes(portal) ? prev.filter((p) => p !== portal) : [...prev, portal]
    );
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!selectedPortals.length) {
      showToast("error", "Select at least one job portal.");
      return;
    }
    setSearching(true);
    try {
      let minSalaryInr = 0;
      if (salaryUnit === "Monthly") minSalaryInr = Number(salaryValue) * 12;
      if (salaryUnit === "LPA") minSalaryInr = Number(salaryValue) * 100000;

      const res = await api.searchJobs({
        search_terms: searchTerms,
        location,
        sites: selectedPortals,
        results_wanted: Number(resultsWanted),
        is_remote: isRemote,
        experience_level: experienceLevel,
        min_salary_inr: minSalaryInr,
        strict_role_relevance: strictRoleRelevance,
        allow_qa_roles: allowQaRoles,
      });
      setJobs(res.jobs || []);
      await refreshHealthAndHistory();
      showToast("success", `Found ${res.count} matching jobs.`);
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setSearching(false);
    }
  };

  const handleScanEmail = async (job) => {
    setScanningJobId(job.id);
    try {
      const res = await api.scanJobEmail(job.id, job);
      if (res.job) {
        setJobs((prev) => prev.map((j) => (j.id === job.id ? res.job : j)));
        if (selectedJob?.id === job.id) {
          setSelectedJob(res.job);
          if (res.hr_email) setRecipientEmail(res.hr_email);
        }
      }
      showToast(
        res.found ? "success" : "info",
        res.found ? `Found HR email: ${res.hr_email}` : "No public HR email found on company site."
      );
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setScanningJobId(null);
    }
  };

  const handleMatchCv = async (job) => {
    setMatchingJobId(job.id);
    try {
      const res = await api.matchJob(job.id, {
        provider,
        model_name: modelName,
        api_key: apiKey || undefined,
        job,
      });
      if (res.job) {
        setJobs((prev) => prev.map((j) => (j.id === job.id ? res.job : j)));
        if (selectedJob?.id === job.id) setSelectedJob(res.job);
      }
      showToast("success", `CV Match computed: ${res.match.match_score}%`);
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setMatchingJobId(null);
    }
  };

  const openReviewCenter = (job) => {
    setSelectedJob(job);
    setCurrentApp(null);
    setRecipientEmail(job.hr_email || "");
    setSubject(`Application for ${job.title} - ${profile.name || "Candidate"}`);
    setCoverLetter("");
    setActiveTab("review");
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const handleGenerateLetter = async () => {
    if (!selectedJob) return;
    setGenerating(true);
    try {
      const res = await api.generateApplication({
        job_id: selectedJob.id,
        provider,
        model_name: modelName,
        api_key: apiKey || undefined,
        job: selectedJob,
      });
      const appObj = res.application;
      setCurrentApp(appObj);
      setRecipientEmail(appObj.recipient_email || selectedJob.hr_email || "");
      setSubject(appObj.subject);
      setCoverLetter(appObj.cover_letter);
      await refreshHealthAndHistory();
      showToast("success", "LangChain drafted your cover letter. Review and edit before approving.");
    } catch (err) {
      showToast("error", err.message);
    } finally {
      setGenerating(false);
    }
  };

  const handleApproveAndSend = async () => {
    if (!currentApp) {
      showToast("error", "Generate a cover letter draft first.");
      return;
    }
    if (!recipientEmail.includes("@")) {
      showToast("error", "Enter a valid target HR/recruiter email address.");
      return;
    }
    setSending(true);
    try {
      const res = await api.sendApplication(currentApp.id, {
        recipient_email: recipientEmail,
        subject,
        cover_letter: coverLetter,
        sender_email: gmailSender || undefined,
        app_password: gmailPassword || undefined,
      });
      setCurrentApp(res.application);
      await refreshHealthAndHistory();
      showToast("success", res.message || "Application approved and sent!");
    } catch (err) {
      showToast("error", err.message);
      await refreshHealthAndHistory();
    } finally {
      setSending(false);
    }
  };

  const handleRejectDraft = async () => {
    if (!currentApp) {
      setActiveTab("discover");
      return;
    }
    try {
      const res = await api.rejectApplication(currentApp.id, "Rejected by user during human review.");
      setCurrentApp(res.application);
      await refreshHealthAndHistory();
      showToast("info", "Draft rejected and logged in SQLite history.");
    } catch (err) {
      showToast("error", err.message);
    }
  };

  const sortedJobs = useMemo(() => {
    const copy = [...jobs];
    if (sortBy === "match") {
      copy.sort((a, b) => (b.match_score ?? -1) - (a.match_score ?? -1));
    } else if (sortBy === "rating") {
      copy.sort((a, b) => (b.company_rating ?? -1) - (a.company_rating ?? -1));
    } else if (sortBy === "newest") {
      copy.sort((a, b) => {
        const da = a.date_posted ? new Date(a.date_posted).getTime() : 0;
        const db = b.date_posted ? new Date(b.date_posted).getTime() : 0;
        return (Number.isNaN(db) ? 0 : db) - (Number.isNaN(da) ? 0 : da);
      });
    }
    return copy;
  }, [jobs, sortBy]);

  const filteredApplications = useMemo(() => {
    if (historyFilter === "all") return applications;
    return applications.filter((a) => a.status === historyFilter);
  }, [applications, historyFilter]);

  return (
    <div className="app-shell">
      {/* Top Navbar */}
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon">
            <Zap size={18} strokeWidth={2.6} />
          </div>
          <span>
            JobPilot <span style={{ color: "var(--lemon)" }}>AI</span>
          </span>
        </div>

        <nav className="nav-pills">
          <button
            className={`nav-pill ${activeTab === "discover" ? "active" : ""}`}
            onClick={() => setActiveTab("discover")}
          >
            <Search size={15} /> Discover Jobs
          </button>
          <button
            className={`nav-pill ${activeTab === "review" ? "active" : ""}`}
            onClick={() => setActiveTab("review")}
          >
            <Send size={15} /> Review & Apply
          </button>
          <button
            className={`nav-pill ${activeTab === "history" ? "active" : ""}`}
            onClick={() => setActiveTab("history")}
          >
            <History size={15} /> History ({applications.length})
          </button>
        </nav>

        <div className="status-pills">
          <span className="status-chip">
            <span className={`dot ${health?.ollama_connected ? "dot-green" : "dot-red"}`} />
            Ollama {health?.ollama_connected ? "Online" : "Offline"}
          </span>
          <span className="status-chip">
            <Database size={12} style={{ color: "var(--lemon)" }} /> SQLite
          </span>
          <span className="status-chip">
            <Mail size={12} style={{ color: health?.gmail_configured ? "var(--lemon)" : "var(--text-muted)" }} />
            {health?.gmail_configured ? "Gmail Ready" : "Gmail Unset"}
          </span>
        </div>
      </header>

      {/* Toast Banner */}
      {toast && (
        <div
          className="toast-banner"
          style={{
            border: `1px solid ${
              toast.type === "error"
                ? "var(--danger)"
                : toast.type === "success"
                ? "var(--lemon)"
                : "var(--border-strong)"
            }`,
          }}
        >
          {toast.message}
        </div>
      )}

      <div className="workspace">
        {/* Left Sidebar */}
        <aside className="sidebar">
          <div className="panel-elevated">
            <h3 className="section-title">
              <User size={14} style={{ color: "var(--lemon)" }} /> Candidate Profile
            </h3>
            <form onSubmit={handleSaveProfile}>
              <div className="field">
                <label>Full Name</label>
                <input
                  className="input"
                  value={profile.name}
                  onChange={(e) => setProfile({ ...profile, name: e.target.value })}
                  placeholder="Your Full Name"
                />
              </div>
              <div className="field">
                <label>Email</label>
                <input
                  className="input input-mono"
                  value={profile.email}
                  onChange={(e) => setProfile({ ...profile, email: e.target.value })}
                  placeholder="you@gmail.com"
                />
              </div>
              <div className="field">
                <label>Phone</label>
                <input
                  className="input input-mono"
                  value={profile.phone}
                  onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
                />
              </div>
              <div className="field">
                <label>LinkedIn</label>
                <input
                  className="input input-mono"
                  value={profile.linkedin}
                  onChange={(e) => setProfile({ ...profile, linkedin: e.target.value })}
                />
              </div>
              <div className="field">
                <label>Portfolio / GitHub</label>
                <input
                  className="input input-mono"
                  value={profile.portfolio}
                  onChange={(e) => setProfile({ ...profile, portfolio: e.target.value })}
                />
              </div>
              <button type="submit" className="btn btn-lemon" style={{ width: "100%" }} disabled={savingProfile}>
                {savingProfile ? "Saving..." : "Save Profile"}
              </button>
            </form>
          </div>

          <div className="panel-elevated">
            <h3 className="section-title">
              <FileText size={14} style={{ color: "var(--lemon)" }} /> Active Resume (PDF)
            </h3>
            <div style={{ fontSize: "0.8rem", color: "var(--text-secondary)", marginBottom: "0.6rem" }}>
              {profile.resume_filename ? (
                <span className="badge badge-lemon">Active: {profile.resume_filename}</span>
              ) : (
                <span>No resume uploaded yet</span>
              )}
            </div>
            <label className="btn btn-secondary btn-sm" style={{ width: "100%", cursor: "pointer" }}>
              <Upload size={14} /> Upload PDF Resume
              <input type="file" accept=".pdf" hidden onChange={handleResumeUpload} />
            </label>
          </div>

          <div className="panel-elevated">
            <h3 className="section-title">
              <Cpu size={14} style={{ color: "var(--lemon)" }} /> LangChain AI Model
            </h3>
            <div className="field">
              <label>Provider</label>
              <select
                className="select"
                value={provider}
                onChange={(e) => {
                  const val = e.target.value;
                  setProvider(val);
                  if (val === "Local (Ollama)") setModelName(health?.ollama_models?.[0] || "qwen2.5-coder:7b");
                  if (val === "Google Gemini") setModelName("gemini-3.5-flash-lite");
                  if (val === "OpenAI") setModelName("gpt-4o-mini");
                }}
              >
                <option>Local (Ollama)</option>
                <option>Google Gemini</option>
                <option>OpenAI</option>
              </select>
            </div>
            <div className="field">
              <label>Model</label>
              {provider === "Local (Ollama)" && health?.ollama_models?.length ? (
                <select className="select" value={modelName} onChange={(e) => setModelName(e.target.value)}>
                  {health.ollama_models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              ) : (
                <input className="input" value={modelName} onChange={(e) => setModelName(e.target.value)} />
              )}
            </div>
            {provider !== "Local (Ollama)" && (
              <div className="field">
                <label>API Key (optional if in .env)</label>
                <input
                  type="password"
                  className="input"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="Loaded from .env if blank"
                />
              </div>
            )}
          </div>

          <div className="panel-elevated">
            <h3 className="section-title">
              <Mail size={14} style={{ color: "var(--lemon)" }} /> Gmail SMTP
            </h3>
            <div className="field">
              <label>Sender Email</label>
              <input
                className="input input-mono"
                value={gmailSender}
                onChange={(e) => setGmailSender(e.target.value)}
                placeholder="Loaded from .env"
              />
            </div>
            <div className="field">
              <label>App Password (16-char)</label>
              <input
                type="password"
                className="input"
                value={gmailPassword}
                onChange={(e) => setGmailPassword(e.target.value)}
                placeholder="Loaded from .env if blank"
              />
            </div>
            <button type="button" className="btn btn-secondary btn-sm" style={{ width: "100%" }} onClick={handleTestGmail}>
              Test Gmail Connection
            </button>
          </div>
        </aside>

        {/* Main Content */}
        <main className="main-content">
          {/* KPI Strip */}
          <div className="kpi-strip">
            <div className="kpi-card">
              <div className="kpi-value">{jobs.length}</div>
              <div className="kpi-label">Active Discovered Jobs</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{jobs.filter((j) => j.hr_email).length}</div>
              <div className="kpi-label">Direct HR Emails Found</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{health?.stats?.applications_sent ?? 0}</div>
              <div className="kpi-label">Applications Sent</div>
            </div>
            <div className="kpi-card">
              <div className="kpi-value">{health?.stats?.applications_draft ?? 0}</div>
              <div className="kpi-label">Pending Human Review</div>
            </div>
          </div>

          {/* TAB 1: DISCOVER JOBS */}
          {activeTab === "discover" && (
            <>
              <form className="panel" onSubmit={handleSearch} style={{ marginBottom: "1.5rem" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" }}>
                  <div>
                    <h2 style={{ margin: 0, fontSize: "1.25rem", fontWeight: 800 }}>
                      Automated Job Discovery
                    </h2>
                    <p style={{ margin: "0.2rem 0 0", fontSize: "0.84rem", color: "var(--text-secondary)" }}>
                      Search Kerala IT Parks, Naukri, Indeed, Glassdoor, LinkedIn & Remote boards with CV matching.
                    </p>
                  </div>
                  <button type="submit" className="btn btn-lemon" disabled={searching}>
                    <Search size={16} /> {searching ? "Searching Portals..." : "Search Jobs"}
                  </button>
                </div>

                <div className="search-grid-main">
                  <div className="field">
                    <label>Job Designations (comma-separated)</label>
                    <input
                      className="input"
                      value={searchTerms}
                      onChange={(e) => setSearchTerms(e.target.value)}
                      placeholder="AI Developer, Data Scientist"
                    />
                  </div>
                  <div className="field">
                    <label>Location</label>
                    <input
                      className="input"
                      value={location}
                      onChange={(e) => setLocation(e.target.value)}
                      placeholder="India, Kochi, Kerala"
                    />
                  </div>
                  <div className="field">
                    <label>Max / Role</label>
                    <input
                      type="number"
                      min={1}
                      max={30}
                      className="input input-mono"
                      value={resultsWanted}
                      onChange={(e) => setResultsWanted(e.target.value)}
                    />
                  </div>
                </div>

                <div className="search-grid-sub">
                  <div className="field">
                    <label>Experience / Seniority Level</label>
                    <select
                      className="select"
                      value={experienceLevel}
                      onChange={(e) => setExperienceLevel(e.target.value)}
                    >
                      {EXPERIENCE_LEVELS.map((lvl) => (
                        <option key={lvl} value={lvl}>
                          {lvl}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="field">
                    <label>Minimum Salary Filter</label>
                    <div style={{ display: "flex", gap: "0.45rem" }}>
                      <select
                        className="select"
                        value={salaryUnit}
                        onChange={(e) => setSalaryUnit(e.target.value)}
                      >
                        <option value="None">No Minimum</option>
                        <option value="LPA">Annual (LPA)</option>
                        <option value="Monthly">Monthly (INR)</option>
                      </select>
                      {salaryUnit !== "None" && (
                        <input
                          type="number"
                          className="input"
                          style={{ width: 100 }}
                          value={salaryValue}
                          onChange={(e) => setSalaryValue(e.target.value)}
                        />
                      )}
                    </div>
                  </div>

                  <div className="field">
                    <label>Filters</label>
                    <div style={{ display: "flex", gap: "0.9rem", flexWrap: "wrap", paddingTop: "0.35rem", fontSize: "0.8rem" }}>
                      <label style={{ display: "inline-flex", alignItems: "center", gap: 5, cursor: "pointer" }}>
                        <input type="checkbox" checked={isRemote} onChange={(e) => setIsRemote(e.target.checked)} />
                        Remote Only
                      </label>
                      <label style={{ display: "inline-flex", alignItems: "center", gap: 5, cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          checked={strictRoleRelevance}
                          onChange={(e) => setStrictRoleRelevance(e.target.checked)}
                        />
                        Strict Role Match
                      </label>
                      <label style={{ display: "inline-flex", alignItems: "center", gap: 5, cursor: "pointer" }}>
                        <input
                          type="checkbox"
                          checked={allowQaRoles}
                          onChange={(e) => setAllowQaRoles(e.target.checked)}
                        />
                        Include QA
                      </label>
                    </div>
                  </div>
                </div>

                <div className="field" style={{ marginTop: "0.5rem", marginBottom: 0 }}>
                  <label>Job Platforms & Portals ({selectedPortals.length} selected)</label>
                  <div className="portal-grid">
                    {ALL_PORTALS.map((portal) => (
                      <button
                        type="button"
                        key={portal}
                        onClick={() => togglePortal(portal)}
                        className={`portal-chip ${selectedPortals.includes(portal) ? "selected" : ""}`}
                      >
                        {portal}
                      </button>
                    ))}
                  </div>
                </div>
              </form>

              {/* Results Header */}
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" }}>
                <h3 className="mono-heading" style={{ margin: 0 }}>
                  Discovered Job Listings ({sortedJobs.length})
                </h3>
                <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                  <span className="mono-meta">Sort by:</span>
                  <select className="select input-mono" style={{ width: 200 }} value={sortBy} onChange={(e) => setSortBy(e.target.value)}>
                    <option value="newest">Most Recent First</option>
                    <option value="match">Highest CV Match</option>
                    <option value="rating">Company Rating</option>
                  </select>
                </div>
              </div>

              {sortedJobs.length === 0 ? (
                <div className="panel" style={{ textAlign: "center", padding: "3rem 1rem", color: "var(--text-secondary)" }}>
                  Run a job search above to populate matching openings.
                </div>
              ) : (
                <div className="jobs-grid">
                  {sortedJobs.map((job) => (
                    <div key={job.id} className="job-card">
                      <div>
                        <div style={{ display: "flex", justifyContent: "space-between", gap: "0.5rem", alignItems: "flex-start" }}>
                          <h4 className="job-card-title">{job.title}</h4>
                          {job.match_score !== null && job.match_score !== undefined && (
                            <span className="badge badge-lemon">{job.match_score}% CV Match</span>
                          )}
                        </div>

                        <div style={{ fontSize: "0.85rem", color: "var(--text-secondary)", display: "flex", flexWrap: "wrap", gap: "0.5rem", alignItems: "center", marginBottom: "0.5rem" }}>
                          <strong style={{ color: "var(--text-primary)" }}>{job.company}</strong>
                          {job.company_rating && (
                            <span className={`badge ${job.company_rating < 3.0 ? "badge-red" : "badge-amber"}`}>
                              <Star size={11} /> {job.company_rating.toFixed(1)}
                              {job.company_reviews_count ? ` (${job.company_reviews_count})` : ""}
                            </span>
                          )}
                          <span style={{ display: "inline-flex", alignItems: "center", gap: 3 }}>
                            <MapPin size={12} /> {job.location || "India"}
                          </span>
                        </div>

                        <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginBottom: "0.65rem" }}>
                          <span className="badge">{job.site?.toUpperCase()}</span>
                          <span className="badge">{job.experience_level}</span>
                          <span className="badge">{formatRelativeDate(job.date_posted)}</span>
                          {job.is_remote && <span className="badge badge-lemon">Remote</span>}
                          <span className="badge">{job.salary_display || "Undisclosed"}</span>
                          {job.hr_email ? (
                            <span className="badge badge-lemon">{job.hr_email}</span>
                          ) : (
                            <span className="badge">Email not listed</span>
                          )}
                        </div>

                        {job.match_summary && (
                          <div className="match-box">
                            <div>{job.match_summary}</div>
                            {job.matching_skills?.length > 0 && (
                              <div className="match-label-matched">
                                Matched: {job.matching_skills.join(", ")}
                              </div>
                            )}
                            {job.missing_skills?.length > 0 && (
                              <div className="match-label-gaps">
                                Gaps: {job.missing_skills.join(", ")}
                              </div>
                            )}
                          </div>
                        )}
                      </div>

                      <div className="job-card-actions">
                        <button
                          className="btn btn-lemon btn-sm"
                          onClick={() => openReviewCenter(job)}
                        >
                          <Send size={13} /> Review & Apply
                        </button>
                        <button
                          className="btn btn-secondary btn-sm"
                          disabled={matchingJobId === job.id}
                          onClick={() => handleMatchCv(job)}
                        >
                          <Sparkles size={13} /> {matchingJobId === job.id ? "Matching..." : "Match CV"}
                        </button>
                        {!job.hr_email && (
                          <button
                            className="btn btn-secondary btn-sm"
                            disabled={scanningJobId === job.id}
                            onClick={() => handleScanEmail(job)}
                          >
                            <Mail size={13} /> {scanningJobId === job.id ? "Scanning..." : "Find Email"}
                          </button>
                        )}
                        {job.job_url && (
                          <a href={job.job_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                            <ExternalLink size={13} /> Job
                          </a>
                        )}
                        {job.company && (
                          <a
                            href={getAmbitionBoxUrl(job)}
                            target="_blank"
                            rel="noreferrer"
                            className="btn btn-secondary btn-sm"
                          >
                            Reviews
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          {/* TAB 2: HUMAN-IN-THE-LOOP REVIEW & APPLY */}
          {activeTab === "review" && (
            <div className="panel">
              {!selectedJob ? (
                <div style={{ textAlign: "center", padding: "3rem 1rem", color: "var(--text-secondary)" }}>
                  Select a job from <strong>Discover Jobs</strong> and click <strong>Review & Apply</strong> to draft and approve your application.
                </div>
              ) : (
                <div className="review-grid">
                  <div>
                    <button className="btn btn-secondary btn-sm" onClick={() => setActiveTab("discover")} style={{ marginBottom: "0.85rem" }}>
                      Back to All Jobs
                    </button>
                    <h2 style={{ margin: "0 0 0.35rem", fontSize: "1.25rem", overflowWrap: "anywhere" }}>{selectedJob.title}</h2>
                    <div style={{ color: "var(--text-secondary)", fontSize: "0.88rem", marginBottom: "0.85rem" }}>
                      <strong style={{ color: "var(--lemon-text)" }}>{selectedJob.company}</strong> — {selectedJob.location || "India"}
                    </div>

                    <div style={{ display: "flex", flexWrap: "wrap", gap: "0.4rem", marginBottom: "1rem" }}>
                      <span className="badge">{selectedJob.site?.toUpperCase()}</span>
                      <span className="badge">{selectedJob.experience_level}</span>
                      <span className="badge">{selectedJob.salary_display}</span>
                      {selectedJob.match_score !== null && selectedJob.match_score !== undefined && (
                        <span className="badge badge-lemon">{selectedJob.match_score}% CV Match</span>
                      )}
                    </div>

                    <div style={{ display: "flex", gap: "0.5rem", marginBottom: "1rem", flexWrap: "wrap" }}>
                      <button
                        className="btn btn-secondary btn-sm"
                        disabled={matchingJobId === selectedJob.id}
                        onClick={() => handleMatchCv(selectedJob)}
                      >
                        <Sparkles size={13} /> {matchingJobId === selectedJob.id ? "Analysing..." : "Run CV Match"}
                      </button>
                      <button
                        className="btn btn-secondary btn-sm"
                        disabled={scanningJobId === selectedJob.id}
                        onClick={() => handleScanEmail(selectedJob)}
                      >
                        <Mail size={13} /> {scanningJobId === selectedJob.id ? "Scanning..." : "Scan Company Site"}
                      </button>
                      {selectedJob.job_url && (
                        <a href={selectedJob.job_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                          <ExternalLink size={13} /> Open Job Portal
                        </a>
                      )}
                    </div>

                    <div className="field">
                      <label>Job Description</label>
                      <textarea
                        className="textarea"
                        rows={14}
                        readOnly
                        value={selectedJob.description || "No full description provided by the job board."}
                      />
                    </div>
                  </div>

                  <div className="panel-elevated">
                    <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" }}>
                      <h3 className="mono-heading" style={{ margin: 0 }}>
                        Human-in-the-Loop Action Center
                      </h3>
                      {currentApp && (
                        <span className={`badge ${currentApp.status === "sent" ? "badge-green" : currentApp.status === "rejected" ? "badge-red" : "badge-lemon"}`}>
                          Status: {currentApp.status.toUpperCase()}
                        </span>
                      )}
                    </div>

                    <div style={{ display: "flex", gap: "0.65rem", marginBottom: "1rem", flexWrap: "wrap" }}>
                      <button className="btn btn-lemon" onClick={handleGenerateLetter} disabled={generating}>
                        <Sparkles size={15} /> {generating ? "Drafting via LangChain..." : currentApp ? "Regenerate Cover Letter" : "Generate Cover Letter"}
                      </button>
                      <span className="badge">
                        Attachment: {profile.resume_filename || "resume.pdf"}
                      </span>
                    </div>

                    <div className="field">
                      <label>Target Recipient HR Email *</label>
                      <input
                        className="input input-mono"
                        value={recipientEmail}
                        onChange={(e) => setRecipientEmail(e.target.value)}
                        placeholder="e.g. hr@company.com or careers@company.com"
                      />
                    </div>

                    <div className="field">
                      <label>Email Subject</label>
                      <input
                        className="input input-mono"
                        value={subject}
                        onChange={(e) => setSubject(e.target.value)}
                      />
                    </div>

                    <div className="field">
                      <label>Cover Letter (Review & Edit before approval)</label>
                      <textarea
                        className="textarea"
                        rows={13}
                        value={coverLetter}
                        onChange={(e) => setCoverLetter(e.target.value)}
                        placeholder="Click 'Generate Cover Letter' above to draft a tailored email with LangChain..."
                      />
                    </div>

                    <div style={{ display: "flex", gap: "0.75rem", marginTop: "0.5rem", flexWrap: "wrap" }}>
                      <button
                        className="btn btn-lemon"
                        style={{ flex: 1 }}
                        disabled={sending || !coverLetter.trim()}
                        onClick={handleApproveAndSend}
                      >
                        <CheckCircle2 size={16} /> {sending ? "Sending via Gmail..." : "Approve & Send Application"}
                      </button>
                      <button
                        className="btn btn-danger"
                        onClick={handleRejectDraft}
                      >
                        <XCircle size={16} /> Reject Draft
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: APPLICATION HISTORY */}
          {activeTab === "history" && (
            <div className="panel">
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" }}>
                <h2 className="mono-heading" style={{ margin: 0 }}>SQLite Application History</h2>
                <div className="segmented-control">
                  {["all", "sent", "draft", "rejected", "failed"].map((st) => (
                    <button
                      key={st}
                      className={`portal-chip ${historyFilter === st ? "selected" : ""}`}
                      onClick={() => setHistoryFilter(st)}
                    >
                      {st.toUpperCase()}
                    </button>
                  ))}
                </div>
              </div>

              {filteredApplications.length === 0 ? (
                <div style={{ padding: "2.5rem 1rem", textAlign: "center", color: "var(--text-secondary)" }}>
                  No application records found for this filter.
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                  {filteredApplications.map((appItem) => {
                    const isExpanded = expandedAppId === appItem.id;
                    return (
                      <div key={appItem.id} className={`history-row history-row-${appItem.status}`}>
                        <div
                          onClick={() => setExpandedAppId(isExpanded ? null : appItem.id)}
                          style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "1rem", flexWrap: "wrap", cursor: "pointer" }}
                        >
                          <div>
                            <div style={{ fontWeight: 700, fontSize: "0.96rem", overflowWrap: "anywhere" }}>
                              {appItem.job_title}{" "}
                              <span style={{ color: "var(--text-secondary)", fontWeight: 500 }}>
                                @ {appItem.company}
                              </span>
                            </div>
                            <div className="mono-meta" style={{ marginTop: "0.25rem" }}>
                              To: {appItem.recipient_email || "Not set"} • Subject: {appItem.subject}
                              {appItem.sent_at ? ` • Sent: ${new Date(appItem.sent_at).toLocaleString()}` : ""}
                            </div>
                            {appItem.error_message && (
                              <div style={{ fontSize: "0.78rem", color: "#f87171", marginTop: "0.25rem" }}>
                                Note: {appItem.error_message}
                              </div>
                            )}
                          </div>
                          <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                            <span
                              className={`badge ${
                                appItem.status === "sent"
                                  ? "badge-green"
                                  : appItem.status === "rejected" || appItem.status === "failed"
                                  ? "badge-red"
                                  : "badge-lemon"
                              }`}
                            >
                              {appItem.status.toUpperCase()}
                            </span>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                setExpandedAppId(isExpanded ? null : appItem.id);
                              }}
                            >
                              {isExpanded ? "Hide Details" : "View Details"}
                            </button>
                          </div>
                        </div>

                        {isExpanded && (
                          <div style={{ borderTop: "1px solid var(--border)", paddingTop: "0.85rem", display: "flex", flexDirection: "column", gap: "0.75rem" }}>
                            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.45rem", alignItems: "center" }}>
                              {appItem.job_site && <span className="badge">{appItem.job_site.toUpperCase()}</span>}
                              {appItem.job_location && <span className="badge">{appItem.job_location}</span>}
                              {appItem.experience_level && <span className="badge badge-blue">{appItem.experience_level}</span>}
                              {appItem.salary_display && <span className="badge badge-green">{appItem.salary_display}</span>}
                              {appItem.match_score !== null && appItem.match_score !== undefined && (
                                <span className="badge badge-lemon">{appItem.match_score}% CV Match</span>
                              )}
                            </div>

                            <div className="field" style={{ marginBottom: 0 }}>
                              <label>Cover Letter / Email Sent</label>
                              <textarea
                                className="textarea"
                                rows={8}
                                readOnly
                                value={appItem.cover_letter || ""}
                              />
                            </div>

                            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.5rem" }}>
                              {appItem.job_url && (
                                <a href={appItem.job_url} target="_blank" rel="noreferrer" className="btn btn-secondary btn-sm">
                                  <ExternalLink size={13} /> Open Job Listing
                                </a>
                              )}
                              <a
                                href={getAmbitionBoxUrl(appItem)}
                                target="_blank"
                                rel="noreferrer"
                                className="btn btn-secondary btn-sm"
                              >
                                AmbitionBox Reviews
                              </a>
                              <a
                                href={getGlassdoorUrl(appItem.company)}
                                target="_blank"
                                rel="noreferrer"
                                className="btn btn-secondary btn-sm"
                              >
                                Glassdoor Reviews
                              </a>
                              <button
                                type="button"
                                className="btn btn-lemon btn-sm"
                                onClick={() => {
                                  setSelectedJob({
                                    id: appItem.job_id,
                                    title: appItem.job_title,
                                    company: appItem.company,
                                    location: appItem.job_location || "",
                                    site: appItem.job_site || "",
                                    job_url: appItem.job_url || "",
                                    description: appItem.job_description || "",
                                    hr_email: appItem.recipient_email || "",
                                    salary_display: appItem.salary_display || "Undisclosed",
                                    experience_level: appItem.experience_level || "All Levels",
                                    ambitionbox_url: appItem.ambitionbox_url || "",
                                    glassdoor_url: appItem.glassdoor_url || "",
                                    match_score: appItem.match_score,
                                  });
                                  setCurrentApp(appItem);
                                  setRecipientEmail(appItem.recipient_email || "");
                                  setSubject(appItem.subject || "");
                                  setCoverLetter(appItem.cover_letter || "");
                                  setActiveTab("review");
                                  window.scrollTo({ top: 0, behavior: "smooth" });
                                }}
                              >
                                Open in Review Center
                              </button>
                            </div>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </main>
      </div>

      <button
        className="back-to-top"
        onClick={() => window.scrollTo({ top: 0, behavior: "smooth" })}
        title="Back to top"
      >
        <ArrowUp size={15} /> Top
      </button>
    </div>
  );
}
