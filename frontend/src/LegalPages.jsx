
import { useEffect, useState } from "react";

const SUPPORT_EMAIL = "ay340930@gmail.com"; // Replace with your real support email

const pages = {
  terms: {
    title: "Terms & Conditions",
    updated: "December 7, 2026",
  },
  privacy: {
    title: "Privacy Policy",
    updated: "December 7, 2026",
  },
  "refund-policy": {
    title: "Refund & Cancellation Policy",
    updated: "December 7, 2026",
  },
  contact: {
    title: "Contact Us",
    updated: "December 7, 2026",
  },
};

const styles = {
  page: {
    minHeight: "100vh",
    background: "#090b12",
    color: "#e5e7eb",
    padding: "40px 20px",
    fontFamily: "Arial, sans-serif",
  },
  content: {
    maxWidth: "850px",
    margin: "0 auto",
    lineHeight: 1.8,
  },
  heading: {
    color: "#a3e635",
    fontSize: "32px",
    marginBottom: "8px",
  },
  subheading: {
    color: "#a3e635",
    fontSize: "20px",
    marginTop: "28px",
  },
  paragraph: {
    color: "#cbd5e1",
    fontSize: "15px",
  },
  link: {
    color: "#a3e635",
    textDecoration: "none",
  },
  back: {
    background: "#a3e635",
    color: "#10140a",
    border: "none",
    padding: "11px 20px",
    borderRadius: "8px",
    fontWeight: "bold",
    cursor: "pointer",
    marginBottom: "25px",
  },
  footer: {
    background: "#090b12",
    color: "#9ca3af",
    borderTop: "1px solid #252938",
    padding: "25px 15px",
    textAlign: "center",
  },
  footerLinks: {
    display: "flex",
    flexWrap: "wrap",
    justifyContent: "center",
    gap: "20px",
    marginTop: "12px",
  },
};

function LegalSection({ title, children }) {
  return (
    <section>
      <h2 style={styles.subheading}>{title}</h2>
      <div style={styles.paragraph}>{children}</div>
    </section>
  );
}

function TermsPage() {
  return (
    <>
      <p style={styles.paragraph}>
        Welcome to Free Clipping. These Terms & Conditions explain the rules
        for accessing and using our website and services. By creating an
        account or using Free Clipping, you agree to these terms.
      </p>

      <LegalSection title="1. About Free Clipping">
        <p>
          Free Clipping is a web-based tool that helps users create short-form
          video clips from supported YouTube video URLs. Features may include
          automated clip generation, captions, previews, saved clips and
          downloads.
        </p>
      </LegalSection>

      <LegalSection title="2. User Accounts">
        <ul>
          <li>You must provide accurate information when registering.</li>
          <li>You are responsible for keeping your login credentials secure.</li>
          <li>You are responsible for activity performed through your account.</li>
          <li>Do not share your account or attempt to access another user's account.</li>
        </ul>
      </LegalSection>

      <LegalSection title="3. Acceptable Use and Copyright">
        <p>
          You must only submit videos that you own, have permission to use, or
          are otherwise legally entitled to process. You are responsible for
          ensuring that your use of any video, audio, captions or generated
          clips complies with applicable copyright laws and YouTube's terms.
        </p>
        <p>
          You must not use Free Clipping to create unlawful, harmful,
          misleading, abusive or infringing content, or to violate another
          person's rights.
        </p>
      </LegalSection>

      <LegalSection title="4. Plans and Usage Limits">
        <p>Free Clipping currently offers the following plans:</p>
        <ul>
          <li>Free: ₹0 — up to 10 clips.</li>
          <li>Creator: ₹299 for 30 days — up to 100 clips.</li>
          <li>Pro Creator: ₹699 for 30 days — up to 300 clips.</li>
        </ul>
        <p>
          Plan features, limits and prices may change. Any changes will be
          reflected on the website. Paid plan access is subject to successful
          payment verification.
        </p>
      </LegalSection>

      <LegalSection title="5. Payments">
        <p>
          Payments for paid plans are processed through Razorpay or another
          payment provider displayed at checkout. Free Clipping does not ask
          users to share their card PIN, OTP or banking password with us.
          A plan is activated after payment is successfully verified by our
          system.
        </p>
      </LegalSection>

      <LegalSection title="6. Service Availability">
        <p>
          We aim to keep the service available, but uninterrupted access is
          not guaranteed. Processing may be delayed or unavailable due to
          maintenance, technical issues, network problems or third-party
          service interruptions.
        </p>
      </LegalSection>

      <LegalSection title="7. Suspension or Termination">
        <p>
          We may restrict or suspend access if an account is used in violation
          of these terms, for unlawful activity, or in a way that threatens
          the security or operation of the service.
        </p>
      </LegalSection>

      <LegalSection title="8. Limitation of Liability">
        <p>
          To the extent permitted by applicable law, Free Clipping is provided
          on an "as available" basis. We are not responsible for loss caused
          by misuse of the service, unavailable third-party services, or
          content submitted by users.
        </p>
      </LegalSection>

      <LegalSection title="9. Changes to These Terms">
        <p>
          We may update these terms from time to time. Updated terms will be
          published on this page with a revised date.
        </p>
      </LegalSection>

      <LegalSection title="10. Contact">
        <p>
          For questions about these terms, contact us at{" "}
          <a style={styles.link} href={`mailto:${SUPPORT_EMAIL}`}>
            {SUPPORT_EMAIL}
          </a>.
        </p>
      </LegalSection>
    </>
  );
}

function PrivacyPage() {
  return (
    <>
      <p style={styles.paragraph}>
        This Privacy Policy explains how Free Clipping may collect, use and
        protect information when you use our website and services.
      </p>

      <LegalSection title="1. Information We May Collect">
        <ul>
          <li>Account details such as your name and email address.</li>
          <li>Authentication and session information needed to sign you in.</li>
          <li>YouTube URLs submitted for clip generation.</li>
          <li>Generated clips and saved-clip information associated with your account.</li>
          <li>Usage information, such as clip-generation activity and plan usage.</li>
          <li>Payment references and transaction status needed to verify payments.</li>
        </ul>
        <p>
          Payment card details and banking credentials are handled by the
          payment provider and should not be submitted to Free Clipping.
        </p>
      </LegalSection>

      <LegalSection title="2. How We Use Information">
        <ul>
          <li>To create and manage user accounts.</li>
          <li>To generate, save, display and manage clips.</li>
          <li>To track plan limits and subscription status.</li>
          <li>To verify payments and prevent payment fraud.</li>
          <li>To maintain, troubleshoot and improve the service.</li>
          <li>To respond to support requests.</li>
        </ul>
      </LegalSection>

      <LegalSection title="3. Cookies and Authentication">
        <p>
          We use authentication cookies or similar technologies to keep users
          signed in and protect account access. Your browser may need to allow
          cookies for login and account features to work correctly.
        </p>
      </LegalSection>

      <LegalSection title="4. Third-Party Services">
        <p>
          Free Clipping may rely on third-party services for payment processing,
          hosting, database storage and video-related functionality. These
          providers may process information as needed to provide their
          services and under their own privacy policies.
        </p>
      </LegalSection>

      <LegalSection title="5. Data Storage and Security">
        <p>
          We use reasonable technical and organisational measures to protect
          information. However, no internet-based service or storage system
          can be guaranteed to be completely secure.
        </p>
      </LegalSection>

      <LegalSection title="6. Data Retention">
        <p>
          We retain account, payment and clip information for as long as
          reasonably necessary to provide the service, maintain records,
          resolve disputes and meet applicable legal obligations. Retention
          periods may vary depending on the type of information.
        </p>
      </LegalSection>

      <LegalSection title="7. Your Choices">
        <p>
          You may contact us to ask about your account information or request
          account deletion. Some information may need to be retained where
          required by law or for legitimate payment and security records.
        </p>
      </LegalSection>

      <LegalSection title="8. Children's Privacy">
        <p>
          Free Clipping is not intended for children under the age required
          to independently use online services under applicable law. We do
          not knowingly seek to collect children's personal information
          without appropriate consent.
        </p>
      </LegalSection>

      <LegalSection title="9. Changes to This Policy">
        <p>
          We may update this policy when our services or legal requirements
          change. The updated version will be published on this page.
        </p>
      </LegalSection>

      <LegalSection title="10. Contact">
        <p>
          For privacy questions or requests, email{" "}
          <a style={styles.link} href={`mailto:${SUPPORT_EMAIL}`}>
            {SUPPORT_EMAIL}
          </a>.
        </p>
      </LegalSection>
    </>
  );
}

function RefundPage() {
  return (
    <>
      <p style={styles.paragraph}>
        This policy explains cancellation and refund requests for paid
        Free Clipping plans.
      </p>

      <LegalSection title="1. Subscription Plans">
        <p>
          Paid plans are currently offered for a 30-day period:
        </p>
        <ul>
          <li>Creator: ₹299 for up to 100 clips.</li>
          <li>Pro Creator: ₹699 for up to 300 clips.</li>
        </ul>
        <p>
          Your paid plan starts after successful payment verification and
          remains active for the applicable plan period.
        </p>
      </LegalSection>

      <LegalSection title="2. Cancellation">
        <p>
          Paid plans do not automatically renew unless the website explicitly
          states otherwise at the time of purchase. You can stop using the
          service at any time. Cancellation does not automatically create a
          refund for an already completed payment.
        </p>
      </LegalSection>

      <LegalSection title="3. Refund Eligibility">
        <p>
          Because paid plans provide digital access and usage credits, payments
          are generally non-refundable once the plan has been activated or
          used, except where a refund is required by applicable law or where
          we approve a valid refund request.
        </p>
        <p>Refund requests may be considered in situations such as:</p>
        <ul>
          <li>A duplicate payment for the same purchase.</li>
          <li>Money deducted but the payment or plan activation failed.</li>
          <li>An incorrect charge caused by a verified technical error.</li>
          <li>Other circumstances where a refund is required by law.</li>
        </ul>
      </LegalSection>

      <LegalSection title="4. How to Request a Refund">
        <p>
          Email us at{" "}
          <a style={styles.link} href={`mailto:${SUPPORT_EMAIL}`}>
            {SUPPORT_EMAIL}
          </a>{" "}
          with the following information:
        </p>
        <ul>
          <li>Your registered email address.</li>
          <li>Payment date and amount.</li>
          <li>Razorpay payment ID or order ID.</li>
          <li>A short explanation of the issue.</li>
        </ul>
        <p>
          Never email your card number, CVV, UPI PIN, OTP or banking password.
        </p>
      </LegalSection>

      <LegalSection title="5. Refund Processing">
        <p>
          We will review the request and contact you about the outcome.
          Approved refunds will be processed through the payment provider
          where possible. The time taken for the amount to appear in your
          account may depend on the bank or payment provider.
        </p>
      </LegalSection>

      <LegalSection title="6. Contact">
        <p>
          For cancellation or refund questions, contact{" "}
          <a style={styles.link} href={`mailto:${SUPPORT_EMAIL}`}>
            {SUPPORT_EMAIL}
          </a>.
        </p>
      </LegalSection>
    </>
  );
}

function ContactPage() {
  return (
    <>
      <p style={styles.paragraph}>
        Need help with Free Clipping? Contact our support team.
      </p>

      <LegalSection title="Customer Support">
        <p>
          Email:{" "}
          <a style={styles.link} href={`mailto:${SUPPORT_EMAIL}`}>
            {SUPPORT_EMAIL}
          </a>
        </p>
        <p>
          For faster assistance, include your registered email address and
          a description of the issue.
        </p>
      </LegalSection>

      <LegalSection title="Payment Support">
        <p>
          If you have a payment or subscription issue, include your Razorpay
          payment ID or order ID. Do not send sensitive banking information,
          OTPs, card numbers or UPI PINs.
        </p>
      </LegalSection>

      <LegalSection title="Clip Generation Support">
        <p>
          If a video fails to process, tell us what happened and include the
          approximate time of the issue. Do not share passwords or private
          account credentials.
        </p>
      </LegalSection>
    </>
  );
}

export default function LegalPages() {
  const [activePage, setActivePage] = useState(() => {
    const hash = window.location.hash.replace("#", "");
    return pages[hash] ? hash : "";
  });

  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.replace("#", "");
      setActivePage(pages[hash] ? hash : "");
    };

    window.addEventListener("hashchange", handleHashChange);
    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  const openPage = (page) => {
    window.location.hash = page;
  };

  const goBack = () => {
    window.location.hash = "";
  };

  const renderPage = () => {
    switch (activePage) {
      case "terms":
        return <TermsPage />;
      case "privacy":
        return <PrivacyPage />;
      case "refund-policy":
        return <RefundPage />;
      case "contact":
        return <ContactPage />;
      default:
        return null;
    }
  };

  return (
    <>
      <footer style={styles.footer}>
       <div style={{ maxWidth: "700px", margin: "0 auto 18px" }}>
  <h3 style={{ color: "#a3e635" }}>About Free Clipping</h3>

  <p style={{ fontSize: "14px", lineHeight: 1.7 }}>
    Free Clipping helps creators turn supported YouTube videos into
    short-form vertical clips with automated clip generation, captions,
    previews and downloads.
  </p>

  <h3 style={{ color: "#a3e635", marginTop: "18px" }}>Our Plans</h3>

  <p style={{ fontSize: "14px", lineHeight: 1.8 }}>
    Free: ₹0 — 10 clips<br />
    Creator: ₹299 — 100 clips for 30 days<br />
    Pro Creator: ₹699 — 300 clips for 30 days
  </p>
</div>

<div>© {new Date().getFullYear()} Free Clipping. All rights reserved.</div>

        <div style={styles.footerLinks}>
          {Object.entries(pages).map(([key, page]) => (
            <a
              key={key}
              href={`#${key}`}
              onClick={(event) => {
                event.preventDefault();
                openPage(key);
              }}
              style={styles.link}
            >
              {page.title}
            </a>
          ))}
        </div>

        <p style={{ fontSize: "13px", marginTop: "15px" }}>
          Turn long videos into short-form content with Free Clipping.
        </p>
      </footer>

      {activePage && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            zIndex: 99999,
            overflowY: "auto",
            background: "#090b12",
          }}
        >
          <main style={styles.page}>
            <div style={styles.content}>
              <button onClick={goBack} style={styles.back}>
                ← Back to Free Clipping
              </button>

              <h1 style={styles.heading}>{pages[activePage].title}</h1>
              <p style={{ color: "#94a3b8", fontSize: "13px" }}>
                Last updated: {pages[activePage].updated}
              </p>

              {renderPage()}
            </div>
          </main>
        </div>
      )}
    </>
  );
}
