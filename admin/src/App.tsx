import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  Bell,
  ClipboardList,
  Globe,
  LogOut,
  Megaphone,
  MessageSquareWarning,
  RefreshCw,
  Shield,
} from "lucide-react";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://localhost:8000/api/v1";

type Tab = "overview" | "sources" | "jobs" | "feedback" | "announcements" | "audit";

interface Overview {
  active_installations: number;
  active_trackers: number;
  total_sources: number;
  verified_catalog_sources: number;
  successful_checks: number;
  failed_checks: number;
  pending_jobs: number;
  total_notices: number;
  new_notices_detected: number;
  notifications_created: number;
  fcm_sent: number;
  fcm_failed: number;
  ai_summaries_cached: number;
  ai_input_tokens: number;
  ai_output_tokens: number;
  ai_estimated_cost_usd: number;
  estimated_infra_monthly_usd: number;
  estimated_infra_note: string;
  open_feedback_reports: number;
}

interface SourceRow {
  id: string;
  name: string;
  url: string;
  category: string;
  state: string | null;
  source_type: string;
  is_catalog_verified: boolean;
  is_catalog_listed: boolean;
  is_enabled: boolean;
  last_status: string;
  last_error_message: string | null;
  detected_notices_count: number;
}

interface JobRow {
  id: string;
  source_id: string;
  trigger_type: string;
  status: string;
  result_state: string | null;
  attempt_count: number;
  error_message: string | null;
  scheduled_for: string;
}

interface FeedbackRow {
  id: string;
  report_type: string;
  subject: string;
  message: string;
  status: string;
  created_at: string;
}

interface AuditRow {
  id: string;
  actor: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  created_at: string;
}

export default function App() {
  const [adminKey, setAdminKey] = useState<string>(() => sessionStorage.getItem("snt_admin_key") || "");
  const [keyInput, setKeyInput] = useState("");
  const [tab, setTab] = useState<Tab>("overview");
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [overview, setOverview] = useState<Overview | null>(null);
  const [sources, setSources] = useState<SourceRow[]>([]);
  const [jobs, setJobs] = useState<JobRow[]>([]);
  const [feedback, setFeedback] = useState<FeedbackRow[]>([]);
  const [audit, setAudit] = useState<AuditRow[]>([]);

  // New source form
  const [srcName, setSrcName] = useState("");
  const [srcUrl, setSrcUrl] = useState("");
  const [srcCat, setSrcCat] = useState("government_jobs");
  const [srcState, setSrcState] = useState("");
  // Announcement form
  const [annTitle, setAnnTitle] = useState("");
  const [annBody, setAnnBody] = useState("");
  const [annSev, setAnnSev] = useState("info");

  const apiFetch = useCallback(
    async <T,>(path: string, init: RequestInit = {}): Promise<T> => {
      const resp = await fetch(`${API_BASE}${path}`, {
        ...init,
        headers: {
          "Content-Type": "application/json",
          "X-Admin-Key": adminKey,
          ...(init.headers || {}),
        },
      });
      const json = await resp.json();
      if (!resp.ok) {
        throw new Error(json.detail || json.message || `HTTP ${resp.status}`);
      }
      return json.data as T;
    },
    [adminKey]
  );

  const loadAll = useCallback(async () => {
    if (!adminKey) return;
    setError(null);
    try {
      const [ov, srcs, jbs, fb, aud] = await Promise.all([
        apiFetch<Overview>("/admin/overview"),
        apiFetch<SourceRow[]>("/admin/sources"),
        apiFetch<JobRow[]>("/admin/jobs"),
        apiFetch<FeedbackRow[]>("/admin/feedback"),
        apiFetch<AuditRow[]>("/admin/audit"),
      ]);
      setOverview(ov);
      setSources(srcs);
      setJobs(jbs);
      setFeedback(fb);
      setAudit(aud);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load admin data.");
    }
  }, [adminKey, apiFetch]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleLogin = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = keyInput.trim();
    if (!trimmed) return;
    sessionStorage.setItem("snt_admin_key", trimmed);
    setAdminKey(trimmed);
  };

  const handleLogout = () => {
    sessionStorage.removeItem("snt_admin_key");
    setAdminKey("");
    setOverview(null);
  };

  const handleAddSource = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    setError(null);
    try {
      await apiFetch("/admin/sources", {
        method: "POST",
        body: JSON.stringify({
          name: srcName,
          url: srcUrl,
          category: srcCat,
          state: srcState || null,
          is_catalog_verified: true,
          is_catalog_listed: true,
        }),
      });
      setSrcName("");
      setSrcUrl("");
      setSrcState("");
      setNotice("Public source added.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not add source.");
    }
  };

  const toggleSource = async (s: SourceRow) => {
    try {
      await apiFetch(`/admin/sources/${s.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_enabled: !s.is_enabled }),
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to update source.");
    }
  };

  const checkSourceNow = async (s: SourceRow) => {
    setNotice(`Checking ${s.name}...`);
    try {
      const res = await apiFetch<{ state: string }>(`/admin/sources/${s.id}/check-now`, {
        method: "POST",
      });
      setNotice(`${s.name}: ${res.state}`);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Check failed.");
    }
  };

  const resolveFeedback = async (id: string, status: string) => {
    try {
      await apiFetch(`/admin/feedback/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status, admin_notes: `Marked ${status} from admin dashboard.` }),
      });
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not update feedback.");
    }
  };

  const publishAnnouncement = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await apiFetch("/admin/announcements", {
        method: "POST",
        body: JSON.stringify({ title: annTitle, body: annBody, severity: annSev, is_active: true }),
      });
      setAnnTitle("");
      setAnnBody("");
      setNotice("Service announcement published.");
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to publish announcement.");
    }
  };

  if (!adminKey) {
    return (
      <div className="login-wrap">
        <div className="card login-card">
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
            <Shield size={28} color="#0d3b66" />
            <h2 style={{ margin: 0 }}>Admin Dashboard</h2>
          </div>
          <p className="muted">
            Authorized operators only. Administrative controls are never exposed inside the public
            mobile application.
          </p>
          <form onSubmit={handleLogin} style={{ display: "grid", gap: 12 }}>
            <input
              type="password"
              placeholder="Enter ADMIN_API_KEY"
              value={keyInput}
              onChange={(e) => setKeyInput(e.target.value)}
            />
            <button type="submit" className="btn">
              Sign in
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <Bell size={22} />
          <span>SNT Admin</span>
        </div>
        {(
          [
            ["overview", "Overview", Activity],
            ["sources", "Source Catalog", Globe],
            ["jobs", "Monitoring Jobs", ClipboardList],
            ["feedback", "Reports & Feedback", MessageSquareWarning],
            ["announcements", "Announcements", Megaphone],
            ["audit", "Audit Log", Shield],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            className={`nav-btn ${tab === id ? "active" : ""}`}
            onClick={() => setTab(id)}
          >
            <Icon size={18} />
            <span>{label}</span>
          </button>
        ))}
        <div style={{ flex: 1 }} />
        <button className="nav-btn" onClick={handleLogout}>
          <LogOut size={18} />
          <span>Sign out</span>
        </button>
      </aside>

      <main className="main">
        <div className="page-header">
          <div>
            <h1 style={{ margin: 0 }}>Smart Notice Tracker Operations</h1>
            <div className="muted">API: {API_BASE}</div>
          </div>
          <button className="btn secondary" onClick={loadAll}>
            <RefreshCw size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
            Refresh
          </button>
        </div>

        {error && (
          <div className="card" style={{ borderColor: "#fecdca", background: "#fef3f2", marginBottom: 14 }}>
            <strong style={{ color: "#b42318" }}>{error}</strong>
          </div>
        )}
        {notice && (
          <div className="card" style={{ borderColor: "#a6f4c5", background: "#ecfdf3", marginBottom: 14 }}>
            <strong style={{ color: "#027a48" }}>{notice}</strong>
          </div>
        )}

        {tab === "overview" && overview && (
          <>
            <div className="grid-kpi">
              <Kpi label="Active Trackers" value={overview.active_trackers} />
              <Kpi label="Anonymous Installs" value={overview.active_installations} />
              <Kpi label="Verified Sources" value={`${overview.verified_catalog_sources} / ${overview.total_sources}`} />
              <Kpi label="Successful Checks" value={overview.successful_checks} />
              <Kpi label="Failed Checks" value={overview.failed_checks} />
              <Kpi label="Pending Jobs" value={overview.pending_jobs} />
              <Kpi label="New Notices Detected" value={overview.new_notices_detected} />
              <Kpi label="Notifications Created" value={overview.notifications_created} />
              <Kpi label="FCM Sent / Failed" value={`${overview.fcm_sent} / ${overview.fcm_failed}`} />
              <Kpi label="AI Summaries Cached" value={overview.ai_summaries_cached} />
              <Kpi label="AI Cost Estimate (USD)" value={`$${overview.ai_estimated_cost_usd.toFixed(4)}`} />
              <Kpi label="Open Feedback" value={overview.open_feedback_reports} />
            </div>
            <div className="card">
              <h3 style={{ marginTop: 0 }}>Infrastructure Cost Estimate</h3>
              <p style={{ fontSize: 22, fontWeight: 800, color: "#0d3b66", margin: "4px 0" }}>
                ~${overview.estimated_infra_monthly_usd.toFixed(2)} / month
              </p>
              <p className="muted" style={{ margin: 0 }}>{overview.estimated_infra_note}</p>
              <p className="muted">
                AI tokens processed: {overview.ai_input_tokens} input / {overview.ai_output_tokens} output.
              </p>
            </div>
          </>
        )}

        {tab === "sources" && (
          <>
            <div className="card" style={{ marginBottom: 18 }}>
              <h3 style={{ marginTop: 0 }}>Add Verified Public Source</h3>
              <form onSubmit={handleAddSource} className="form-grid">
                <input required placeholder="Source name" value={srcName} onChange={(e) => setSrcName(e.target.value)} />
                <input required type="url" placeholder="https://example.gov.in/" value={srcUrl} onChange={(e) => setSrcUrl(e.target.value)} />
                <select value={srcCat} onChange={(e) => setSrcCat(e.target.value)}>
                  <option value="government_jobs">Government Jobs</option>
                  <option value="railway_recruitment">Railway Recruitment</option>
                  <option value="banking_recruitment">Banking Recruitment</option>
                  <option value="ssc_examinations">SSC Examinations</option>
                  <option value="state_government_recruitment">State Govt Jobs</option>
                  <option value="university_results">University Results</option>
                  <option value="scholarships">Scholarships</option>
                  <option value="public_tenders">Public Tenders</option>
                </select>
                <input placeholder="State (optional)" value={srcState} onChange={(e) => setSrcState(e.target.value)} />
                <button className="btn teal" type="submit">Add Source</button>
              </form>
            </div>
            <div className="card table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Category</th>
                    <th>Status</th>
                    <th>Notices</th>
                    <th>Catalog</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {sources.map((s) => (
                    <tr key={s.id}>
                      <td>
                        <strong>{s.name}</strong>
                        <div className="muted">{s.url}</div>
                        {s.last_error_message && <div style={{ color: "#b42318", fontSize: 12 }}>{s.last_error_message}</div>}
                      </td>
                      <td>{s.category}</td>
                      <td>
                        <span className={`badge ${s.last_status.includes("fail") || s.last_status.includes("unavail") || s.last_status.includes("unsupp") ? "err" : "ok"}`}>
                          {s.last_status}
                        </span>
                      </td>
                      <td>{s.detected_notices_count}</td>
                      <td>{s.is_catalog_verified ? "Verified" : "Unverified"}</td>
                      <td style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        <button className="btn secondary" onClick={() => checkSourceNow(s)}>Check</button>
                        <button className={`btn ${s.is_enabled ? "danger" : "teal"}`} onClick={() => toggleSource(s)}>
                          {s.is_enabled ? "Disable" : "Enable"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "jobs" && (
          <div className="card table-scroll">
            <h3 style={{ marginTop: 0 }}>Recent Monitoring Jobs</h3>
            <table>
              <thead><tr><th>Trigger</th><th>Status</th><th>Result</th><th>Attempts</th><th>Scheduled</th><th>Error</th></tr></thead>
              <tbody>
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td>{j.trigger_type}</td>
                    <td><span className={`badge ${j.status === "failed" ? "err" : j.status === "completed" ? "ok" : "warn"}`}>{j.status}</span></td>
                    <td>{j.result_state || "-"}</td>
                    <td>{j.attempt_count}</td>
                    <td>{new Date(j.scheduled_for).toLocaleString()}</td>
                    <td style={{ color: "#b42318" }}>{j.error_message || "-"}</td>
                  </tr>
                ))}
                {jobs.length === 0 && <tr><td colSpan={6} className="muted">No monitoring jobs recorded yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}

        {tab === "feedback" && (
          <div className="card table-scroll">
            <h3 style={{ marginTop: 0 }}>Error Reports & Summary Corrections</h3>
            <table>
              <thead><tr><th>Type</th><th>Subject</th><th>Message</th><th>Status</th><th>Action</th></tr></thead>
              <tbody>
                {feedback.map((f) => (
                  <tr key={f.id}>
                    <td>{f.report_type}</td>
                    <td><strong>{f.subject}</strong></td>
                    <td>{f.message}</td>
                    <td><span className={`badge ${f.status === "resolved" ? "ok" : "warn"}`}>{f.status}</span></td>
                    <td>
                      {f.status !== "resolved" && (
                        <button className="btn teal" onClick={() => resolveFeedback(f.id, "resolved")}>Resolve</button>
                      )}
                    </td>
                  </tr>
                ))}
                {feedback.length === 0 && <tr><td colSpan={5} className="muted">No reports submitted yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}

        {tab === "announcements" && (
          <div className="card">
            <h3 style={{ marginTop: 0 }}>Publish Service Announcement</h3>
            <form onSubmit={publishAnnouncement} style={{ display: "grid", gap: 12, maxWidth: 640 }}>
              <input required placeholder="Announcement title" value={annTitle} onChange={(e) => setAnnTitle(e.target.value)} />
              <textarea required rows={3} placeholder="Details shown on public status page" value={annBody} onChange={(e) => setAnnBody(e.target.value)} />
              <select value={annSev} onChange={(e) => setAnnSev(e.target.value)}>
                <option value="info">Info</option>
                <option value="warning">Warning</option>
                <option value="outage">Outage</option>
              </select>
              <button className="btn" type="submit">Publish Announcement</button>
            </form>
          </div>
        )}

        {tab === "audit" && (
          <div className="card table-scroll">
            <h3 style={{ marginTop: 0 }}>Admin Audit Log</h3>
            <table>
              <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Entity</th><th>ID</th></tr></thead>
              <tbody>
                {audit.map((a) => (
                  <tr key={a.id}>
                    <td>{new Date(a.created_at).toLocaleString()}</td>
                    <td>{a.actor}</td>
                    <td><strong>{a.action}</strong></td>
                    <td>{a.entity_type}</td>
                    <td className="muted">{a.entity_id || "-"}</td>
                  </tr>
                ))}
                {audit.length === 0 && <tr><td colSpan={5} className="muted">No audit events recorded yet.</td></tr>}
              </tbody>
            </table>
          </div>
        )}
      </main>
    </div>
  );
}

function Kpi({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="card">
      <div className="kpi-label">{label}</div>
      <div className="kpi-value">{value}</div>
    </div>
  );
}
