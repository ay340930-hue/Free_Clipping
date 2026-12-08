
import { useState } from "react";
import { ArrowLeft, Check, Sparkles, Zap } from "lucide-react";

const API_BASE = (
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000"
).replace(/\/+$/, "");

const plans = [
  {
    name: "Free",
    planId: "free",
    price: "₹0",
    period: "forever",
    description: "Try the clipping workflow and explore the basics.",
    clips: "10 clips / month",
    features: [
      "Up to 10 clips per month",
      "9:16 vertical video format",
      "Preview and download clips",
      "Basic caption option",
    ],
    button: "Current free plan",
    featured: false,
  },
  {
    name: "Creator",
    planId: "creator",
    price: "₹299",
    period: "per month",
    description: "For creators who publish consistently.",
    clips: "100 clips / month",
    features: [
      "Up to 100 clips per month",
      "9:16 vertical video format",
      "Preview and download clips",
      "Caption option",
      "Creator workflow access",
    ],
    button: "Choose Creator",
    featured: true,
  },
  {
    name: "Pro Creator",
    planId: "pro",
    price: "₹699",
    period: "per month",
    description: "For creators with a higher-volume workflow.",
    clips: "300 clips / month",
    features: [
      "Up to 300 clips per month",
      "9:16 vertical video format",
      "Preview and download clips",
      "Caption option",
      "Higher monthly clip allowance",
    ],
    button: "Choose Pro Creator",
    featured: false,
  },
];

const pageStyle = {
  minHeight: "100vh",
  padding: "40px 20px 64px",
  color: "#f5f5f7",
  background: "#090b12",
  fontFamily: "inherit",
};

const buttonStyle = {
  border: "1px solid rgba(255,255,255,.16)",
  borderRadius: "12px",
  padding: "11px 16px",
  color: "#fff",
  background: "rgba(255,255,255,.07)",
  cursor: "pointer",
  font: "inherit",
};

function loadRazorpayScript() {
  return new Promise((resolve) => {
    if (window.Razorpay) {
      resolve(true);
      return;
    }

    const script = document.createElement("script");
    script.src = "https://checkout.razorpay.com/v1/checkout.js";
    script.onload = () => resolve(true);
    script.onerror = () => resolve(false);

    document.body.appendChild(script);
  });
}

function Pricing({ onBack }) {
  const [loadingPlan, setLoadingPlan] = useState("");
  const [message, setMessage] = useState("");

  async function handlePlanClick(planId) {
    if (!planId || planId === "free" || loadingPlan) return;

    setLoadingPlan(planId);
    setMessage("");

    try {
      // Step 1: Load Razorpay Checkout.
      const scriptLoaded = await loadRazorpayScript();

      if (!scriptLoaded) {
        throw new Error("Could not load Razorpay Checkout. Check your internet connection.");
      }

      // Step 2: Ask backend to create an order.
      const orderResponse = await fetch(
        `${API_BASE}/api/payment/create-order`,
        {
          method: "POST",
          credentials: "include",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            plan: planId,
          }),
        }
      );

      const orderData = await orderResponse.json();

      if (!orderResponse.ok) {
        throw new Error(
          orderData.detail || "Unable to create payment order."
        );
      }

      // Step 3: Open Razorpay Checkout.
      const options = {
        key: orderData.key_id,
        amount: orderData.amount,
        currency: orderData.currency,
        name: "Free Clipping",
        description: `${orderData.plan_name} Monthly Subscription`,
        order_id: orderData.order_id,

        handler: async function (paymentResponse) {
          try {
            // Step 4: Verify payment on our backend.
            const verifyResponse = await fetch(
              `${API_BASE}/api/payment/verify`,
              {
                method: "POST",
                credentials: "include",
                headers: {
                  "Content-Type": "application/json",
                },
                body: JSON.stringify({
                  razorpay_order_id: paymentResponse.razorpay_order_id,
                  razorpay_payment_id: paymentResponse.razorpay_payment_id,
                  razorpay_signature: paymentResponse.razorpay_signature,
                }),
              }
            );

            const verifyData = await verifyResponse.json();

            if (!verifyResponse.ok) {
              throw new Error(
                verifyData.detail || "Payment verification failed."
              );
            }

            setMessage(
              "Payment successful! Your " +
                verifyData.plan_name +
                " subscription is now active."
            );

            // Refresh account details so the app can read the new plan.
            window.dispatchEvent(new Event("freeclipping:subscription-updated"));
          } catch (error) {
            setMessage(error.message || "Payment verification failed.");
          }
        },

        prefill: {
          name: "",
          email: "",
        },

        theme: {
          color: "#a5f35b",
        },

        modal: {
          ondismiss: function () {
            setMessage("Checkout was closed. No subscription was activated.");
          },
        },
      };

      const checkout = new window.Razorpay(options);

      checkout.on("payment.failed", function (response) {
        setMessage(
          response.error?.description || "Payment failed. Please try again."
        );
      });

      checkout.open();
    } catch (error) {
      setMessage(error.message || "Something went wrong.");
    } finally {
      setLoadingPlan("");
    }
  }

  return (
    <div style={pageStyle}>
      <div style={{ maxWidth: "1120px", margin: "0 auto" }}>
        <button type="button" onClick={onBack} style={buttonStyle}>
          <ArrowLeft
            size={16}
            style={{ verticalAlign: "middle", marginRight: 8 }}
          />
          Back to Dashboard
        </button>

        <header
          style={{
            textAlign: "center",
            margin: "52px auto 38px",
            maxWidth: 680,
          }}
        >
          <div
            style={{
              color: "#a5f35b",
              fontSize: 12,
              letterSpacing: 2,
              fontWeight: 800,
            }}
          >
            SIMPLE, CREATOR-FRIENDLY PLANS
          </div>

          <h1
            style={{
              fontSize: "clamp(34px, 6vw, 54px)",
              margin: "14px 0",
              lineHeight: 1.08,
            }}
          >
            Choose your clipping plan
          </h1>

          <p style={{ color: "#a6a8b3", lineHeight: 1.7, margin: 0 }}>
            Start free and choose a larger monthly clip allowance when you need it.
          </p>
        </header>

        {message && (
          <div
            role="status"
            style={{
              maxWidth: 700,
              margin: "0 auto 24px",
              padding: 14,
              borderRadius: 12,
              background: "rgba(165,243,91,.10)",
              border: "1px solid rgba(165,243,91,.35)",
              color: "#dfffc5",
              textAlign: "center",
            }}
          >
            {message}
          </div>
        )}

        <section
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(245px, 1fr))",
            gap: 20,
            alignItems: "stretch",
          }}
        >
          {plans.map((plan) => (
            <article
              key={plan.name}
              style={{
                position: "relative",
                display: "flex",
                flexDirection: "column",
                padding: 26,
                borderRadius: 22,
                border: plan.featured
                  ? "1px solid #a5f35b"
                  : "1px solid rgba(255,255,255,.12)",
                background: plan.featured
                  ? "linear-gradient(160deg, rgba(165,243,91,.13), rgba(24,20,42,.96) 58%)"
                  : "rgba(255,255,255,.045)",
                boxShadow: plan.featured
                  ? "0 18px 55px rgba(126,211,69,.10)"
                  : "none",
              }}
            >
              {plan.featured && (
                <div
                  style={{
                    color: "#a5f35b",
                    fontSize: 11,
                    fontWeight: 800,
                    letterSpacing: 1.3,
                    marginBottom: 14,
                  }}
                >
                  <Sparkles
                    size={14}
                    style={{ verticalAlign: "middle", marginRight: 6 }}
                  />
                  MOST POPULAR
                </div>
              )}

              <h2 style={{ fontSize: 23, margin: "0 0 8px" }}>
                {plan.name}
              </h2>

              <p
                style={{
                  minHeight: 48,
                  color: "#a6a8b3",
                  lineHeight: 1.55,
                  margin: "0 0 20px",
                }}
              >
                {plan.description}
              </p>

              <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                <strong style={{ fontSize: 38 }}>{plan.price}</strong>
                <span style={{ color: "#a6a8b3", fontSize: 13 }}>
                  {plan.period}
                </span>
              </div>

              <div
                style={{
                  color: "#a5f35b",
                  fontWeight: 700,
                  margin: "12px 0 20px",
                }}
              >
                <Zap
                  size={15}
                  style={{ verticalAlign: "middle", marginRight: 6 }}
                />
                {plan.clips}
              </div>

              <ul
                style={{
                  listStyle: "none",
                  padding: 0,
                  margin: "0 0 26px",
                  display: "grid",
                  gap: 13,
                }}
              >
                {plan.features.map((feature) => (
                  <li
                    key={feature}
                    style={{
                      color: "#d7d8df",
                      fontSize: 14,
                      lineHeight: 1.45,
                    }}
                  >
                    <Check
                      size={16}
                      color="#a5f35b"
                      style={{
                        verticalAlign: "middle",
                        marginRight: 9,
                      }}
                    />
                    {feature}
                  </li>
                ))}
              </ul>

              <button
                type="button"
                onClick={() => handlePlanClick(plan.planId)}
                disabled={plan.planId === "free" || loadingPlan !== ""}
                style={{
                  ...buttonStyle,
                  marginTop: "auto",
                  width: "100%",
                  fontWeight: 750,
                  color: plan.featured ? "#11150d" : "#fff",
                  background: plan.featured
                    ? "#a5f35b"
                    : "rgba(255,255,255,.08)",
                  border: plan.featured
                    ? "1px solid #a5f35b"
                    : buttonStyle.border,
                  opacity:
                    plan.planId === "free" ||
                    (loadingPlan !== "" && loadingPlan !== plan.planId)
                      ? 0.65
                      : 1,
                  cursor:
                    plan.planId === "free" || loadingPlan !== ""
                      ? "not-allowed"
                      : "pointer",
                }}
              >
                {loadingPlan === plan.planId
                  ? "Please wait..."
                  : plan.button}
              </button>
            </article>
          ))}
        </section>

        <p
          style={{
            textAlign: "center",
            color: "#858895",
            fontSize: 12,
            lineHeight: 1.6,
            margin: "28px auto 0",
            maxWidth: 720,
          }}
        >
          Payments are processed securely through Razorpay. Subscription
          activation happens only after backend payment verification.
        </p>
      </div>
    </div>
  );
}

export default Pricing;
