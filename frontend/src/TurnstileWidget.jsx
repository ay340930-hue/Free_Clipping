import { useEffect, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  LoaderCircle,
  RefreshCw,
  ShieldCheck
} from "lucide-react";

const TURNSTILE_SCRIPT_ID = "cf-turnstile-api-script";
const TURNSTILE_SCRIPT_SRC =
  "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
const TURNSTILE_LOAD_TIMEOUT_MS = 15000;

let turnstileScriptPromise = null;

function createTurnstileError(code, message) {
  const error = new Error(message);
  error.code = code;
  return error;
}

function getClientErrorDetail(errorCode) {
  const code = errorCode === undefined || errorCode === null ? "" : String(errorCode).trim();

  if (code === "110200") {
    return (
      "Human verification failed (error 110200): current hostname is not authorized " +
      "in Cloudflare Turnstile Hostname Management."
    );
  }

  if (code === "110100" || code === "110110" || code === "400020") {
    return (
      `Human verification failed (error ${code}): invalid Turnstile Site Key configuration.`
    );
  }

  if (code === "600010") {
    return (
      "Human verification failed (error 600010). Disable ad blockers or privacy extensions and try again."
    );
  }

  return "Human verification failed. Please try again.";
}

function getLoadFailureDetail(error) {
  const code = error?.code || "";

  if (code === "SCRIPT_TIMEOUT") {
    return (
      "Human verification timed out while loading Cloudflare Turnstile. Check your connection and retry."
    );
  }

  if (code === "TURNSTILE_UNAVAILABLE") {
    return (
      "Cloudflare Turnstile script loaded, but window.turnstile did not initialize. Check CSP or browser console."
    );
  }

  if (code === "RENDER_ERROR") {
    return "Human verification widget failed to render. Please retry.";
  }

  return (
    "Human verification is temporarily unavailable. Check your connection, CSP, or ad blocker and retry."
  );
}

function loadTurnstileScript() {
  if (typeof window === "undefined") {
    return Promise.reject(
      createTurnstileError("NO_WINDOW", "Turnstile requires a browser environment.")
    );
  }

  if (window.turnstile && typeof window.turnstile.render === "function") {
    return Promise.resolve(window.turnstile);
  }

  if (turnstileScriptPromise) {
    return turnstileScriptPromise;
  }

  turnstileScriptPromise = new Promise((resolve, reject) => {
    const staleScript = document.getElementById(TURNSTILE_SCRIPT_ID);
    if (staleScript && staleScript.parentNode) {
      staleScript.parentNode.removeChild(staleScript);
    }

    const script = document.createElement("script");
    let settled = false;
    let timeoutId = null;

    const cleanup = () => {
      if (timeoutId !== null) {
        window.clearTimeout(timeoutId);
        timeoutId = null;
      }
      script.removeEventListener("load", handleLoad);
      script.removeEventListener("error", handleError);
    };

    const failWith = (code, consoleMessage, rejectMessage) => {
      if (settled) return;
      settled = true;
      cleanup();
      turnstileScriptPromise = null;
      if (script.parentNode) {
        script.parentNode.removeChild(script);
      }
      console.error(`[Turnstile:${code}] ${consoleMessage}`);
      reject(createTurnstileError(code, rejectMessage));
    };

    const handleLoad = () => {
      if (settled) return;
      if (window.turnstile && typeof window.turnstile.render === "function") {
        settled = true;
        cleanup();
        resolve(window.turnstile);
        return;
      }
      failWith(
        "TURNSTILE_UNAVAILABLE",
        "api.js loaded but window.turnstile.render is unavailable (possible CSP restriction or script interference).",
        "Turnstile script loaded without initializing window.turnstile."
      );
    };

    const handleError = () => {
      failWith(
        "SCRIPT_BLOCKED_OR_FAILED",
        "Failed to load challenges.cloudflare.com/turnstile/v0/api.js (likely blocked by ad blocker, privacy extension, CSP, or network/DNS failure).",
        "Failed to load Cloudflare Turnstile script."
      );
    };

    timeoutId = window.setTimeout(() => {
      failWith(
        "SCRIPT_TIMEOUT",
        `Timed out after ${TURNSTILE_LOAD_TIMEOUT_MS}ms waiting for Cloudflare Turnstile script.`,
        "Cloudflare Turnstile script load timed out."
      );
    }, TURNSTILE_LOAD_TIMEOUT_MS);

    script.addEventListener("load", handleLoad);
    script.addEventListener("error", handleError);
    script.id = TURNSTILE_SCRIPT_ID;
    script.src = TURNSTILE_SCRIPT_SRC;
    // Dynamically created <script> elements default to async=true; set false so turnstile.ready() succeeds.
    script.async = false;
    script.defer = false;
    document.head.appendChild(script);
  });

  return turnstileScriptPromise;
}

const STATE_COPY = {
  required: {
    label: "Verification required",
    detail: "Complete human verification before starting clip generation."
  },
  verifying: {
    label: "Verifying...",
    detail: "Running Cloudflare human verification check."
  },
  verified: {
    label: "Verification successful",
    detail: "Human verification passed. Ready to generate clips."
  },
  expired: {
    label: "Verification expired",
    detail: "Verification expired. Please verify again."
  },
  failed: {
    label: "Verification failed",
    detail: "Human verification failed. Please try again."
  }
};

export default function TurnstileWidget({
  siteKey,
  resetNonce,
  status,
  statusDetail,
  onTokenChange,
  onStatusChange
}) {
  const containerRef = useRef(null);
  const widgetIdRef = useRef(null);
  const onTokenChangeRef = useRef(onTokenChange);
  const onStatusChangeRef = useRef(onStatusChange);
  const [reloadCounter, setReloadCounter] = useState(0);

  onTokenChangeRef.current = onTokenChange;
  onStatusChangeRef.current = onStatusChange;

  useEffect(() => {
    const trimmedKey = (siteKey || "").trim();

    if (!trimmedKey) {
      onTokenChangeRef.current("");
      onStatusChangeRef.current(
        "failed",
        "Human verification is not configured (missing VITE_TURNSTILE_SITE_KEY)."
      );
      return;
    }

    let cancelled = false;

    onTokenChangeRef.current("");
    onStatusChangeRef.current("verifying", STATE_COPY.verifying.detail);

    loadTurnstileScript()
      .then((turnstile) => {
        if (cancelled || !containerRef.current) {
          return;
        }

        if (widgetIdRef.current !== null) {
          try {
            turnstile.remove(widgetIdRef.current);
          } catch {
            // Ignore cleanup errors for unmounted widgets.
          }
          widgetIdRef.current = null;
        }

        const renderWidget = () => {
          if (cancelled || !containerRef.current) {
            return;
          }

          try {
            containerRef.current.innerHTML = "";
            onStatusChangeRef.current("required", STATE_COPY.required.detail);

            widgetIdRef.current = turnstile.render(containerRef.current, {
              sitekey: trimmedKey,
              theme: "dark",
              callback: (token) => {
                if (cancelled) return;
                const validToken = typeof token === "string" ? token.trim() : "";
                if (!validToken) {
                  console.error("[Turnstile:EMPTY_TOKEN] Turnstile callback returned an empty token.");
                  onTokenChangeRef.current("");
                  onStatusChangeRef.current(
                    "failed",
                    "Human verification failed. Please try again."
                  );
                  return;
                }
                onTokenChangeRef.current(validToken);
                onStatusChangeRef.current(
                  "verified",
                  STATE_COPY.verified.detail
                );
              },
              "before-interactive-callback": () => {
                if (cancelled) return;
                onTokenChangeRef.current("");
                onStatusChangeRef.current(
                  "required",
                  STATE_COPY.required.detail
                );
              },
              "after-interactive-callback": () => {
                if (cancelled) return;
                onStatusChangeRef.current(
                  "verifying",
                  STATE_COPY.verifying.detail
                );
              },
              "expired-callback": () => {
                if (cancelled) return;
                onTokenChangeRef.current("");
                onStatusChangeRef.current(
                  "expired",
                  "Verification expired. Please verify again."
                );
                if (widgetIdRef.current !== null && window.turnstile) {
                  try {
                    window.turnstile.reset(widgetIdRef.current);
                  } catch {
                    // Ignore reset errors.
                  }
                }
              },
              "error-callback": (errorCode) => {
                if (cancelled) return;
                console.error(
                  `[Turnstile:WIDGET_ERROR] Cloudflare Turnstile error callback (code=${errorCode || "unknown"}).`
                );
                onTokenChangeRef.current("");
                onStatusChangeRef.current(
                  "failed",
                  getClientErrorDetail(errorCode)
                );
              },
              "timeout-callback": () => {
                if (cancelled) return;
                onTokenChangeRef.current("");
                onStatusChangeRef.current(
                  "expired",
                  "Verification expired. Please verify again."
                );
                if (widgetIdRef.current !== null && window.turnstile) {
                  try {
                    window.turnstile.reset(widgetIdRef.current);
                  } catch {
                    // Ignore reset errors.
                  }
                }
              }
            });
          } catch (renderError) {
            if (cancelled) return;
            const errType = renderError?.name || "RenderError";
            console.error(
              `[Turnstile:RENDER_ERROR] turnstile.render threw ${errType}: ${renderError?.message || "unknown"}`
            );
            widgetIdRef.current = null;
            onTokenChangeRef.current("");
            onStatusChangeRef.current(
              "failed",
              getLoadFailureDetail({ code: "RENDER_ERROR" })
            );
          }
        };

        if (typeof turnstile.ready === "function") {
          turnstile.ready(renderWidget);
        } else {
          renderWidget();
        }
      })
      .catch((loadError) => {
        if (cancelled) return;
        console.error(
          `[Turnstile:LOAD_FAILED] ${loadError?.message || "Failed to initialize Cloudflare Turnstile."}`
        );
        onTokenChangeRef.current("");
        onStatusChangeRef.current(
          "failed",
          getLoadFailureDetail(loadError)
        );
      });

    return () => {
      cancelled = true;
      if (widgetIdRef.current !== null && window.turnstile) {
        try {
          window.turnstile.remove(widgetIdRef.current);
        } catch {
          // Ignore cleanup errors.
        }
        widgetIdRef.current = null;
      }
      if (containerRef.current) {
        containerRef.current.innerHTML = "";
      }
    };
  }, [siteKey, reloadCounter]);

  useEffect(() => {
    if (resetNonce === 0) return;

    onTokenChangeRef.current("");

    if (
      widgetIdRef.current !== null &&
      window.turnstile &&
      typeof window.turnstile.reset === "function"
    ) {
      try {
        onStatusChangeRef.current("verifying", STATE_COPY.verifying.detail);
        window.turnstile.reset(widgetIdRef.current);
        onStatusChangeRef.current("required", STATE_COPY.required.detail);
      } catch {
        setReloadCounter((count) => count + 1);
      }
    } else if ((siteKey || "").trim()) {
      setReloadCounter((count) => count + 1);
    }
  }, [resetNonce, siteKey]);

  function handleManualRetry() {
    onTokenChangeRef.current("");
    if (
      widgetIdRef.current !== null &&
      window.turnstile &&
      typeof window.turnstile.reset === "function"
    ) {
      try {
        onStatusChangeRef.current("verifying", STATE_COPY.verifying.detail);
        window.turnstile.reset(widgetIdRef.current);
        onStatusChangeRef.current("required", STATE_COPY.required.detail);
        return;
      } catch {
        widgetIdRef.current = null;
      }
    }
    if (!window.turnstile || typeof window.turnstile.render !== "function") {
      turnstileScriptPromise = null;
    }
    setReloadCounter((count) => count + 1);
  }

  const activeCopy = STATE_COPY[status] || STATE_COPY.required;

  return (
    <div className={`turnstile-box state-${status || "required"}`}>
      <div className="turnstile-header">
        <div className="turnstile-title">
          <ShieldCheck size={16} />
          <span>Human verification</span>
        </div>

        <span className={`turnstile-status-pill state-${status || "required"}`}>
          {status === "verifying" && <LoaderCircle className="spin" size={13} />}
          {status === "verified" && <CheckCircle2 size={13} />}
          {status === "expired" && <Clock3 size={13} />}
          {status === "failed" && <AlertCircle size={13} />}
          {status === "required" && <ShieldCheck size={13} />}
          {activeCopy.label}
        </span>
      </div>

      <p className="turnstile-caption">
        {statusDetail || activeCopy.detail}
      </p>

      {(siteKey || "").trim() ? (
        <div className="turnstile-widget-slot" ref={containerRef} />
      ) : null}

      {(status === "expired" || status === "failed") && (siteKey || "").trim() && (
        <button
          type="button"
          className="turnstile-retry-button"
          onClick={handleManualRetry}
        >
          <RefreshCw size={13} />
          Reset verification
        </button>
      )}
    </div>
  );
}
