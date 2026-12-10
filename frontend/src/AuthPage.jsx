
import { useState } from "react";
import { useAuth } from "./AuthContext";

import {
  Scissors,
  Mail,
  Lock,
  User,
  ArrowRight,
  LoaderCircle,
  Sparkles,
  Eye,
  EyeOff,
  ShieldCheck,
  ArrowLeft,
} from "lucide-react";

export default function AuthPage({ onBack }) {
  const { login, register } = useAuth();

  const [isRegister, setIsRegister] = useState(false);

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (isRegister && !name.trim()) {
      setError("Please enter your name.");
      return;
    }

    if (isRegister && password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (password.length < 8) {
      setError("Password must contain at least 8 characters.");
      return;
    }

    setLoading(true);

    try {
      if (isRegister) {
        await register(
          name.trim(),
          email.trim(),
          password
        );
      } else {
        await login(
          email.trim(),
          password
        );
      }
    } catch (err) {
      setError(err.message || "Authentication failed.");
    } finally {
      setLoading(false);
    }
  }

  function switchMode() {
    setIsRegister((previous) => !previous);
    setError("");
    setPassword("");
    setConfirmPassword("");
    setShowPassword(false);
  }

  return (
    <div className="auth-page">

      <div className="auth-glow auth-glow-one" />
      <div className="auth-glow auth-glow-two" />

      <header className="auth-navbar">

        <a className="brand auth-brand" href="/">
          <span className="brand-mark">
            <Scissors size={20} />
          </span>

          <span>
            free<span className="brand-accent">clipping</span>
          </span>
        </a>

        <div className="auth-nav-right">
          Creator workspace
          <ShieldCheck size={17} />
        </div>

      </header>

      <main className="auth-main">

        <div className="auth-card">

          {onBack && (
            <button
              type="button"
              className="auth-back-button"
              onClick={onBack}
            >
              <ArrowLeft size={16} />
              Back to home
            </button>
          )}

          <div className="auth-icon">
            <Sparkles size={25} />
          </div>

          <div className="section-kicker">
            CREATOR ACCOUNT
          </div>

          <h1 className="auth-title">
            {isRegister
              ? "Create your account"
              : "Welcome back"}
          </h1>

          <p className="auth-description">
            {isRegister
              ? "Join Free Clipping and turn your long videos into amazing short clips."
              : "Login to continue creating amazing video clips."}
          </p>

          <form onSubmit={handleSubmit}>

            {isRegister && (
              <div className="auth-field">
                <label htmlFor="auth-name">
                  Full name
                </label>

                <div className="auth-input">
                  <User size={18} />

                  <input
                    id="auth-name"
                    type="text"
                    placeholder="Enter your name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    autoComplete="name"
                    required
                  />
                </div>
              </div>
            )}

            <div className="auth-field">
              <label htmlFor="auth-email">
                Email address
              </label>

              <div className="auth-input">
                <Mail size={18} />

                <input
                  id="auth-email"
                  type="email"
                  placeholder="Enter your email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  autoComplete="email"
                  required
                />
              </div>
            </div>

            <div className="auth-field">
              <label htmlFor="auth-password">
                Password
              </label>

              <div className="auth-input">
                <Lock size={18} />

                <input
                  id="auth-password"
                  type={showPassword ? "text" : "password"}
                  placeholder="Enter your password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete={
                    isRegister ? "new-password" : "current-password"
                  }
                  required
                />

                <button
                  type="button"
                  className="password-toggle"
                  onClick={() => setShowPassword(!showPassword)}
                  aria-label="Toggle password visibility"
                >
                  {showPassword
                    ? <EyeOff size={17} />
                    : <Eye size={17} />}
                </button>
              </div>
            </div>

            {isRegister && (
              <div className="auth-field">
                <label htmlFor="auth-confirm">
                  Confirm password
                </label>

                <div className="auth-input">
                  <Lock size={18} />

                  <input
                    id="auth-confirm"
                    type="password"
                    placeholder="Confirm your password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    autoComplete="new-password"
                    required
                  />
                </div>
              </div>
            )}

            {error && (
              <div className="auth-error" role="alert">
                {error}
              </div>
            )}

            <button
              type="submit"
              className="generate-button auth-submit"
              disabled={loading}
            >
              {loading ? (
                <>
                  <LoaderCircle className="spin" size={19} />
                  Please wait...
                </>
              ) : (
                <>
                  {isRegister
                    ? "Create account"
                    : "Login to workspace"}

                  <ArrowRight size={18} />
                </>
              )}
            </button>

          </form>

          <div className="auth-switch">
            <span>
              {isRegister
                ? "Already have an account?"
                : "Don't have an account?"}
            </span>

            <button type="button" onClick={switchMode}>
              {isRegister ? "Login" : "Sign up"}
            </button>
          </div>

          <div className="auth-security">
            <ShieldCheck size={15} />
            Your account credentials are securely processed.
          </div>

        </div>

        <p className="auth-bottom-text">
          CREATE. CLIP. SHARE. REPEAT.
        </p>

      </main>

    </div>
  );
}
