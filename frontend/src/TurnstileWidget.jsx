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

let turnstileScriptPromise = null;

function loadTurnstileScript() {
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Turnstile requires a browser environment."));
  }

  if (window.turnstile && typeof window.turnstile.render === "function") {
    return Promise.resolve(window.turnstile);
  }

  if (turnstileScriptPromise) {
    return turnstileScriptPromise;
  }

  turnstileScriptPromise = new Promise((resolve, reject) => {
    const existingScript = document.getElementById(TURNSTILE_SCRIPT_ID);
    const script = existingScript || document.createElement("script");

    const cleanupListeners = () => {
      script.removeEventListener("load", handleLoad);
      script.removeEventListener("error", handleError);
    };

    const handleLoad = () => {
      cleanupListeners();
      if (window.turnstile && typeof window.turnstile.render === "function") {
        resolve(window.turnstile);
      } else {
        turnstileScriptPromise = null;
        reject(new Error("Turnstile script loaded without initializing."));
      }
    };

    const handleError = () => {
      cleanupListeners();
      turnstileScriptPromise = null;
      if (script.parentNode) {
        script.parentNode.removeChild(script);
      }
      reject(new Error("Failed to load Cloudflare Turnstile script."));
    };

    script.addEventListener("load", handleLoad);
    script.addEventListener("error", handleError);

    if (!existingScript) {
      script.id = TURNSTILE_SCRIPT_ID;
      script.src = TURNSTILE_SCRIPT_SRC;
      script.async = true;
      script.defer = true;
      document.head.appendChild(script);
    }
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

          onStatusChangeRef.current("required", STATE_COPY.required.detail);

          widgetIdRef.current = turnstile.render(containerRef.current, {
            sitekey: trimmedKey,
            theme: "dark",
            callback: (token) => {
              if (cancelled) return;
              const validToken = typeof token === "string" ? token.trim() : "";
              if (!validToken) {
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
            "error-callback": () => {
              if (cancelled) return;
              onTokenChangeRef.current("");
              onStatusChangeRef.current(
                "failed",
                "Human verification failed. Please try again."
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
        };

        if (typeof turnstile.ready === "function") {
          turnstile.ready(renderWidget);
        } else {
          renderWidget();
        }
      })
      .catch(() => {
        if (cancelled) return;
        onTokenChangeRef.current("");
        onStatusChangeRef.current(
          "failed",
          "Human verification is temporarily unavailable. Check your connection or ad blocker and retry."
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
        // Fall through to full script/widget reload.
      }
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
