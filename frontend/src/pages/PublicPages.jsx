import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { apiRequest, jsonOptions } from "../api.js";
import { AuthShell, Message, PasswordInput } from "../components/SiteLayout.jsx";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const OPPORTUNITY_TYPES = ["internship", "job", "workshop", "hackathon"];

function safeUrl(value) {
  try {
    const url = new URL(String(value));
    return url.protocol === "https:" || url.protocol === "http:" ? url.href : "";
  } catch {
    return "";
  }
}

function formatDeadline(value) {
  if (!value) return "No deadline listed";
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return "Deadline unavailable";
  return `Apply by ${new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric", year: "numeric" }).format(parsed)}`;
}

export function HomePage() {
  const sources = [
    { name: "Unstop", kind: "Internships · Jobs · Events · Scholarships", description: "Discover student-focused opportunities, competitions, hiring challenges and learning events.", url: "https://unstop.com/", label: "Explore Unstop", mark: "U" },
    { name: "AICTE Internship Portal", kind: "Internships", description: "Explore internship opportunities listed through the AICTE National Internship Portal.", url: "https://internship.aicte-india.org/", label: "Visit AICTE", mark: "A" },
    { name: "Devfolio", kind: "Hackathons", description: "Find developer-focused hackathons and build projects with student communities.", url: "https://devfolio.co/hackathons", label: "Explore hackathons", mark: "D" },
    { name: "Devpost", kind: "Hackathons · Challenges", description: "Discover online and global hackathons across software, AI and emerging technology.", url: "https://devpost.com/hackathons", label: "Browse Devpost", mark: "D" },
    { name: "National Scholarship Portal", kind: "Scholarships", description: "Check government scholarship schemes and application information from the official portal.", url: "https://scholarships.gov.in/", label: "Visit scholarship portal", mark: "S" },
    { name: "Company Career Pages", kind: "Jobs · Internships", description: "Always verify job and internship details on the employer's own careers website.", url: "https://www.google.com/search?q=official+company+careers+India", label: "Find career pages", mark: "C" }
  ];

  return (
    <main>
      <section className="hero" id="home">
        <div className="container hero-inner">
          <span className="kicker">Your next opportunity starts here</span>
          <h1>Discover opportunities. Build skills. Shape your future.</h1>
          <p className="lead">OpportunityHub brings internships, jobs, workshops, hackathons and scholarships into one organised student space. Create your free account to explore opportunities and keep track of your next steps.</p>
          <div className="hero-actions">
            <Link className="btn btn-primary" to="/student/register">Create your free account</Link>
            <Link className="btn btn-outline" to="/student/login">Student login</Link>
          </div>
          <div className="hero-trustline"><span className="trust-dot" /> One place for your next learning and career step</div>
        </div>
      </section>

      <section className="section section-soft" id="categories" aria-labelledby="categories-title">
        <div className="container">
          <div className="section-head center">
            <span className="kicker">What you can discover</span>
            <h2 id="categories-title">Opportunities for every next step</h2>
            <p>Explore five opportunity types after creating your student account.</p>
          </div>
          <div className="grid-3 home-category-grid">
            <article className="card home-category-card"><span className="home-category-icon">↗</span><h3>Internships</h3><p>Build practical experience and strengthen your skills.</p></article>
            <article className="card home-category-card"><span className="home-category-icon">⌁</span><h3>Jobs</h3><p>Discover roles that can help you begin your career.</p></article>
            <article className="card home-category-card"><span className="home-category-icon">✦</span><h3>Workshops</h3><p>Learn tools, technologies and ideas from experts.</p></article>
            <article className="card home-category-card"><span className="home-category-icon">⚡</span><h3>Hackathons</h3><p>Build solutions, collaborate and challenge yourself.</p></article>
            <article className="card home-category-card"><span className="home-category-icon">◇</span><h3>Scholarships</h3><p>Find financial-support opportunities for your education.</p></article>
          </div>
        </div>
      </section>

      <section className="section" id="how-it-works" aria-labelledby="how-title">
        <div className="container">
          <div className="section-head center"><span className="kicker">Simple to get started</span><h2 id="how-title">Your journey in three steps</h2><p>A student account unlocks your personal opportunity workspace.</p></div>
          <div className="grid-3">
            <article className="card"><span className="step-number">1</span><h3>Create your account</h3><p>Register with your details to access the student platform.</p></article>
            <article className="card"><span className="step-number">2</span><h3>Explore your dashboard</h3><p>Browse available internships, jobs, workshops, hackathons and scholarships.</p></article>
            <article className="card"><span className="step-number">3</span><h3>Save and track</h3><p>Keep opportunities organised and track your applications and event registrations.</p></article>
          </div>
        </div>
      </section>

      <section className="section section-soft" id="sources" aria-labelledby="sources-title">
        <div className="container">
          <div className="section-head">
            <span className="kicker">Useful platforms</span>
            <h2 id="sources-title">Where can you find opportunities?</h2>
            <p>Explore these platforms for original listings. Always review eligibility, deadlines and application details on the source website.</p>
          </div>
          <div className="source-grid">
            {sources.map((source) => (
              <article className="card source-card" key={source.name}>
                <div className="source-card-top"><span className="source-mark">{source.mark}</span><span className="source-kind">{source.kind}</span></div>
                <h3>{source.name}</h3>
                <p>{source.description}</p>
                <a href={source.url} target="_blank" rel="noopener noreferrer">{source.label} <span aria-hidden="true">↗</span></a>
              </article>
            ))}
          </div>
          <p className="source-note">OpportunityHub is an independent student platform. External websites are operated by their respective organisations.</p>
        </div>
      </section>

      <section className="section"><div className="container"><div className="cta-band">
        <div><h2>Your next opportunity is one step away.</h2><p>Create an account to access the OpportunityHub student dashboard.</p></div>
        <Link className="btn btn-primary" to="/student/register">Register now</Link>
      </div></div></section>
    </main>
  );
}

export function AboutPage() {
  return (
    <main>
      <section className="page-hero"><div className="container">
        <span className="kicker">About us</span>
        <h1>Helping students find what's next</h1>
        <p>OpportunityHub brings early-career opportunities together in one student-focused platform, so finding the right next step is simple.</p>
        <div className="hero-actions"><Link className="btn btn-primary" to="/student/register">Get started</Link><Link className="btn btn-outline" to="/contact">Contact us</Link></div>
      </div></section>
      <section className="section"><div className="container">
        <div className="section-head center"><h2>What you can do</h2><p>Everything you need to discover and manage opportunities.</p></div>
        <div className="grid-3">
          <article className="card"><span className="icon-box">⌕</span><h3>Explore</h3><p>Browse internships, jobs, workshops and hackathons in one place.</p></article>
          <article className="card"><span className="icon-box">▣</span><h3>Save</h3><p>Keep the opportunities you care about together and come back to them.</p></article>
          <article className="card"><span className="icon-box">▤</span><h3>Track</h3><p>Follow your applications and event registrations from your dashboard.</p></article>
        </div>
      </div></section>
      <section className="section section-soft"><div className="container"><div className="cta-band">
        <div><h2>Ready to see what's possible?</h2><p>Create your student account and start exploring.</p></div>
        <Link className="btn btn-primary" to="/student/register">Create an account</Link>
      </div></div></section>
    </main>
  );
}

export function ContactPage() {
  const [message, setMessage] = useState("");
  function submit(event) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name") || "").trim();
    const email = String(data.get("email") || "").trim();
    const subject = String(data.get("subject") || "").trim();
    const text = String(data.get("message") || "").trim();
    setMessage("Opening your email app. Your message is sent only when you confirm.");
    window.location.assign(`mailto:sivanandamkanakshi@gmail.com?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(`From: ${name} <${email}>\n\n${text}`)}`);
  }

  return (
    <main>
      <section className="page-hero"><div className="container"><span className="kicker">Contact</span><h1>Get in touch</h1><p>Questions, feedback or ideas? Reach out and we'll get back to you.</p></div></section>
      <section className="section" aria-label="Contact details and form"><div className="container contact-layout">
        <div><h2>Contact details</h2><p className="contact-lead">Choose the way that suits you best.</p>
          <a className="contact-method" href="tel:9677916223"><span className="icon-box">☎</span><span><small>Phone</small><strong>9677916223</strong></span></a>
          <a className="contact-method" href="mailto:sivanandamkanakshi@gmail.com"><span className="icon-box">✉</span><span><small>Email</small><strong>sivanandamkanakshi@gmail.com</strong></span></a>
          <a className="contact-method" href="https://www.instagram.com/shivdarling5/" target="_blank" rel="noopener noreferrer"><span className="icon-box">◎</span><span><small>Instagram</small><strong>@shivdarling5</strong></span></a>
        </div>
        <div className="card"><h2>Send a message</h2><p className="contact-lead">Your message opens in your email app and is sent only when you confirm.</p>
          <form className="contact-form" onSubmit={submit}>
            <div className="contact-field-row">
              <div><label htmlFor="contact-name">Full name</label><input id="contact-name" name="name" type="text" placeholder="Your name" autoComplete="name" required /></div>
              <div><label htmlFor="contact-email">Email address</label><input id="contact-email" name="email" type="email" placeholder="you@example.com" autoComplete="email" required /></div>
            </div>
            <label htmlFor="contact-subject">Subject</label><input id="contact-subject" name="subject" type="text" placeholder="How can we help?" required />
            <label htmlFor="contact-message">Message</label><textarea id="contact-message" name="message" rows="5" placeholder="Write your message" required />
            <button className="btn btn-primary btn-block" type="submit">Send message</button>
            <Message type="success">{message}</Message>
          </form>
        </div>
      </div></section>
    </main>
  );
}

export function StudentLoginPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState(searchParams.get("registration") === "success" ? "Account created. You can now sign in." : "");
  const [messageType, setMessageType] = useState("success");
  const [submitting, setSubmitting] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setMessage("");
    if (!EMAIL_PATTERN.test(email.trim())) return setMessageType("error"), setMessage("Please enter a valid email address.");
    setSubmitting(true);
    try {
      await apiRequest("/students/login", jsonOptions({ email: email.trim(), password }));
      navigate("/student/dashboard");
    } catch (error) {
      setMessageType("error");
      setMessage(error instanceof Error ? error.message : "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell title="Welcome back" intro="Sign in to continue exploring opportunities."
      bullets={["Browse internships, jobs, workshops and hackathons", "Save opportunities to revisit later", "Track applications and registrations in one place"]}
      heading="Student login" lead="Enter your details to access your dashboard.">
      <Message type={messageType}>{message}</Message>
      <form onSubmit={submit}>
        <label htmlFor="student-email">Email address</label>
        <input id="student-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" autoComplete="email" required />
        <PasswordInput id="student-password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" />
        <button className="btn btn-primary btn-block" type="submit" disabled={submitting}>{submitting ? "Signing in…" : "Log in"}</button>
      </form>
      <p className="auth-note">New to OpportunityHub? <Link to="/student/register">Create a student account</Link></p>
      <p className="auth-note">Managing the platform? <Link to="/admin/login">Admin login</Link></p>
    </AuthShell>
  );
}

export function StudentRegistrationPage() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ full_name: "", email: "", college_name: "", password: "" });
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const update = (key) => (event) => setForm((current) => ({ ...current, [key]: event.target.value }));

  async function submit(event) {
    event.preventDefault();
    setMessage("");
    if (!form.full_name.trim()) return setMessage("Please enter your full name.");
    if (!EMAIL_PATTERN.test(form.email.trim())) return setMessage("Please enter a valid email address.");
    if (form.password.length < 12 || form.password.length > 128) return setMessage("Password must be between 12 and 128 characters.");
    if (!form.college_name.trim()) return setMessage("Please enter your college name.");

    setSubmitting(true);
    try {
      await apiRequest("/students/register", jsonOptions({ ...form, full_name: form.full_name.trim(), email: form.email.trim(), college_name: form.college_name.trim() }));
      navigate("/student/login?registration=success");
    } catch (error) {
      setMessage(error?.status === 409
        ? "An account with this email already exists. Try signing in instead."
        : error instanceof Error ? error.message : "Registration failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell title="Create your account" intro="Join OpportunityHub and start discovering opportunities that fit you."
      bullets={["Free for students", "Save and track opportunities", "Your password is securely hashed"]}
      heading="Student registration" lead="It only takes a minute.">
      <form onSubmit={submit}>
        <label htmlFor="registration-name">Full name</label>
        <input id="registration-name" value={form.full_name} onChange={update("full_name")} placeholder="Your name" autoComplete="name" maxLength={120} required />
        <label htmlFor="registration-email">Email address</label>
        <input id="registration-email" type="email" value={form.email} onChange={update("email")} placeholder="you@example.com" autoComplete="email" maxLength={254} required />
        <label htmlFor="registration-college">College name</label>
        <input id="registration-college" value={form.college_name} onChange={update("college_name")} placeholder="Your college or university" autoComplete="organization" maxLength={200} required />
        <PasswordInput id="registration-password" value={form.password} onChange={update("password")} autoComplete="new-password" minLength={12} maxLength={128} placeholder="12 to 128 characters" />
        <button className="btn btn-primary btn-block" type="submit" disabled={submitting}>{submitting ? "Creating account…" : "Create account"}</button>
        <Message>{message}</Message>
      </form>
      <p className="auth-note">Already registered? <Link to="/student/login">Go to student login</Link></p>
    </AuthShell>
  );
}

export function AdminLoginPage() {
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    apiRequest("/admin/me", { cache: "no-store" }).then(() => {
      if (active) navigate("/admin/dashboard", { replace: true });
    }).catch((error) => {
      if (active && error?.status !== 401) setMessage(error.message);
    });
    return () => { active = false; };
  }, [navigate]);

  async function submit(event) {
    event.preventDefault();
    setMessage("");
    if (!EMAIL_PATTERN.test(email.trim())) return setMessage("Please enter a valid administrator email address.");
    if (password.length < 10 || password.length > 128) return setMessage("Password must be between 10 and 128 characters.");
    setSubmitting(true);
    try {
      await apiRequest("/admin/login", jsonOptions({ email: email.trim(), password }));
      navigate("/admin/dashboard");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Admin sign in failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell title="Administrator access" intro="Manage listings and keep the platform accurate and up to date."
      bullets={["Add, edit and remove opportunities", "View registered students", "Monitor recent platform activity"]}
      heading="Admin login" lead="Sign in to the admin workspace.">
      <p className="notice"><strong>Owner-only access.</strong> The administrator account is created by the site owner. There is no public admin registration.</p>
      <form onSubmit={submit}>
        <label htmlFor="admin-email">Administrator email</label>
        <input id="admin-email" type="email" value={email} onChange={(event) => setEmail(event.target.value)} placeholder="admin@example.com" autoComplete="username" required />
        <PasswordInput id="admin-password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} maxLength={128} placeholder="Enter your password" />
        <button className="btn btn-primary btn-block" type="submit" disabled={submitting}>{submitting ? "Signing in…" : "Log in"}</button>
      </form>
      <Message>{message}</Message>
      <p className="auth-note">Looking for internships? <Link to="/student/login">Go to student login</Link></p>
    </AuthShell>
  );
}
