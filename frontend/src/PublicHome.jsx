
import {
  Scissors,
  Sparkles,
  Captions,
  Smartphone,
  ArrowRight,
  PlayCircle,
  CheckCircle2,
} from "lucide-react";

import "./PublicHome.css";

export default function PublicHome({ onLogin, onGetStarted }) {
  return (
    <div className="public-home">

      <header className="public-navbar">

        <a className="public-brand" href="/">
          <span className="public-brand-icon">
            <Scissors size={21} />
          </span>
          free<span>clipping</span>
        </a>

        <nav className="public-nav-links">
          <a href="#features">Features</a>
          <a href="#how-it-works">How it works</a>
        </nav>

        <div className="public-nav-actions">

          <button
            type="button"
            className="public-login"
            onClick={onLogin}
          >
            Login
          </button>

          <button
            type="button"
            className="public-cta small"
            onClick={onGetStarted}
          >
            Get started <ArrowRight size={16} />
          </button>

        </div>

      </header>

      <main>

        <section className="public-hero">

          <div className="public-hero-content">

            <div className="public-kicker">
              <Sparkles size={16} />
              YOUR VIDEO, READY FOR SHORT-FORM
            </div>

            <h1>
              Turn long YouTube videos into
              <span> short clips.</span>
            </h1>

            <p>
              Create engaging short-form videos from longer YouTube content.
              Choose your clips, add captions, and prepare videos for
              YouTube Shorts, Instagram Reels and TikTok.
            </p>

            <div className="public-hero-actions">

              <button
                type="button"
                className="public-cta"
                onClick={onGetStarted}
              >
                Start clipping for free
                <ArrowRight size={18} />
              </button>

              <a className="public-secondary" href="#how-it-works">
                <PlayCircle size={19} />
                See how it works
              </a>

            </div>

            <div className="public-trust-line">
              <CheckCircle2 size={16} />
              Start with the free plan
            </div>

          </div>

          <div className="public-hero-visual">

            <div className="public-preview-card">

              <div className="public-preview-top">
                <span className="public-preview-dot" />
                <span>YOUR NEXT SHORT</span>
              </div>

              <div className="public-video-preview">

                <div className="public-video-content">
                  <Sparkles size={34} />
                  <strong>Long video.</strong>
                  <strong className="public-highlight">
                    Short-form magic.
                  </strong>
                </div>

                <span className="public-video-tag">9:16 FORMAT</span>

              </div>

              <div className="public-preview-bottom">
                <span><Captions size={16} /> Captions</span>
                <span><Smartphone size={16} /> Vertical video</span>
              </div>

            </div>

          </div>

        </section>


        <section className="public-features" id="features">

          <div className="public-section-heading">
            <span className="public-kicker">WHAT YOU CAN DO</span>
            <h2>Everything you need to create short clips</h2>
            <p>
              A simple workflow to turn longer videos into short-form content.
            </p>
          </div>

          <div className="public-feature-grid">

            <article className="public-feature-card">
              <div className="public-feature-icon">
                <Scissors size={23} />
              </div>
              <h3>Generate short clips</h3>
              <p>
                Start with a YouTube video and generate multiple shorter clips.
              </p>
            </article>

            <article className="public-feature-card">
              <div className="public-feature-icon">
                <Captions size={23} />
              </div>
              <h3>Add captions</h3>
              <p>
                Enable captions to make your short videos easier to follow.
              </p>
            </article>

            <article className="public-feature-card">
              <div className="public-feature-icon">
                <Smartphone size={23} />
              </div>
              <h3>Vertical video format</h3>
              <p>
                Create 9:16 videos designed for Shorts, Reels and TikTok.
              </p>
            </article>

          </div>

        </section>


        <section className="public-how" id="how-it-works">

          <div className="public-section-heading">
            <span className="public-kicker">THREE SIMPLE STEPS</span>
            <h2>How FreeClipping works</h2>
          </div>

          <div className="public-steps">

            <article>
              <span>01</span>
              <h3>Paste your YouTube URL</h3>
              <p>Choose the video you want to turn into short clips.</p>
            </article>

            <article>
              <span>02</span>
              <h3>Choose your settings</h3>
              <p>Select the number of clips and whether you want captions.</p>
            </article>

            <article>
              <span>03</span>
              <h3>Generate and download</h3>
              <p>Generate your clips and download the videos you want to use.</p>
            </article>

          </div>

        </section>


        <section className="public-final-cta">

          <Sparkles size={25} />

          <h2>Your next short video starts here.</h2>

          <p>
            Get started with FreeClipping and create your first clips.
          </p>

          <button
            type="button"
            className="public-cta"
            onClick={onGetStarted}
          >
            Create your account <ArrowRight size={18} />
          </button>

        </section>

      </main>


      <footer className="public-footer">

        <a className="public-brand" href="/">
          <span className="public-brand-icon">
            <Scissors size={18} />
          </span>
          free<span>clipping</span>
        </a>

        <p>CREATE. CLIP. SHARE. REPEAT.</p>

      </footer>

    </div>
  );
}
