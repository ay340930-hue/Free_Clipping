
import { useEffect, useMemo, useState } from "react";

import {
  Scissors,
  Sparkles,
  Link2,
  WandSparkles,
  Captions,
  Smartphone,
  Download,
  Play,
  Clock3,
  CheckCircle2,
  AlertCircle,
  LoaderCircle,
  Youtube,
  ArrowUpRight,
  Zap,
  ShieldCheck,
  Clapperboard,
  Trash2,
  History,
  RefreshCw,
  ExternalLink,
  Upload,
  Film,
  ShieldAlert
} from "lucide-react";

import { useAuth } from "./AuthContext";
import AuthPage from "./AuthPage";
import Pricing from "./Pricing";
import LegalPages from "./LegalPages";
import PublicHome from "./PublicHome";
import TurnstileWidget from "./TurnstileWidget";
import { API_BASE, buildApiUrl } from "./config";

const TURNSTILE_SITE_KEY = (
  import.meta.env.VITE_TURNSTILE_SITE_KEY || ""
).trim();

// ==========================================
// HELPER FUNCTIONS
// ==========================================

function getClipUrl(path) {
  return buildApiUrl(path);
}

function formatTime(value) {
  if (typeof value === "string") return value;

  if (typeof value !== "number" || !Number.isFinite(value)) {
    return "—";
  }

  const mins = Math.floor(value / 60);
  const secs = Math.floor(value % 60);

  return `${mins}:${String(secs).padStart(2, "0")}`;
}

function formatDate(value) {
  if (!value) return "Date unavailable";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "Date unavailable";
  }

  return date.toLocaleString();
}

function formatFileSize(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return "";
  const mb = bytes / (1024 * 1024);
  return mb >= 1 ? `${mb.toFixed(1)} MB` : `${Math.round(bytes / 1024)} KB`;
}

function isValidYouTubeUrl(value) {
  try {
    const url = new URL(value);

    return [
      "youtube.com",
      "www.youtube.com",
      "m.youtube.com",
      "youtu.be",
      "www.youtu.be"
    ].includes(url.hostname);

  } catch {
    return false;
  }
}


// ==========================================
// DASHBOARD COMPONENT
// ==========================================

function Dashboard() {

  const { user, logout } = useAuth();

  const [inputMode, setInputMode] = useState("url");
  const [videoUrl, setVideoUrl] = useState("");
  const [selectedFile, setSelectedFile] = useState(null);
  const [clipCount, setClipCount] = useState("3");
  const [aspectRatio, setAspectRatio] = useState("9:16");
  const [captions, setCaptions] = useState(true);

  const [status, setStatus] = useState("idle");
  const [error, setError] = useState("");

  // Cloudflare Turnstile human verification
  const [turnstileToken, setTurnstileToken] = useState("");
  const [turnstileState, setTurnstileState] = useState("required");
  const [turnstileDetail, setTurnstileDetail] = useState("");
  const [turnstileResetNonce, setTurnstileResetNonce] = useState(0);

  const [clips, setClips] = useState([]);
  const [source, setSource] = useState(null);

  const [logoutLoading, setLogoutLoading] = useState(false);
  const [showPricing, setShowPricing] = useState(false);

  // Usage dashboard
  const [usage, setUsage] = useState(null);
  const [usageLoading, setUsageLoading] = useState(true);
  const [usageError, setUsageError] = useState("");

  // My Clips
  const [myClips, setMyClips] = useState([]);
  const [myClipsLoading, setMyClipsLoading] = useState(true);
  const [myClipsError, setMyClipsError] = useState("");
  const [deletingClipId, setDeletingClipId] = useState(null);

  // Owner-only security monitoring
  const isOwner = user?.role === "owner";
  const [securityData, setSecurityData] = useState(null);
  const [securityLoading, setSecurityLoading] = useState(false);
  const [securityError, setSecurityError] = useState("");


  // ==========================================
  // LOAD USAGE
  // ==========================================

  async function loadUsage() {

    setUsageLoading(true);
    setUsageError("");

    try {

      const response = await fetch(`${API_BASE}/api/usage`, {
        method: "GET",
        credentials: "include"
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok || !data.success || !data.usage) {
        throw new Error(
          data.detail || data.message || "Unable to load usage information."
        );
      }

      setUsage(data.usage);

    } catch (err) {

      console.error("Usage loading error:", err);

      setUsageError(
        err.message?.includes("Failed to fetch")
          ? `Cannot reach backend at ${API_BASE || window.location.origin}.`
          : err.message || "Unable to load usage information."
      );

    } finally {

      setUsageLoading(false);

    }
  }


  // ==========================================
  // LOAD MY CLIPS
  // ==========================================

  async function loadMyClips() {

    setMyClipsLoading(true);
    setMyClipsError("");

    try {

      const response = await fetch(
        `${API_BASE}/api/clips/history`,
        {
          method: "GET",
          credentials: "include"
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok || !data.success) {
        throw new Error(
          data.detail || data.message || "Unable to load your clips."
        );
      }

      setMyClips(
        Array.isArray(data.clips) ? data.clips : []
      );

    } catch (err) {

      console.error("My Clips loading error:", err);

      setMyClipsError(
        err.message?.includes("Failed to fetch")
          ? `Cannot reach backend at ${API_BASE || window.location.origin}.`
          : err.message || "Unable to load your clips."
      );

    } finally {

      setMyClipsLoading(false);

    }
  }


  useEffect(() => {
    loadUsage();
    loadMyClips();

    const handleSubscriptionUpdated = () => {
      loadUsage();
    };
    window.addEventListener("freeclipping:subscription-updated", handleSubscriptionUpdated);
    return () => {
      window.removeEventListener("freeclipping:subscription-updated", handleSubscriptionUpdated);
    };
  }, []);

  async function loadSecurityOverview() {
    if (!isOwner) return;

    setSecurityLoading(true);
    setSecurityError("");

    try {
      const response = await fetch(`${API_BASE}/api/security/overview`, {
        method: "GET",
        credentials: "include"
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok || !data.success || !data.security) {
        throw new Error(
          data.detail || data.message || "Unable to load security overview."
        );
      }

      setSecurityData(data.security);
    } catch (err) {
      console.error("Security overview loading error:", err);

      setSecurityError(
        err.message?.includes("Failed to fetch")
          ? `Cannot reach backend at ${API_BASE || window.location.origin}.`
          : err.message || "Unable to load security overview."
      );
    } finally {
      setSecurityLoading(false);
    }
  }

  useEffect(() => {
    if (isOwner) {
      loadSecurityOverview();
    } else {
      setSecurityData(null);
      setSecurityError("");
    }
  }, [isOwner]);


  // Validate YouTube URL
  const validUrl = useMemo(
    () => isValidYouTubeUrl(videoUrl.trim()),
    [videoUrl]
  );


  // ==========================================
  // LOGOUT
  // ==========================================

  async function handleLogout() {

    setLogoutLoading(true);

    try {

      await logout();

    } catch (err) {

      console.error("Logout error:", err);

      setError(
        "Unable to logout. Please check your backend connection."
      );

    } finally {

      setLogoutLoading(false);

    }
  }


  // ==========================================
  // DELETE CLIP
  // ==========================================

  async function handleDeleteClip(clipId) {

    const confirmed = window.confirm(
      "Are you sure you want to permanently delete this clip?"
    );

    if (!confirmed) return;

    setDeletingClipId(clipId);
    setMyClipsError("");

    try {

      const response = await fetch(
        `${API_BASE}/api/clips/history/${encodeURIComponent(clipId)}`,
        {
          method: "DELETE",
          credentials: "include"
        }
      );

      const data = await response.json().catch(() => ({}));

      if (!response.ok || !data.success) {
        throw new Error(
          data.detail || data.message || "Unable to delete this clip."
        );
      }

      setMyClips(previous =>
        previous.filter(clip => clip.id !== clipId)
      );

    } catch (err) {

      console.error("Delete clip error:", err);

      setMyClipsError(
        err.message || "Unable to delete this clip."
      );

    } finally {

      setDeletingClipId(null);

    }
  }


  // ==========================================
  // GENERATE VIDEO CLIPS
  // ==========================================

  async function handleGenerate(event) {

    event.preventDefault();

    if (status === "loading") {
      return;
    }

    setError("");
    setClips([]);
    setSource(null);

    if (inputMode === "url" && !validUrl) {
      setError("Please paste a valid YouTube video URL.");
      return;
    }

    if (inputMode === "upload" && !selectedFile) {
      setError("Please choose an MP4, MOV, MKV, or WEBM video file.");
      return;
    }

    if (!TURNSTILE_SITE_KEY) {
      setError("Human verification is temporarily unavailable. Please try again later.");
      return;
    }

    if (turnstileState !== "verified" || !turnstileToken) {
      setError(
        turnstileState === "expired"
          ? "Verification expired. Please verify again."
          : "Please complete human verification before generating clips."
      );
      return;
    }

    const activeTurnstileToken = turnstileToken;
    setTurnstileToken("");
    setStatus("loading");

    try {

      let response;

      if (inputMode === "upload") {
        const formData = new FormData();
        formData.append("file", selectedFile);
        formData.append("clipCount", String(Number(clipCount)));
        formData.append("aspectRatio", aspectRatio);
        formData.append("captions", String(captions));
        formData.append("turnstileToken", activeTurnstileToken);

        response = await fetch(
          `${API_BASE}/api/clips/generate-upload`,
          {
            method: "POST",
            credentials: "include",
            body: formData
          }
        );
      } else {
        response = await fetch(
          `${API_BASE}/api/clips/generate`,
          {
            method: "POST",
            credentials: "include",
            headers: {
              "Content-Type": "application/json"
            },
            body: JSON.stringify({
              url: videoUrl.trim(),
              clipCount: Number(clipCount),
              aspectRatio,
              captions,
              turnstileToken: activeTurnstileToken
            })
          }
        );
      }

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        throw new Error(
          data.detail ||
          data.message ||
          data.error ||
          `Request failed (${response.status}).`
        );
      }

      const returnedClips = Array.isArray(data)
        ? data
        : data.clips;

      if (!Array.isArray(returnedClips)) {
        throw new Error(
          "Backend response does not contain a clips array."
        );
      }

      if (returnedClips.length === 0) {
        throw new Error(
          "No clips were returned by the backend."
        );
      }

      setClips(returnedClips);
      setSource(data.source || null);
      setStatus("success");

      await Promise.all([
        loadUsage(),
        loadMyClips()
      ]);

    } catch (err) {

      console.error("Generation error:", err);

      setError(
        err.message?.includes("Failed to fetch")
          ? `Cannot reach backend at ${API_BASE || window.location.origin}. Start your backend and check your API URL.`
          : err.message || "Something went wrong."
      );

      setStatus("error");

    } finally {

      // Enforce one-time Turnstile token use by clearing & resetting after every attempt.
      setTurnstileToken("");
      setTurnstileResetNonce(count => count + 1);

    }
  }


  // ==========================================
  // PRICING PAGE
  // ==========================================

  if (showPricing) {
    return <Pricing onBack={() => setShowPricing(false)} />;
  }


  // ==========================================
  // DASHBOARD UI
  // ==========================================

  return (

    <div className="app-shell">

      <div className="ambient ambient-one" />
      <div className="ambient ambient-two" />

      {/* NAVBAR */}

      <header className="topbar">

        <a className="brand" href="#">

          <span className="brand-mark">
            <Scissors size={19} strokeWidth={2.5} />
          </span>

          <span>
            free<span className="brand-accent">clipping</span>
          </span>

        </a>

        <nav className="nav-links">

          <button
            type="button"
            onClick={() => setShowPricing(true)}
          >
            Pricing
          </button>

          <a href="#my-clips">
            <History size={14} />
            My Clips
          </a>

          <a href="#how-it-works">
            How it works
          </a>

          <a
            href="https://github.com/ay340930-hue/Free_Clipping"
            target="_blank"
            rel="noreferrer"
          >
            GitHub <ArrowUpRight size={14} />
          </a>

        </nav>

        <div className="account-menu">

          <span>
            Hi, {user?.name || "Creator"}
          </span>

          <button
            type="button"
            onClick={handleLogout}
            disabled={logoutLoading}
          >
            {logoutLoading ? "Logging out..." : "Logout"}
          </button>

        </div>

      </header>


      <main>

        {/* HERO */}

        <section className="hero">

          <div className="eyebrow">
            <span className="pulse-dot" />
            YOUR VIDEO. YOUR NEXT VIRAL MOMENT.
          </div>

          <h1>
            Long videos.
            <br />
            <span>Short-form magic.</span>
          </h1>

          <p className="hero-copy">
            Turn a video into scroll-stopping clips for Shorts,
            Reels and TikTok. Add captions, choose your format,
            and let your clipping workflow do the heavy lifting.
          </p>

          <div className="hero-pills">

            <span>
              <Sparkles size={14} />
              Smart clip workflow
            </span>

            <span>
              <Captions size={14} />
              Caption-ready
            </span>

            <span>
              <Smartphone size={14} />
              Vertical formats
            </span>

          </div>

        </section>


        {/* USAGE DASHBOARD */}

        <section className="usage-section" aria-label="Clip usage">

          <div className="usage-heading">

            <div>
              <div className="section-kicker">YOUR ACCOUNT</div>
              <h2>Usage overview</h2>
              <p>Track your generated clips and plan allowance.</p>
            </div>

            <button
              type="button"
              className="usage-refresh"
              onClick={loadUsage}
              disabled={usageLoading}
            >
              {usageLoading ? "Refreshing..." : "Refresh usage"}
            </button>

          </div>

          {usageError && (
            <div className="message error-message" role="alert">
              <AlertCircle size={17} />
              {usageError}
            </div>
          )}

          {usageLoading && !usage && (
            <div className="usage-loading">
              Loading your usage...
            </div>
          )}

          {usage && (

            <>

              <div className="usage-grid">

                <article className="usage-card">

                  <span className="usage-card-label">
                    CURRENT PLAN
                  </span>

                  <strong className="usage-card-value">
                    {usage.plan_name || "Free"}
                  </strong>

                  <span className={`usage-status ${
                    usage.subscription_active ? "active" : "inactive"
                  }`}>
                    {usage.subscription_active ? "Active" : "Inactive"}
                  </span>

                </article>

                <article className="usage-card">

                  <span className="usage-card-label">
                    TOTAL CLIPS CREATED
                  </span>

                  <strong className="usage-card-value">
                    {Number(
                      usage.total_clips_generated || 0
                    ).toLocaleString()}
                  </strong>

                  <span className="usage-card-note">
                    All-time successful clips
                  </span>

                </article>

                <article className="usage-card">

                  <span className="usage-card-label">
                    PLAN USAGE
                  </span>

                  <strong className="usage-card-value">
                    {usage.unlimited
                      ? "Unlimited"
                      : `${usage.clips_used || 0} / ${usage.clips_limit ?? 0}`}
                  </strong>

                  <span className="usage-card-note">
                    {usage.unlimited
                      ? "No monthly clip limit"
                      : `${usage.clips_remaining ?? 0} clips remaining`}
                  </span>

                </article>

              </div>

              {!usage.unlimited && (

                <div className="usage-progress-wrap">

                  <div className="usage-progress-label">
                    <span>Plan allowance used</span>
                    <strong>
                      {Math.round(usage.usage_percentage || 0)}%
                    </strong>
                  </div>

                  <div
                    className="usage-progress-track"
                    role="progressbar"
                    aria-valuenow={Math.min(
                      100,
                      Math.max(0, Number(usage.usage_percentage || 0))
                    )}
                    aria-valuemin="0"
                    aria-valuemax="100"
                    aria-label="Plan allowance used"
                  >

                    <div
                      className="usage-progress-fill"
                      style={{
                        width: `${Math.min(
                          100,
                          Math.max(0, Number(usage.usage_percentage || 0))
                        )}%`
                      }}
                    />

                  </div>

                </div>

              )}

              {usage.unlimited && (

                <p className="usage-unlimited-note">
                  <ShieldCheck size={15} />
                  Owner account — unlimited clip generation enabled.
                </p>

              )}

            </>

          )}

        </section>


        {/* OWNER SECURITY MONITORING */}

        {isOwner && (
          <section className="security-section" aria-label="Owner security monitoring">

            <div className="usage-heading">

              <div>
                <div className="section-kicker">OWNER SECURITY</div>
                <h2>
                  <ShieldAlert size={22} style={{ verticalAlign: "middle", marginRight: 8 }} />
                  Security monitoring
                </h2>
                <p>IP-based rate limits, suspicious activity events, and recent auth signals.</p>
              </div>

              <button
                type="button"
                className="usage-refresh"
                onClick={loadSecurityOverview}
                disabled={securityLoading}
              >
                {securityLoading ? "Refreshing..." : "Refresh security"}
              </button>

            </div>

            {securityError && (
              <div className="message error-message" role="alert">
                <AlertCircle size={17} />
                {securityError}
              </div>
            )}

            {securityLoading && !securityData && (
              <div className="usage-loading">
                Loading security activity...
              </div>
            )}

            {securityData && (
              <>
                <div className="usage-grid">

                  <article className="usage-card">
                    <span className="usage-card-label">
                      TOTAL REGISTRATION ATTEMPTS
                    </span>
                    <strong className="usage-card-value">
                      {Number(securityData.total_registration_attempts || 0).toLocaleString()}
                    </strong>
                    <span className="usage-card-note">
                      Limit: 3 attempts / 15 min per IP
                    </span>
                  </article>

                  <article className="usage-card">
                    <span className="usage-card-label">
                      FAILED LOGIN ATTEMPTS
                    </span>
                    <strong className="usage-card-value">
                      {Number(securityData.failed_login_attempts || 0).toLocaleString()}
                    </strong>
                    <span className="usage-card-note">
                      Limit: 5 failures / 15 min per IP
                    </span>
                  </article>

                  <article className="usage-card">
                    <span className="usage-card-label">
                      SUSPICIOUS ACTIVITY EVENTS
                    </span>
                    <strong className="usage-card-value">
                      {Number(securityData.suspicious_events_count || 0).toLocaleString()}
                    </strong>
                    <span className="usage-card-note">
                      {(securityData.suspicious_ips || []).length} verified IP
                      {(securityData.suspicious_ips || []).length !== 1 ? "s" : ""} with events
                    </span>
                  </article>

                  <article className="usage-card">
                    <span className="usage-card-label">
                      MISSING / INVALID PROXY HEADERS
                    </span>
                    <strong className="usage-card-value">
                      {Number(securityData.missing_cf_connecting_ip_count || 0).toLocaleString()}
                    </strong>
                    <span className="usage-card-note">
                      Unverified proxy requests (no valid CF-Connecting-IP)
                    </span>
                  </article>

                </div>

                <div className="security-panels">

                  <div className="security-panel">
                    <h3>Verified IPs with security events (risk signal only)</h3>

                    {(!securityData.suspicious_ips || securityData.suspicious_ips.length === 0) ? (
                      <p className="security-empty">No suspicious IPs recorded yet.</p>
                    ) : (
                      <div className="security-list">
                        {securityData.suspicious_ips.map((entry) => (
                          <div className="security-row" key={entry.ip}>
                            <div className="security-row-main">
                              <code className="security-ip">{entry.ip}</code>
                              <span className="security-meta">
                                {entry.event_count} event{entry.event_count !== 1 ? "s" : ""} •{" "}
                                {(entry.event_types || []).join(", ")}
                              </span>
                            </div>
                            <span className="security-time">
                              {formatDate(entry.last_seen)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  <div className="security-panel">
                    <h3>Recent security events</h3>

                    {(!securityData.recent_events || securityData.recent_events.length === 0) ? (
                      <p className="security-empty">No security events recorded yet.</p>
                    ) : (
                      <div className="security-list">
                        {securityData.recent_events.map((event) => (
                          <div className="security-row" key={event.id}>
                            <div className="security-row-main">
                              <div className="security-event-title">
                                <span className={`security-badge ${event.severity || "medium"}`}>
                                  {event.severity || "medium"}
                                </span>
                                <strong>{event.event_type}</strong>
                                <code className="security-ip">
                                  {event.ip === "unverified_proxy"
                                    ? "unverified_proxy (no CF-Connecting-IP)"
                                    : event.ip}
                                </code>
                              </div>
                              {event.details && Object.keys(event.details).length > 0 && (
                                <span className="security-meta">
                                  {Object.entries(event.details)
                                    .map(([key, val]) => `${key}: ${String(val)}`)
                                    .join(" • ")}
                                </span>
                              )}
                            </div>
                            <span className="security-time">
                              {formatDate(event.created_at)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                </div>
              </>
            )}

          </section>
        )}


        {/* MY CLIPS SECTION */}

        <section className="my-clips-section" id="my-clips">

          <div className="my-clips-heading">

            <div>

              <div className="section-kicker">
                YOUR LIBRARY
              </div>

              <h2>
                <History size={24} />
                My Clips
              </h2>

              <p>
                Watch, download and manage your previously generated clips.
              </p>

            </div>

            <button
              type="button"
              className="my-clips-refresh"
              onClick={loadMyClips}
              disabled={myClipsLoading}
            >

              <RefreshCw
                size={15}
                className={myClipsLoading ? "spin" : ""}
              />

              {myClipsLoading ? "Loading..." : "Refresh clips"}

            </button>

          </div>

          {myClipsError && (

            <div className="message error-message" role="alert">
              <AlertCircle size={17} />
              {myClipsError}
            </div>

          )}

          {myClipsLoading && (

            <div className="my-clips-empty">

              <LoaderCircle className="spin" size={28} />

              <p>Loading your saved clips...</p>

            </div>

          )}

          {!myClipsLoading && myClips.length === 0 && !myClipsError && (

            <div className="my-clips-empty">

              <div className="my-clips-empty-icon">
                <Clapperboard size={30} />
              </div>

              <h3>No clips saved yet</h3>

              <p>
                Generate your first clips and they will automatically
                appear here.
              </p>

              <a href="#creator">
                Generate clips <ArrowUpRight size={15} />
              </a>

            </div>

          )}

          {!myClipsLoading && myClips.length > 0 && (

            <>

              <div className="my-clips-count">
                {myClips.length} saved clip{myClips.length !== 1 ? "s" : ""}
              </div>

              <div className="clips-grid">

                {myClips.map((clip, index) => {

                  const videoUrl = getClipUrl(clip.videoUrl);
                  const downloadUrl = getClipUrl(clip.downloadUrl);

                  return (

                    <article
                      className="clip-card my-saved-clip-card"
                      key={clip.id}
                    >

                      <div className="clip-thumb">

                        <video
                          className="clip-video"
                          controls
                          playsInline
                          preload="metadata"
                          src={videoUrl}
                        >
                          Your browser does not support video playback.
                        </video>

                        <span className="clip-number">
                          SAVED {String(index + 1).padStart(2, "0")}
                        </span>

                        <span className="clip-duration">
                          <Clock3 size={12} />
                          {clip.duration || "—"}
                        </span>

                      </div>

                      <div className="clip-info">

                        <h3>
                          {clip.title || `Saved clip ${index + 1}`}
                        </h3>

                        <div className="my-clip-meta">

                          <span>
                            <Clock3 size={13} />
                            {formatDate(clip.created_at)}
                          </span>

                        </div>

                        {clip.source_url && (

                          <a
                            className="my-clip-source"
                            href={clip.source_url}
                            target="_blank"
                            rel="noreferrer"
                          >

                            <Youtube size={13} />
                            Original YouTube video
                            <ExternalLink size={12} />

                          </a>

                        )}

                        <div className="clip-actions">

                          <a
                            href={videoUrl}
                            target="_blank"
                            rel="noreferrer"
                          >

                            <Play size={14} />
                            Open video

                          </a>

                          <a
                            className="download-link"
                            href={downloadUrl}
                          >

                            <Download size={14} />
                            Download

                          </a>

                          <button
                            type="button"
                            className="my-clip-delete"
                            onClick={() => handleDeleteClip(clip.id)}
                            disabled={deletingClipId === clip.id}
                          >

                            {deletingClipId === clip.id ? (
                              <LoaderCircle className="spin" size={14} />
                            ) : (
                              <Trash2 size={14} />
                            )}

                            {deletingClipId === clip.id
                              ? "Deleting..."
                              : "Delete"}

                          </button>

                        </div>

                      </div>

                    </article>

                  );

                })}

              </div>

            </>

          )}

        </section>


        {/* CLIP GENERATOR */}

        <section className="creator-card" id="creator">

          <div className="card-heading">

            <div>

              <div className="section-kicker">
                CLIP GENERATOR
              </div>

              <h2>Start with a video</h2>

              <p>
                Paste a YouTube URL or upload an MP4 video to prepare your clips.
              </p>

            </div>

            <div className="youtube-badge">
              {inputMode === "upload" ? <Film size={20} /> : <Youtube size={20} />}
            </div>

          </div>

          <form onSubmit={handleGenerate}>

            <div className="source-mode-tabs" role="tablist" aria-label="Video source">

              <button
                type="button"
                role="tab"
                aria-selected={inputMode === "url"}
                className={`source-mode-tab ${inputMode === "url" ? "active" : ""}`}
                onClick={() => {
                  setInputMode("url");
                  setError("");
                }}
              >
                <Youtube size={15} />
                YouTube URL
              </button>

              <button
                type="button"
                role="tab"
                aria-selected={inputMode === "upload"}
                className={`source-mode-tab ${inputMode === "upload" ? "active" : ""}`}
                onClick={() => {
                  setInputMode("upload");
                  setError("");
                }}
              >
                <Upload size={15} />
                Upload Video
              </button>

            </div>

            {inputMode === "url" ? (
              <>
                <label className="field-label" htmlFor="video-url">
                  YouTube video URL
                </label>

                <div
                  className={`url-input-wrap ${
                    videoUrl && !validUrl ? "invalid" : ""
                  }`}
                >

                  <Link2 size={18} />

                  <input
                    id="video-url"
                    type="url"
                    placeholder="https://www.youtube.com/watch?v=..."
                    value={videoUrl}
                    onChange={(e) => setVideoUrl(e.target.value)}
                    autoComplete="url"
                    required
                  />

                  {validUrl && (
                    <CheckCircle2
                      className="valid-icon"
                      size={18}
                    />
                  )}

                </div>
              </>
            ) : (
              <>
                <label className="field-label" htmlFor="video-file">
                  Upload video file (MP4, MOV, MKV, WEBM)
                </label>

                <label
                  className={`upload-dropzone ${selectedFile ? "has-file" : ""}`}
                  htmlFor="video-file"
                >
                  <input
                    id="video-file"
                    type="file"
                    accept=".mp4,.mov,.mkv,.webm,video/mp4,video/quicktime,video/x-matroska,video/webm"
                    onChange={(e) => {
                      const file = e.target.files?.[0] || null;
                      setSelectedFile(file);
                      setError("");
                    }}
                  />

                  <Upload size={18} />

                  <div className="upload-dropzone-text">
                    {selectedFile ? (
                      <>
                        <strong>{selectedFile.name}</strong>
                        <small>{formatFileSize(selectedFile.size)} • Ready to clip</small>
                      </>
                    ) : (
                      <>
                        <strong>Choose a video file from your device</strong>
                        <small>MP4, MOV, MKV, or WEBM (up to 500 MB)</small>
                      </>
                    )}
                  </div>

                  {selectedFile && (
                    <CheckCircle2
                      className="valid-icon"
                      size={18}
                    />
                  )}
                </label>
              </>
            )}

            <div className="options-grid">

              <div>

                <label className="field-label" htmlFor="clip-count">
                  Number of clips
                </label>

                <select
                  id="clip-count"
                  value={clipCount}
                  onChange={(e) => setClipCount(e.target.value)}
                >

                  <option value="3">3 clips</option>
                  <option value="5">5 clips</option>
                  <option value="8">8 clips</option>
                  <option value="10">10 clips</option>

                </select>

              </div>

              <div>

                <label className="field-label" htmlFor="aspect-ratio">
                  Video format
                </label>

                <select
                  id="aspect-ratio"
                  value={aspectRatio}
                  onChange={(e) => setAspectRatio(e.target.value)}
                >

                  <option value="9:16">
                    9:16 — Shorts / Reels
                  </option>

                  <option value="1:1" disabled>
                    1:1 — Square (Coming soon)
                  </option>

                  <option value="16:9" disabled>
                    16:9 — Landscape (Coming soon)
                  </option>

                </select>

              </div>

            </div>

            <label className="toggle-row">

              <span className="toggle-copy">

                <Captions size={17} />

                <span>
                  <strong>Include captions</strong>
                  <small>
                    Render subtitles on generated clips
                  </small>
                </span>

              </span>

              <input
                type="checkbox"
                checked={captions}
                onChange={(e) => setCaptions(e.target.checked)}
              />

              <span className="toggle-ui" />

            </label>

            <TurnstileWidget
              siteKey={TURNSTILE_SITE_KEY}
              resetNonce={turnstileResetNonce}
              status={turnstileState}
              statusDetail={turnstileDetail}
              onTokenChange={setTurnstileToken}
              onStatusChange={(nextState, nextDetail) => {
                setTurnstileState(nextState);
                setTurnstileDetail(nextDetail || "");
              }}
            />

            {error && (

              <div className="message error-message">
                <AlertCircle size={17} />
                {error}
              </div>

            )}

            {status === "success" && (

              <div className="message success-message">
                <CheckCircle2 size={17} />
                Your clips are ready.
              </div>

            )}

            <button
              className="generate-button"
              type="submit"
              disabled={
                status === "loading" ||
                !TURNSTILE_SITE_KEY ||
                turnstileState !== "verified" ||
                !turnstileToken
              }
            >

              {status === "loading" ? (

                <>
                  <LoaderCircle className="spin" size={18} />
                  Generating clips...
                </>

              ) : (

                <>
                  <WandSparkles size={18} />
                  Generate my clips
                  <ArrowUpRight size={17} />
                </>

              )}

            </button>

            <p className="fine-print">

              <ShieldCheck size={13} />

              Only process videos you own or are authorized to use,
              and follow the source platform's terms.

            </p>

          </form>

        </section>


        {/* LOADING SECTION */}

        {status === "loading" && (

          <section className="loading-panel">

            <div className="loader-orbit">
              <Clapperboard size={25} />
            </div>

            <h3>Your clipping workflow is running</h3>

            <p>
              Transcription, clip selection, cropping and captions
              may take a little time.
            </p>

          </section>

        )}


        {/* NEWLY GENERATED CLIPS */}

        {status === "success" && clips.length > 0 && (

          <section className="results-section">

            <div className="results-heading">

              <div>

                <div className="section-kicker">
                  YOUR RESULTS
                </div>

                <h2>{clips.length} clips generated</h2>

              </div>

              <span className="ready-tag">
                <CheckCircle2 size={14} />
                Ready
              </span>

            </div>

            {source?.title && (
              <p className="source-title">
                Source: {source.title}
              </p>
            )}

            <div className="clips-grid">

              {clips.map((clip, index) => {

                const videoUrl = getClipUrl(clip.videoUrl);
                const downloadUrl = getClipUrl(clip.downloadUrl);

                return (

                  <article
                    className="clip-card"
                    key={clip.id || index}
                  >

                    <div className="clip-thumb">

                      <video
                        className="clip-video"
                        controls
                        playsInline
                        preload="metadata"
                        src={videoUrl}
                      >
                        Your browser does not support video playback.
                      </video>

                      <span className="clip-number">
                        CLIP {String(index + 1).padStart(2, "0")}
                      </span>

                      <span className="clip-duration">

                        <Clock3 size={12} />

                        {clip.duration ||
                          `${formatTime(clip.startTime)} – ${formatTime(clip.endTime)}`}

                      </span>

                    </div>

                    <div className="clip-info">

                      <h3>
                        {clip.title || `Generated clip ${index + 1}`}
                      </h3>

                      <div className="clip-actions">

                        {clip.videoUrl && (

                          <a
                            href={videoUrl}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <Play size={14} />
                            Open video
                          </a>

                        )}

                        {clip.downloadUrl && (

                          <a
                            className="download-link"
                            href={downloadUrl}
                          >
                            <Download size={14} />
                            Download MP4
                          </a>

                        )}

                      </div>

                    </div>

                  </article>

                );

              })}

            </div>

          </section>

        )}


        {/* HOW IT WORKS */}

        <section className="how-section" id="how-it-works">

          <div className="section-kicker">
            SIMPLE BY DESIGN
          </div>

          <h2>
            From full-length to ready-to-share.
          </h2>

          <p className="section-subtitle">
            A straightforward workflow to help you create
            more from every video.
          </p>

          <div className="steps-grid">

            <div className="step-card">

              <span className="step-icon">
                <Link2 />
              </span>

              <span className="step-num">01</span>

              <h3>Paste a link</h3>

              <p>
                Start with a video URL that you have permission to process.
              </p>

            </div>

            <div className="step-card">

              <span className="step-icon">
                <Zap />
              </span>

              <span className="step-num">02</span>

              <h3>Find the moments</h3>

              <p>
                Run transcription and clip-selection steps in your pipeline.
              </p>

            </div>

            <div className="step-card">

              <span className="step-icon">
                <Captions />
              </span>

              <span className="step-num">03</span>

              <h3>Polish your clips</h3>

              <p>
                Apply smart framing and captions to your videos.
              </p>

            </div>

            <div className="step-card">

              <span className="step-icon">
                <Download />
              </span>

              <span className="step-num">04</span>

              <h3>Export & share</h3>

              <p>
                Preview the results and download your finished clips.
              </p>

            </div>

          </div>

        </section>

      </main>


      {/* FOOTER */}

      <footer>

        <a className="brand footer-brand" href="#">

          <span className="brand-mark">
            <Scissors size={16} />
          </span>

          <span>
            free<span className="brand-accent">clipping</span>
          </span>

        </a>

        <p>Make every moment count.</p>

        <a
          href="https://github.com/ay340930-hue/Free_Clipping"
          target="_blank"
          rel="noreferrer"
        >
          Open-source project <ArrowUpRight size={13} />
        </a>

        <LegalPages />

      </footer>

    </div>

  );

}


// ==========================================
// MAIN APP COMPONENT
// ==========================================

function App() {

  const { user, loading } = useAuth();

  const [showAuth, setShowAuth] = useState(false);

  if (loading) {

    return (

      <div className="auth-loading">

        <LoaderCircle className="spin" size={28} />

        <p>Checking your account...</p>

      </div>

    );

  }

  // Logged-in visitors see the dashboard.
  if (user) {
    return <Dashboard />;
  }

  // Logged-out visitors see the public homepage.
  if (!showAuth) {

    return (

      <PublicHome
        onLogin={() => setShowAuth(true)}
        onGetStarted={() => setShowAuth(true)}
      />

    );

  }

  // Visitors can login or register.
  return (

    <AuthPage
      onBack={() => setShowAuth(false)}
    />

  );

}

export default App;
