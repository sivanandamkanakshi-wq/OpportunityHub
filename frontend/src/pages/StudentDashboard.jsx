import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, formatDate, initialsFor, jsonOptions } from "../api.js";

function OpportunityCard({ item, saved, participation, onAction }) {
  let applicationUrl = "";
  try {
    const candidate = new URL(String(item.application_url));
    if (candidate.protocol === "http:" || candidate.protocol === "https:") applicationUrl = candidate.href;
  } catch {
    applicationUrl = "";
  }
  const sameLocation = String(item.location || "").trim().toLowerCase() === String(item.work_mode || "").trim().toLowerCase();
  const isRegistration = item.opportunity_type === "workshop" || item.opportunity_type === "hackathon";

  return (
    <article className="opp-card">
      <div className="opp-top">
        <span className="badge">{item.opportunity_type}{item.season && item.season !== "any" ? ` · ${item.season}` : ""}</span>
        <button className={`save-button${saved ? " is-saved" : ""}`} type="button" aria-pressed={saved}
          onClick={() => onAction(saved ? "unsave" : "save", item.id)}>{saved ? "Saved" : "Save"}</button>
      </div>
      <h3>{item.title}</h3>
      <p className="opp-company">{item.company_name}</p>
      <p className="opp-desc">{item.description}</p>
      <div className="opp-meta"><span>{item.location}</span>{!sameLocation && <span>{item.work_mode}</span>}<span>{item.category}</span></div>
      <div className="opp-actions">
        {participation
          ? <button className="btn btn-outline btn-sm" type="button" disabled>{isRegistration ? "Registered" : "Application tracked"}</button>
          : <button className="btn btn-primary btn-sm" type="button" onClick={() => onAction(isRegistration ? "register" : "apply", item.id)}>{isRegistration ? "Register" : "Apply"}</button>}
        {applicationUrl && <a href={applicationUrl} target="_blank" rel="noopener noreferrer">Details</a>}
      </div>
    </article>
  );
}

function StudentSidebar({ student, open, onClose, onLogout, loggingOut }) {
  const name = student?.full_name || "Student";
  return (
    <>
      <div className={`sidebar-backdrop${open ? " is-visible" : ""}`} onClick={onClose} />
      <aside className={`sidebar${open ? " is-open" : ""}`} aria-label="Student navigation">
        <Link className="brand" to="/" aria-label="OpportunityHub home"><span className="brand-mark"><svg viewBox="0 0 24 24"><path d="M4 17l6-6 4 4 6-8" /><path d="M15 7h5v5" /></svg></span><span>Opportunity<span className="brand-accent">Hub</span></span></Link>
        <p className="sidebar-label">Student workspace</p>
        <nav className="sidebar-nav">
          <a className="sidebar-link is-active" href="#overview" onClick={onClose}>Overview</a>
          <a className="sidebar-link" href="#discover" onClick={onClose}>Discover</a>
          <a className="sidebar-link" href="#saved" onClick={onClose}>Saved</a>
          <a className="sidebar-link" href="#applications" onClick={onClose}>Applications</a>
          <a className="sidebar-link" href="#registrations" onClick={onClose}>Registrations</a>
          <a className="sidebar-link" href="#career-profile" onClick={onClose}>Career Profile</a>
          <a className="sidebar-link" href="#career-skills" onClick={onClose}>Required Skills</a>
          <a className="sidebar-link" href="#smart-matches" onClick={onClose}>Smart Matches</a>
          <a className="sidebar-link" href="#career-roadmap" onClick={onClose}>Career Roadmap</a>
          <a className="sidebar-link" href="#profile" onClick={onClose}>Account</a>
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-profile">
          <span className="avatar" aria-hidden="true">{initialsFor(name, "S")}</span>
          <span><strong>{name}</strong><small>Student account</small></span>
        </div>
        <button className="sidebar-logout" type="button" onClick={onLogout} disabled={loggingOut}>Log out</button>
        <Link className="sidebar-help" to="/contact">Need help? Contact us</Link>
      </aside>
    </>
  );
}


function CareerGrowthPanel() {
  const emptyProfile = { education: "", graduation_year: "", skills: "", interests: "",
    career_goal: "", portfolio_url: "", linkedin_url: "" };
  const [profile, setProfile] = useState(emptyProfile);
  const [matches, setMatches] = useState([]);
  const [roadmap, setRoadmap] = useState({ items: [], completed: 0, total: 0 });
  const [careerSkills, setCareerSkills] = useState({ skills: [], supported: false, career_goal: "", completed: 0, total: 0 });
  const [savingProfile, setSavingProfile] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const refreshCareerData = useCallback(async () => {
    try {
      const [p, m, r, cs] = await Promise.all([
        apiRequest("/students/career-profile"),
        apiRequest("/students/matches"),
        apiRequest("/students/roadmap"),
        apiRequest("/students/career-skills")
      ]);
      setProfile({ ...emptyProfile, ...p.profile });
      setMatches(m.matches || []);
      setRoadmap({ items: r.items || [], completed: r.completed || 0, total: r.total || 0 });
      setCareerSkills({ skills: [], ...cs });
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load career tools.");
    }
  }, []);
  useEffect(() => { refreshCareerData(); }, [refreshCareerData]);

  async function saveProfile(event) {
    event.preventDefault();
    setSavingProfile(true); setNotice(""); setError("");
    try {
      await apiRequest("/students/career-profile", jsonOptions(profile, "PUT"));
      await refreshCareerData();
      setNotice("Career profile saved. Your opportunity matches have been refreshed.");
    } catch (e) { setError(e instanceof Error ? e.message : "Could not save profile."); }
    finally { setSavingProfile(false); }
  }

  async function toggleRoadmap(item) {
    try {
      await apiRequest(`/students/roadmap/${item.key}`, jsonOptions({ completed: !item.completed }, "PUT"));
      const result = await apiRequest("/students/roadmap");
      setRoadmap({ items: result.items || [], completed: result.completed || 0, total: result.total || 0 });
    } catch (e) { setError(e instanceof Error ? e.message : "Could not update roadmap."); }
  }

  return <>
    <section className="panel career-panel" id="career-profile">
      <div className="panel-head"><div><h2>Career profile</h2><p className="panel-note">Add your skills and goals to get relevant opportunity suggestions.</p></div></div>
      {notice && <p className="inline-message is-success" role="status">{notice}</p>}
      {error && <p className="inline-message is-error" role="alert">{error}</p>}
      <form className="career-form" onSubmit={saveProfile}>
        <label>Education<input value={profile.education} maxLength="120" placeholder="e.g. B.Tech Computer Science" onChange={e => setProfile({...profile, education:e.target.value})}/></label>
        <label>Graduation year<input value={profile.graduation_year} maxLength="4" inputMode="numeric" placeholder="e.g. 2027" onChange={e => setProfile({...profile, graduation_year:e.target.value})}/></label>
        <label>Skills <small>Separate with commas</small><textarea value={profile.skills} maxLength="1000" rows="2" placeholder="Python, Flask, React, SQL" onChange={e => setProfile({...profile, skills:e.target.value})}/></label>
        <label>Interests <small>Separate with commas</small><textarea value={profile.interests} maxLength="600" rows="2" placeholder="Web development, AI, data analytics" onChange={e => setProfile({...profile, interests:e.target.value})}/></label>
        <label>
  Career Domain
  <select
    value={profile.career_goal}
    onChange={e => setProfile({
      ...profile,
      career_goal: e.target.value
    })}
  >
    <option value="">Select your career domain</option>
    <option value="Full Stack Developer">Full Stack Development</option>
    <option value="Frontend Developer">Frontend Development</option>
    <option value="Backend Developer">Backend Development</option>
    <option value="Data Analyst">Data Analytics</option>
    <option value="AI Engineer">AI & Machine Learning</option>
    <option value="Cybersecurity">Cybersecurity</option>
    <option value="Cloud Computing">Cloud Computing</option>
    <option value="UI UX Designer">UI/UX Design</option>
    <option value="Mobile App Developer">Mobile App Development</option>
    <option value="DevOps Engineer">DevOps Engineering</option>
  </select>
</label>
        <label>Portfolio URL<input type="url" value={profile.portfolio_url} placeholder="https://" onChange={e => setProfile({...profile, portfolio_url:e.target.value})}/></label>
        <label>LinkedIn URL<input type="url" value={profile.linkedin_url} placeholder="https://" onChange={e => setProfile({...profile, linkedin_url:e.target.value})}/></label>
        <div className="career-form-action"><button className="btn btn-primary" disabled={savingProfile}>{savingProfile ? "Saving…" : "Save career profile"}</button></div>
      </form>
    </section>


    <section className="panel" id="career-skills">
      <div className="panel-head"><div><h2>Required skills for your career</h2><p className="panel-note">Choose a career goal in your profile. Skill requirements are suggested automatically; update each status as you learn.</p></div><span className="count">{careerSkills.completed}/{careerSkills.total}</span></div>
      {!careerSkills.supported
        ? <div className="empty-state"><h3>Select a<p>Select your preferred career domain in Career Profile
to automatically discover its required skills.</p> supported career goal</h3></div>
        : <>
          <p className="panel-note">Career path: <strong>{careerSkills.career_goal}</strong></p>
          <div className="roadmap-progress"><span style={{width: `${careerSkills.total ? careerSkills.completed / careerSkills.total * 100 : 0}%`}} /></div>
          <div className="roadmap-list">{careerSkills.skills.map((skill, index) => <div className="roadmap-item" key={skill.key}>
            <span className="roadmap-number">{String(index + 1).padStart(2,"0")}</span>
            <span className="roadmap-copy"><strong>{skill.name}</strong><small>{skill.detail}</small></span>
            <select aria-label={`${skill.name} progress`} value={skill.status} onChange={async e => {
              const status = e.target.value;
              setCareerSkills(current => ({...current, skills: current.skills.map(x => x.key === skill.key ? {...x, status} : x), completed: current.skills.filter(x => x.key === skill.key ? status === "completed" : x.status === "completed").length}));
              try { await apiRequest(`/students/career-skills/${skill.key}`, jsonOptions({status}, "PUT")); }
              catch (error) { setError(error.message || "Could not save skill progress."); refreshCareerData(); }
            }}>
              <option value="beginner">Beginner</option><option value="learning">Learning</option><option value="completed">Completed</option>
            </select>
          </div>)}</div>
        </>}
    </section>

    <section className="panel" id="smart-matches">
      <div className="panel-head"><div><h2>Recommended for you</h2><p className="panel-note">Matches are calculated from your saved career profile and current listings.</p></div><span className="count">{matches.length}</span></div>
      {!profile.skills && !profile.interests && !profile.career_goal
        ? <div className="empty-state"><h3>Build your career profile first</h3><p>Add skills, interests or a career goal above to see relevant opportunities here.</p></div>
        : matches.length
          ? <div className="opportunity-grid">{matches.map(item => <article className="opp-card" key={item.id}><div className="opp-top"><span className="badge">{item.opportunity_type}</span><span className="badge">{item.match_score}% keyword match</span></div><h3>{item.title}</h3><p className="opp-company">{item.company_name}</p><p className="opp-desc">{item.description}</p><div className="opp-meta"><span>{item.location}</span><span>{item.work_mode}</span></div>{item.application_url && <a href={item.application_url} target="_blank" rel="noopener noreferrer">View original opportunity</a>}</article>)}</div>
          : <div className="empty-state"><h3>No matching opportunities yet</h3><p>Try adding more skills or interests. New verified listings can appear here when they match.</p></div>}
    </section>

    <section className="panel" id="career-roadmap">
      <div className="panel-head"><div><h2>Full-stack developer roadmap</h2><p className="panel-note">A learning checklist you control. Progress is saved to your account.</p></div><span className="count">{roadmap.completed}/{roadmap.total}</span></div>
      <div className="roadmap-progress"><span style={{width: `${roadmap.total ? roadmap.completed / roadmap.total * 100 : 0}%`}} /></div>
      <div className="roadmap-list">{roadmap.items.map((item, index) => <label className={`roadmap-item${item.completed ? " is-complete" : ""}`} key={item.key}><input type="checkbox" checked={item.completed} onChange={() => toggleRoadmap(item)}/><span className="roadmap-number">{String(index + 1).padStart(2,"0")}</span><span className="roadmap-copy"><strong>{item.title}</strong><small>{item.detail}</small></span><span className="roadmap-state">{item.completed ? "Completed" : "Mark complete"}</span></label>)}</div>
    </section>
  </>;
}


export default function StudentDashboard() {
  const navigate = useNavigate();
  const [data, setData] = useState(null);
  const [selectedType, setSelectedType] = useState("");
  const [selectedSeason, setSelectedSeason] = useState("");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [message, setMessage] = useState("");
  const [messageType, setMessageType] = useState("error");
  const [loading, setLoading] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    document.body.classList.add("dashboard-body");
    return () => document.body.classList.remove("dashboard-body");
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const query = new URLSearchParams();
      if (selectedType) query.set("type", selectedType);
      if (selectedSeason) query.set("season", selectedSeason);
      if (selectedCategory) query.set("category", selectedCategory);
      if (search) query.set("q", search);
      const suffix = query.toString() ? `?${query}` : "";
      const result = await apiRequest(`/students/dashboard${suffix}`);
      setData(result);
      setMessage("");
      return true;
    } catch (error) {
      if (error?.status === 401) {
        navigate("/student/login", { replace: true });
        return false;
      }
      setMessage(`Could not load your dashboard: ${error instanceof Error ? error.message : String(error)}`);
      setMessageType("error");
      return false;
    } finally {
      setLoading(false);
    }
  }, [navigate, search, selectedCategory, selectedType, selectedSeason]);

  useEffect(() => { loadDashboard(); }, [loadDashboard]);

  const savedIds = useMemo(() => new Set((data?.saved_opportunities || []).map((item) => item.id)), [data]);
  const appliedIds = useMemo(() => new Set((data?.applications || []).map((item) => item.opportunity_id)), [data]);
  const registeredIds = useMemo(() => new Set((data?.registrations || []).map((item) => item.opportunity_id)), [data]);

  async function handleAction(action, id) {
    setMessage("");
    let successMessage;
    try {
      if (action === "save") {
        await apiRequest("/students/saved", jsonOptions({ opportunity_id: id }));
        successMessage = "Opportunity saved.";
      } else if (action === "unsave") {
        await apiRequest(`/students/saved/${id}`, { method: "DELETE" });
        successMessage = "Removed from saved opportunities.";
      } else if (action === "apply") {
        await apiRequest("/students/applications", jsonOptions({ opportunity_id: id }));
        successMessage = "Application added to My applications.";
      } else if (action === "register") {
        await apiRequest("/students/registrations", jsonOptions({ opportunity_id: id }));
        successMessage = "Registration added to My registrations.";
      }
      if (await loadDashboard()) {
        setMessageType("success");
        setMessage(successMessage);
      }
    } catch (error) {
      if (error?.status === 401) return navigate("/student/login", { replace: true });
      setMessageType("error");
      setMessage(error instanceof Error ? error.message : String(error));
    }
  }

  async function logout() {
    setLoggingOut(true);
    try {
      await apiRequest("/students/logout", { method: "POST" });
      navigate("/student/login", { replace: true });
    } catch (error) {
      setMessageType("error");
      setMessage(`Sign out failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setLoggingOut(false);
    }
  }

  const student = data?.student || {};
  const firstName = student.full_name?.trim().split(/\s+/)[0] || "there";

  return (
    <div className="app">
      <StudentSidebar student={student} open={sidebarOpen} onClose={() => setSidebarOpen(false)} onLogout={logout} loggingOut={loggingOut} />
      <div className="main">
        <header className="topbar">
          <button className="menu-btn" type="button" aria-expanded={sidebarOpen} aria-label="Open navigation" onClick={() => setSidebarOpen((open) => !open)}><span /><span /><span /></button>
          <form className="topbar-search" role="search" onSubmit={(event) => { event.preventDefault(); setSearch(searchInput.trim()); document.querySelector("#discover")?.scrollIntoView({ behavior: "smooth" }); }}>
            <input type="search" value={searchInput} onChange={(event) => setSearchInput(event.target.value)} placeholder="Search opportunities" aria-label="Search opportunities" />
            <button className="btn btn-primary" type="submit">Search</button>
          </form>
          <div className="topbar-user"><span><strong>{student.full_name || "Student"}</strong><small>Student</small></span><span className="avatar">{initialsFor(student.full_name, "S")}</span></div>
        </header>

        <main className="content" id="overview">
          <section className="welcome"><div><h1>Welcome back, {firstName}</h1><p>Explore opportunities, save your favourites, and track your applications and registrations.</p></div><a className="btn btn-primary" href="#discover">Explore opportunities</a></section>
          {message && <p className={`inline-message is-${messageType}`} role="status" aria-live="polite">{message}</p>}

          <section className="panel" id="discover" aria-labelledby="discover-title">
            <div className="panel-head"><h2 id="discover-title">Explore opportunities</h2><p className="panel-note">{loading ? "Loading opportunities…" : `${data?.opportunities?.length || 0} ${(data?.opportunities?.length || 0) === 1 ? "listing" : "listings"} found`}</p></div>
            <div className="chip-row" role="group" aria-label="Filter opportunities by type">
              {[["", "", "All"], ["internship", "", "Internships"], ["internship", "summer", "Summer internships"], ["internship", "winter", "Winter internships"], ["job", "", "Jobs"], ["workshop", "", "Workshops"], ["hackathon", "", "Hackathons"], ["scholarship", "", "Scholarships (legacy)"]].map(([value, season, label]) => {
                const isSelected = selectedType === value && selectedSeason === season;
                return (
                  <button className={`chip${isSelected ? " is-selected" : ""}`} type="button" key={`${value}-${season}`}
                    aria-pressed={isSelected} onClick={() => { setSelectedType(value); setSelectedSeason(season); }}>{label}</button>
                );
              })}
            </div>
            <div className="filters" style={{ gridTemplateColumns: "minmax(220px, 320px)" }}>
              <label className="sr-only" htmlFor="student-category-filter">Filter by category</label>
              <select id="student-category-filter" value={selectedCategory} onChange={(event) => setSelectedCategory(event.target.value)} aria-label="Filter by category">
                <option value="">All categories</option>
                {(data?.categories || []).map((category) => <option value={category} key={category}>{category}</option>)}
              </select>
            </div>
            {loading && !data ? <div className="opportunity-grid" aria-busy="true"><div className="skeleton" /><div className="skeleton" /><div className="skeleton" /></div>
              : <div className="opportunity-grid" aria-live="polite" aria-busy={loading}>
                {(data?.opportunities || []).map((item) => {
                  const participation = item.opportunity_type === "workshop" || item.opportunity_type === "hackathon"
                    ? registeredIds.has(item.id)
                    : appliedIds.has(item.id);
                  return <OpportunityCard key={item.id} item={item} saved={savedIds.has(item.id)} participation={participation} onAction={handleAction} />;
                })}
              </div>}
            {!loading && data?.opportunities?.length === 0 && <div className="empty-state"><h3>No opportunities found</h3><p>Try another search or filter, or check back soon for new listings.</p></div>}
          </section>

          <div className="two-col">
            <section className="panel" id="saved" aria-labelledby="saved-title">
              <div className="panel-head"><h2 id="saved-title">Saved opportunities</h2><span className="count">{data?.saved_opportunities?.length || 0}</span></div>
              <div className="list" aria-busy={loading}>
                {(data?.saved_opportunities || []).map((item) => <article className="list-item" key={item.id}><span className="list-copy"><strong>{item.title}</strong><small>{item.company_name} · {item.status === "expired" ? "Expired" : item.location}</small></span><button className="link-button" type="button" onClick={() => handleAction("unsave", item.id)}>Remove</button></article>)}
              </div>
              {!loading && !data?.saved_opportunities?.length && <div className="empty-state"><h3>Nothing saved yet</h3><p>Save a listing to find it here later.</p></div>}
            </section>
            <section className="panel" id="applications" aria-labelledby="applications-title">
              <div className="panel-head"><h2 id="applications-title">My applications</h2><span className="count">{data?.applications?.length || 0}</span></div>
              <div className="list" aria-busy={loading}>
                {(data?.applications || []).map((item) => <article className="list-item" key={item.application_id}><span className="list-copy"><strong>{item.title}</strong><small>{item.company_name} · Applied {formatDate(item.applied_at)}</small></span><span className="status">{item.application_status}</span></article>)}
              </div>
              {!loading && !data?.applications?.length && <div className="empty-state"><h3>No applications yet</h3><p>Track an opportunity to follow its progress here.</p></div>}
            </section>
          </div>

          <section className="panel" id="registrations" aria-labelledby="registrations-title">
            <div className="panel-head"><h2 id="registrations-title">My registrations</h2><span className="count">{data?.registrations?.length || 0}</span></div>
            <div className="list" aria-busy={loading}>
              {(data?.registrations || []).map((item) => <article className="list-item" key={item.registration_id}><span className="list-copy"><strong>{item.title}</strong><small>{item.company_name} · Registered {formatDate(item.registered_at)}</small></span><span className="status">{item.registration_status}</span></article>)}
            </div>
            {!loading && !data?.registrations?.length && <div className="empty-state"><h3>No registrations yet</h3><p>Register for a workshop or hackathon to see it here.</p></div>}
          </section>

          <CareerGrowthPanel />

          <section className="panel" id="profile" aria-labelledby="profile-title">
            <div className="panel-head"><h2 id="profile-title">Profile</h2></div>
            <div className="profile-grid"><div><span>Full name</span><strong>{student.full_name || "Not provided"}</strong></div><div><span>Email address</span><strong>{student.email || "Not provided"}</strong></div><div><span>College</span><strong>{student.college_name || "Not provided"}</strong></div></div>
          </section>
          <footer className="dashboard-footer"><span>OpportunityHub</span><Link to="/contact">Contact support</Link></footer>
        </main>
      </div>
    </div>
  );
}
