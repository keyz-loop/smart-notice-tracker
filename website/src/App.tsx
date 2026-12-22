import React, { useEffect, useState } from "react";
import {
  Bell,
  CheckCircle2,
  Download,
  FileText,
  Globe,
  Mic,
  ShieldCheck,
  Volume2,
} from "lucide-react";

const API_BASE =
  (import.meta.env.VITE_API_BASE_URL as string | undefined) || "http://localhost:8000/api/v1";
const DOWNLOAD_URL = (import.meta.env.VITE_ANDROID_APK_URL as string | undefined) || "";

interface SourceItem {
  id: string;
  name: string;
  url: string;
  category: string;
  state: string | null;
}

interface StatusInfo {
  status: string;
  verified_sources: number;
  notices_indexed: number;
  announcements: { id: string; title: string; body: string; severity: string }[];
}

const FALLBACK_VERIFIED_SOURCES: SourceItem[] = [
  { id: "1", name: "Reserve Bank of India (RBI) Notifications RSS", url: "https://rbi.org.in/notifications_rss.xml", category: "banking_recruitment", state: null },
  { id: "2", name: "Staff Selection Commission (SSC)", url: "https://ssc.gov.in/", category: "ssc_examinations", state: null },
  { id: "3", name: "Indian Railways Official Portal", url: "https://indianrailways.gov.in/", category: "railway_recruitment", state: null },
  { id: "4", name: "Bihar Public Service Commission (BPSC)", url: "https://bpsc.bihar.gov.in/", category: "state_government_recruitment", state: "Bihar" },
  { id: "5", name: "UPPSC Uttar Pradesh", url: "https://uppsc.up.nic.in/", category: "state_government_recruitment", state: "Uttar Pradesh" },
  { id: "6", name: "National Testing Agency (NTA)", url: "https://nta.ac.in/", category: "examination_schedules", state: null },
  { id: "7", name: "National Scholarship Portal (NSP)", url: "https://scholarships.gov.in/", category: "scholarships", state: null },
  { id: "8", name: "University of Delhi (DU)", url: "https://www.du.ac.in/", category: "college_notices", state: "Delhi" },
  { id: "9", name: "IGNOU Official Portal", url: "https://www.ignou.ac.in/", category: "university_results", state: "Delhi" },
  { id: "10", name: "ISRO Careers & Recruitment", url: "https://www.isro.gov.in/Careers.html", category: "government_jobs", state: null },
  { id: "11", name: "National Career Service (NCS)", url: "https://ncs.gov.in/", category: "internships", state: null },
  { id: "12", name: "myScheme Portal", url: "https://www.myscheme.gov.in/", category: "government_schemes", state: null },
  { id: "13", name: "eProcure Public Tenders", url: "https://eprocure.gov.in/", category: "public_tenders", state: null },
];

export default function App() {
  const [sources, setSources] = useState<SourceItem[]>(FALLBACK_VERIFIED_SOURCES);
  const [status, setStatus] = useState<StatusInfo | null>(null);
  const [sharedTracker, setSharedTracker] = useState<Record<string, unknown> | null>(null);
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState("");
  const [fbState, setFbState] = useState<string | null>(null);

  useEffect(() => {
    fetch(`${API_BASE}/sources/catalog`)
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        if (j?.data && Array.isArray(j.data) && j.data.length > 0) setSources(j.data);
      })
      .catch(() => {});

    fetch(`${API_BASE}/status`)
      .then((r) => (r.ok ? r.json() : null))
      .then((j) => {
        if (j?.data) setStatus(j.data);
      })
      .catch(() => {});

    // Handle /share/<code> landing links
    const match = window.location.pathname.match(/^\/share\/([A-Za-z0-9]+)$/);
    if (match) {
      fetch(`${API_BASE}/trackers/shared/${match[1]}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((j) => {
          if (j?.data) setSharedTracker(j.data);
        })
        .catch(() => {});
    }
  }, []);

  const submitFeedback = async (e: React.FormEvent) => {
    e.preventDefault();
    setFbState("Sending...");
    try {
      const resp = await fetch(`${API_BASE}/feedback`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          report_type: "general_feedback",
          subject,
          message,
          contact_email: email || null,
        }),
      });
      if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
      setSubject("");
      setMessage("");
      setEmail("");
      setFbState("Thank you! Your message has been received.");
    } catch {
      setFbState("Could not reach the backend API right now. Please configure VITE_API_BASE_URL or try again later.");
    }
  };

  return (
    <div>
      <header className="nav">
        <div className="container nav-inner">
          <a href="#top" className="brand">
            <svg width="32" height="32" viewBox="0 0 120 120" aria-hidden="true">
              <rect x="0" y="0" width="120" height="120" rx="28" fill="#0D3B66" />
              <path d="M 32 30 A 42 42 0 1 1 28 84" fill="none" stroke="#0F9D9A" strokeWidth="9" strokeLinecap="round" />
              <rect x="36" y="30" width="48" height="60" rx="8" fill="#FFFFFF" />
              <circle cx="82" cy="32" r="14" fill="#F59E0B" stroke="#FFFFFF" strokeWidth="4" />
            </svg>
            <span>Smart Notice Tracker</span>
          </a>
          <nav className="nav-links">
            <a href="#features">Features</a>
            <a href="#how">How it Works</a>
            <a href="#sources">Sources</a>
            <a href="#download">Download</a>
            <a href="#faq">FAQ</a>
            <a href="#privacy">Privacy</a>
            <a href="#status">Status</a>
            <a href="#support">Support</a>
          </nav>
        </div>
      </header>

      <main id="top">
        {sharedTracker && (
          <div className="container" style={{ marginTop: 20 }}>
            <div className="card" style={{ borderColor: "#0f9d9a" }}>
              <h3 style={{ marginTop: 0 }}>Shared Tracker Configuration</h3>
              <p>
                <strong>{String(sharedTracker.name)}</strong> — {String(sharedTracker.source_url)}
              </p>
              <a
                className="btn btn-teal"
                href={`smartnoticetracker://share/${String(sharedTracker.share_code)}`}
              >
                Open in Smart Notice Tracker App
              </a>
            </div>
          </div>
        )}

        <section className="hero">
          <div className="container">
            <div className="pill" style={{ background: "rgba(255,255,255,.15)", color: "#fff", marginBottom: 18 }}>
              No login required • हिंदी • English • भोजपुरी
            </div>
            <h1>Never miss an important notice. Understand it in your own language. Know what to do next.</h1>
            <p className="lead">
              A simple, accessible public notice monitoring assistant for students, job aspirants,
              parents, farmers, senior citizens, and business owners. Our server watches public
              websites even when your phone app is closed.
            </p>
            <div className="cta-row">
              <a className="btn btn-teal" href="#download">
                <Download size={18} /> Get Android App
              </a>
              <a className="btn btn-outline-light" href="#sources">
                View Verified Sources ({sources.length})
              </a>
            </div>
          </div>
        </section>

        <section id="features">
          <div className="container">
            <h2>Built for Ordinary Citizens</h2>
            <p className="muted">Zero technical jargon. Designed with large buttons, spoken instructions, and honest verification.</p>
            <div className="grid-3" style={{ marginTop: 20 }}>
              <Feature icon={<Mic color="#0f9d9a" />} title="Voice-based Tracking" text="Just speak in Hindi, English, or Bhojpuri — for example, 'मुझे बिहार में रेलवे की नई भर्ती की जानकारी चाहिए।'" />
              <Feature icon={<Bell color="#0d3b66" />} title="Background Monitoring" text="Shared server workers check public pages every 2 hours without draining battery or duplicating requests." />
              <Feature icon={<FileText color="#b4690e" />} title="PDF & Deadline Intelligence" text="Detects new notices, linked PDFs, and changed deadlines — and shows exact extensions like 'extended by 10 days'." />
              <Feature icon={<Volume2 color="#1e7e4e" />} title="Listen & Understand" text="Every key screen includes a 'सुनकर समझें' speaker button so users with limited reading ability can listen aloud." />
              <Feature icon={<ShieldCheck color="#0d3b66" />} title="No Mandatory Login" text="Start immediately without name, email, phone number, or password. Optional recovery code protects your trackers." />
              <Feature icon={<Globe color="#0f9d9a" />} title="Offline & Low-data Ready" text="Read saved notices and cached summaries offline, and restrict PDF downloads to Wi-Fi." />
            </div>
          </div>
        </section>

        <section id="how" style={{ background: "#fff", borderTop: "1px solid var(--border)", borderBottom: "1px solid var(--border)" }}>
          <div className="container">
            <h2>How It Works</h2>
            <div className="grid-3" style={{ marginTop: 20 }}>
              <div className="phone-frame">
                <strong>Step 1 — Choose</strong>
                <p className="muted">Select हिंदी, English, or भोजपुरी. Speak what you want, paste a public link, or pick a verified portal.</p>
                <div className="card" style={{ marginTop: 14 }}>
                  <div style={{ fontWeight: 700, color: "#0d3b66" }}>बोलकर ट्रैकर बनाएं</div>
                  <div className="muted">BPSC, SSC, Railways, Scholarships</div>
                </div>
              </div>
              <div className="phone-frame">
                <strong>Step 2 — Server Monitors</strong>
                <p className="muted">First check sets a clean baseline so old notices never spam you. Failed checks are reported honestly.</p>
                <div className="card" style={{ marginTop: 14 }}>
                  <span className="pill">चालू है • Checking every 2h</span>
                </div>
              </div>
              <div className="phone-frame">
                <strong>Step 3 — Alert & Action</strong>
                <p className="muted">Get a push or in-app alert with a simple summary, important dates, required documents, and official link.</p>
                <div className="card" style={{ marginTop: 14 }}>
                  <div style={{ fontWeight: 700 }}>नई सूचना मिली</div>
                  <div className="muted">Deadline extended by 10 days</div>
                </div>
              </div>
            </div>
            <p className="muted" style={{ marginTop: 12 }}>
              Note: Visual screen previews above illustrate the actual Flutter app UI layout. Real APK screenshots should be attached after compiling the Android release via CI or local Flutter SDK.
            </p>
          </div>
        </section>

        <section id="sources">
          <div className="container">
            <h2>Verified Public Sources</h2>
            <p className="muted">Only portals verified via live HTTP checks are listed publicly. Blocked or unverified sites are excluded.</p>
            <div className="grid-2" style={{ marginTop: 18 }}>
              {sources.map((s) => (
                <div className="card" key={s.id}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 8 }}>
                    <strong>{s.name}</strong>
                    <span className="pill"><CheckCircle2 size={14} /> Verified</span>
                  </div>
                  <div className="muted" style={{ marginTop: 6 }}>
                    <a href={s.url} target="_blank" rel="noreferrer">{s.url}</a>
                    {s.state ? ` • ${s.state}` : ""}
                  </div>
                </div>
              ))}
            </div>
            <div className="disclaimer">
              <strong>Important Disclaimer:</strong> Smart Notice Tracker is an independent public utility application. It is{" "}
              <strong>not affiliated with, authorized by, or endorsed by any government agency or department</strong>. Always verify final eligibility, fees, and deadlines directly on the official source website linked in every notice.
            </div>
          </div>
        </section>

        <section id="download" style={{ background: "#fff", borderTop: "1px solid var(--border)", borderBottom: "1px solid var(--border)" }}>
          <div className="container">
            <h2>Download Android App</h2>
            <div className="card" style={{ maxWidth: 680 }}>
              <p style={{ marginTop: 0 }}>
                Android-first build with Material 3 accessibility, offline cache, TTS/STT, and push notifications.
              </p>
              {DOWNLOAD_URL ? (
                <a className="btn btn-blue" href={DOWNLOAD_URL}>
                  <Download size={18} /> Download Release APK
                </a>
              ) : (
                <p className="muted">
                  Configure <code>VITE_ANDROID_APK_URL</code> once your signed APK/AAB artifact is built via{" "}
                  <code>.github/workflows/flutter-android-ci.yml</code> or locally with <code>scripts/build_android.sh</code>.
                  Do not publish to Google Play without owner approval.
                </p>
              )}
            </div>
          </div>
        </section>

        <section id="status">
          <div className="container">
            <h2>Service Status</h2>
            <div className="card">
              {status ? (
                <>
                  <span className="pill">System: {status.status}</span>
                  <p className="muted" style={{ marginBottom: 0 }}>
                    Verified sources: {status.verified_sources} • Indexed notices: {status.notices_indexed}
                  </p>
                  {status.announcements.map((a) => (
                    <div className="disclaimer" key={a.id}>
                      <strong>{a.title}:</strong> {a.body}
                    </div>
                  ))}
                </>
              ) : (
                <p className="muted" style={{ margin: 0 }}>
                  Live status connects to <code>{API_BASE}/status</code> when the backend API is running.
                </p>
              )}
            </div>
          </div>
        </section>

        <section id="faq">
          <div className="container">
            <h2>Frequently Asked Questions</h2>
            <div className="grid-2" style={{ marginTop: 14 }}>
              <div className="card"><strong>Do I need an account or phone number?</strong><p className="muted">No. The app generates an anonymous installation identity. Optionally save a recovery code if you switch phones.</p></div>
              <div className="card"><strong>Does monitoring work when the app is closed?</strong><p className="muted">Yes. Monitoring runs on the backend worker every 2 hours by default and shares checks across users tracking the same source.</p></div>
              <div className="card"><strong>What if a website is down or blocks bots?</strong><p className="muted">We never falsely say 'No new notices'. The tracker clearly reports 'वेबसाइट चेक नहीं हो सकी' or 'दोबारा कोशिश होगी'.</p></div>
              <div className="card"><strong>Can AI guarantee my eligibility?</strong><p className="muted">No. Summaries and matching are helpful guides grounded in extracted text. Always confirm final details on the official notice.</p></div>
            </div>
          </div>
        </section>

        <section id="privacy" style={{ background: "#fff", borderTop: "1px solid var(--border)", borderBottom: "1px solid var(--border)" }}>
          <div className="container grid-2">
            <div>
              <h2>Privacy Summary</h2>
              <p className="muted">We do not require login, phone numbers, Aadhaar, or sensitive identity documents. Trackers and preferences are linked only to an anonymous installation token, and you can delete all your data permanently from Settings at any time.</p>
            </div>
            <div>
              <h2>Terms of Use</h2>
              <p className="muted">Smart Notice Tracker provides informational monitoring of publicly accessible websites. We do not guarantee uninterrupted access to third-party sites or accuracy of OCR/AI-generated summaries. Users must verify critical dates and fees on official portals.</p>
            </div>
          </div>
        </section>

        <section id="support">
          <div className="container">
            <h2>Support & Feedback</h2>
            <form onSubmit={submitFeedback} className="card" style={{ maxWidth: 640, display: "grid", gap: 12 }}>
              <input required placeholder="Subject" value={subject} onChange={(e) => setSubject(e.target.value)} />
              <textarea required rows={4} placeholder="Report a broken source, incorrect summary, or share feedback..." value={message} onChange={(e) => setMessage(e.target.value)} />
              <input type="email" placeholder="Contact email (optional)" value={email} onChange={(e) => setEmail(e.target.value)} />
              <button className="btn btn-blue" type="submit">Send Feedback</button>
              {fbState && <div className="muted"><strong>{fbState}</strong></div>}
            </form>
          </div>
        </section>
      </main>

      <footer>
        <div className="container" style={{ display: "flex", justifyContent: "space-between", gap: 16, flexWrap: "wrap" }}>
          <div>© {new Date().getFullYear()} Smart Notice Tracker — Independent Public Utility</div>
          <div>
            <a href="#privacy">Privacy</a> • <a href="#status">Status</a> • <a href="#support">Support</a>
          </div>
        </div>
      </footer>
    </div>
  );
}

function Feature({ icon, title, text }: { icon: React.ReactNode; title: string; text: string }) {
  return (
    <div className="card">
      <div style={{ marginBottom: 10 }}>{icon}</div>
      <h3 style={{ margin: "0 0 6px", fontSize: "1.1rem" }}>{title}</h3>
      <p className="muted" style={{ margin: 0 }}>{text}</p>
    </div>
  );
}
