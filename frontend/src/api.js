const API_BASE = import.meta.env.VITE_API_BASE || "";

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || data.message || `Request failed (${res.status})`);
  }
  return data;
}

export const api = {
  health: () => request("/api/health"),
  getProfile: () => request("/api/profile"),
  updateProfile: (payload) =>
    request("/api/profile", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  uploadResume: (file) => {
    const fd = new FormData();
    fd.append("file", file);
    return request("/api/profile/resume", {
      method: "POST",
      body: fd,
    });
  },
  searchJobs: (payload) =>
    request("/api/jobs/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listJobs: () => request("/api/jobs"),
  scanJobEmail: (jobId, job) =>
    request(`/api/jobs/${encodeURIComponent(jobId)}/scan-email`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job }),
    }),
  matchJob: (jobId, payload) =>
    request(`/api/jobs/${encodeURIComponent(jobId)}/match`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  generateApplication: (payload) =>
    request("/api/applications/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  rejectApplication: (appId, reason) =>
    request(`/api/applications/${appId}/reject`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason }),
    }),
  sendApplication: (appId, payload) =>
    request(`/api/applications/${appId}/send`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listApplications: () => request("/api/applications"),
  testGmail: (payload) =>
    request("/api/gmail/test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
};
