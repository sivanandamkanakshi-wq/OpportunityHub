import { useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

function Brand() {
  return (
    <Link className="brand" to="/" aria-label="OpportunityHub home">
      <span className="brand-mark" aria-hidden="true">
        <svg viewBox="0 0 24 24"><path d="M4 17l6-6 4 4 6-8" /><path d="M15 7h5v5" /></svg>
      </span>
      <span>Opportunity<span className="brand-accent">Hub</span></span>
    </Link>
  );
}

function SiteHeader() {
  const [menuOpen, setMenuOpen] = useState(false);
  const closeMenu = () => setMenuOpen(false);

  return (
    <header className="site-header">
      <nav className="navigation container" aria-label="Main navigation">
        <Brand />
        <button className="menu-toggle" type="button" aria-expanded={menuOpen}
          aria-controls="primary-menu" aria-label={menuOpen ? "Close navigation menu" : "Open navigation menu"}
          onClick={() => setMenuOpen((open) => !open)}>
          <span /><span /><span />
        </button>
        <div className={`nav-menu${menuOpen ? " is-open" : ""}`} id="primary-menu">
          <div className="nav-links">
            <NavLink className={({ isActive }) => `nav-link${isActive ? " active" : ""}`} to="/" end onClick={closeMenu}>Home</NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? " active" : ""}`} to="/about" onClick={closeMenu}>About</NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? " active" : ""}`} to="/#sources" onClick={closeMenu}>Opportunity Sources</NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? " active" : ""}`} to="/contact" onClick={closeMenu}>Contact</NavLink>
            <NavLink className={({ isActive }) => `nav-link${isActive ? " active" : ""}`} to="/student/login" onClick={closeMenu}>Login</NavLink>
          </div>
          <Link className="btn btn-primary btn-sm" to="/student/register" onClick={closeMenu}>Register</Link>
        </div>
      </nav>
    </header>
  );
}

function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="footer-main container">
        <div className="footer-about">
          <Brand />
          <p>A student-focused place to find internships, jobs, workshops and hackathons.</p>
        </div>
        <div className="footer-column">
          <h2>Explore</h2>
          <Link to="/#categories">Opportunity types</Link>
          <Link to="/#sources">Trusted source websites</Link>
          <Link to="/#how-it-works">How it works</Link>
        </div>
        <div className="footer-column">
          <h2>Account</h2>
          <Link to="/student/login">Student login</Link>
          <Link to="/student/register">Create an account</Link>
          <Link to="/admin/login">Admin login</Link>
        </div>
        <div className="footer-column">
          <h2>Contact</h2>
          <Link to="/contact">Contact us</Link>
          <a href="mailto:sivanandamkanakshi@gmail.com">sivanandamkanakshi@gmail.com</a>
          <a href="https://www.instagram.com/shivdarling5/" target="_blank" rel="noopener noreferrer">Instagram</a>
        </div>
      </div>
      <div className="container">
        <div className="footer-bottom">
          <p>&copy; {new Date().getFullYear()} OpportunityHub. All rights reserved.</p>
          <Link to="/">Back to home</Link>
        </div>
      </div>
    </footer>
  );
}

export function SiteLayout() {
  const location = useLocation();
  return (
    <>
      <SiteHeader />
      <Outlet key={`${location.pathname}${location.search}`} />
      <SiteFooter />
    </>
  );
}

export function Message({ children, type = "error" }) {
  if (!children) return null;
  return <p className={`form-message is-${type}`} role="status" aria-live="polite">{children}</p>;
}

export function PasswordInput({ id, label = "Password", value, onChange, autoComplete = "current-password", minLength, maxLength, placeholder }) {
  const [visible, setVisible] = useState(false);
  return (
    <>
      <label htmlFor={id}>{label}</label>
      <div className="password-field">
        <input id={id} name="password" type={visible ? "text" : "password"} value={value}
          onChange={onChange} autoComplete={autoComplete} minLength={minLength}
          maxLength={maxLength} placeholder={placeholder} required />
        <button className="password-toggle" type="button" aria-label={visible ? "Hide password" : "Show password"}
          aria-pressed={visible} aria-controls={id} onClick={() => setVisible((shown) => !shown)}>
          <svg className="password-eye" viewBox="0 0 24 24" aria-hidden="true">
            <path d="M2.5 12s3.4-6 9.5-6 9.5 6 9.5 6-3.4 6-9.5 6-9.5-6-9.5-6Z" /><circle cx="12" cy="12" r="2.7" />
          </svg>
          <svg className="password-eye-off" viewBox="0 0 24 24" aria-hidden="true">
            <path d="m3 3 18 18M10.6 6.2A10.7 10.7 0 0 1 12 6c6.1 0 9.5 6 9.5 6a17 17 0 0 1-3.1 3.8M6.2 6.3C3.8 7.8 2.5 12 2.5 12s3.4 6 9.5 6c1 0 1.9-.2 2.7-.5" />
            <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
          </svg>
        </button>
      </div>
    </>
  );
}

export function AuthShell({ title, intro, bullets, heading, lead, children }) {
  return (
    <main>
      <section className="auth-section">
        <div className="container">
          <div className="auth-card">
            <div className="auth-side">
              <h1>{title}</h1>
              <p>{intro}</p>
              <ul className="auth-points">
                {bullets.map((bullet) => (
                  <li key={bullet}><svg className="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12 5 5 9-10" /></svg><span>{bullet}</span></li>
                ))}
              </ul>
            </div>
            <div className="auth-main">
              <h2>{heading}</h2>
              <p className="auth-lead">{lead}</p>
              {children}
            </div>
          </div>
        </div>
      </section>
    </main>
  );
}
