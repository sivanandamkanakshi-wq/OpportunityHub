import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { apiRequest, formatDate, initialsFor, jsonOptions } from "../api.js";
import { Message } from "../components/SiteLayout.jsx";

const EMPTY_DRAFT = {
  title: "",
  company_name: "",
  opportunity_type: "internship",
  category: "",
  description: "",
  location: "",
  work_mode: "remote",
  season: "any",
  application_url: "",
  expires_at: ""
};

const APPLICATION_STATUSES = ["submitted", "reviewing", "interview", "accepted", "rejected", "withdrawn"];
const REGISTRATION_STATUSES = ["registered", "confirmed", "attended", "cancelled"];

function AdminSidebar({ admin, open, onClose, onLogout, loggingOut }) {
  const name = admin?.full_name || "Administrator";
  return (
    <>
      <div className={`sidebar-backdrop${open ? " is-visible" : ""}`} onClick={onClose} />
      <aside className={`sidebar${open ? " is-open" : ""}`} aria-label="Administrator navigation">
        <Link className="brand" to="/" aria-label="OpportunityHub home"><span className="brand-mark"><svg viewBox="0 0 24 24"><path d="M4 17l6-6 4 4 6-8" /><path d="M15 7h5v5" /></svg></span><span>Opportunity<span className="brand-accent">Hub</span></span></Link>
        <p className="sidebar-label">Admin workspace</p>
        <nav className="sidebar-nav">
          <a className="sidebar-link is-active" href="#admin-overview" onClick={onClose}>Overview</a>
          <a className="sidebar-link" href="#manage-opportunities" onClick={onClose}>Opportunities</a>
          <a className="sidebar-link" href="#manage-submissions" onClick={onClose}>Applications & registrations</a>
          <a className="sidebar-link" href="#career-insights" onClick={onClose}>Career insights</a>
          <a className="sidebar-link" href="#manage-students" onClick={onClose}>Students</a>
          <a className="sidebar-link" href="#recent-activity" onClick={onClose}>Recent activity</a>
        </nav>
        <div className="sidebar-spacer" />
        <div className="sidebar-profile"><span className="avatar">{initialsFor(name, "A")}</span><span><strong>{name}</strong><small>Owner administrator</small></span></div>
        <button className="sidebar-logout" type="button" onClick={onLogout} disabled={loggingOut}>Log out</button>
        <Link className="sidebar-help" to="/contact">Need help? Contact us</Link>
      </aside>
    </>
  );
}

export default function AdminDashboard() {
  const navigate = useNavigate();
  const dialogRef = useRef(null);
  const titleRef = useRef(null);
  const [admin, setAdmin] = useState(null);
  const [statistics, setStatistics] = useState(null);
  const [opportunities, setOpportunities] = useState([]);
  const [submissions, setSubmissions] = useState({ applications: [], registrations: [] });
  const [students, setStudents] = useState([]);
  const [careerInsights, setCareerInsights] = useState({ career_goals: [], skill_progress: {}, students_with_career_goal: 0 });
  const [activity, setActivity] = useState([]);
  const [message, setMessage] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [loading, setLoading] = useState(true);
  const [opportunitySearch, setOpportunitySearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [studentSearch, setStudentSearch] = useState("");
  const [draft, setDraft] = useState(EMPTY_DRAFT);
  const [editingId, setEditingId] = useState(null);
  const [formMessage, setFormMessage] = useState("");
  const [saving, setSaving] = useState(false);
  const [updatingSubmission, setUpdatingSubmission] = useState("");
  const [importFile, setImportFile] = useState(null);
  const [importPreview, setImportPreview] = useState(null);
  const [previewingImport, setPreviewingImport] = useState(false);
  const [importing, setImporting] = useState(false);
  const [importMessage, setImportMessage] = useState("");

  useEffect(() => {
    document.body.classList.add("dashboard-body");
    return () => document.body.classList.remove("dashboard-body");
  }, []);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const [dashboard, opportunityResult, studentResult, submissionResult, careerResult] = await Promise.all([
        apiRequest("/admin/dashboard"),
        apiRequest("/admin/opportunities"),
        apiRequest("/admin/students"),
        apiRequest("/admin/submissions"),
        apiRequest("/admin/career-insights")
      ]);
      setAdmin(dashboard.admin);
      setStatistics(dashboard.statistics);
      setOpportunities(opportunityResult.opportunities);
      setStudents(studentResult.students);
      setCareerInsights(careerResult);
      setSubmissions(submissionResult);
      setActivity(dashboard.recent_activity);
      setMessage("");
      return true;
    } catch (error) {
      if (error?.status === 401) {
        navigate("/admin/login", { replace: true });
        return false;
      }
      setMessage(`Could not load the dashboard: ${error instanceof Error ? error.message : String(error)}`);
      return false;
    } finally {
      setLoading(false);
    }
  }, [navigate]);

  useEffect(() => { loadDashboard(); }, [loadDashboard]);

  useEffect(() => {
    const timer = window.setTimeout(async () => {
      try {
        const query = studentSearch.trim();
        const result = await apiRequest(`/admin/students${query ? `?q=${encodeURIComponent(query)}` : ""}`);
        setStudents(result.students);
      } catch (error) {
        if (error?.status === 401) navigate("/admin/login", { replace: true });
        else setMessage(`Could not search students: ${error instanceof Error ? error.message : String(error)}`);
      }
    }, 220);
    return () => window.clearTimeout(timer);
  }, [navigate, studentSearch]);

  const visibleOpportunities = useMemo(() => {
    const term = opportunitySearch.trim().toLowerCase();
    return opportunities.filter((item) => {
      const matchesSearch = !term || [item.title, item.company_name, item.location, item.category]
        .some((value) => String(value || "").toLowerCase().includes(term));
      return matchesSearch && (!typeFilter || item.opportunity_type === typeFilter)
        && (!statusFilter || item.status === statusFilter);
    });
  }, [opportunities, opportunitySearch, statusFilter, typeFilter]);

  const allSubmissions = useMemo(() => [
    ...(submissions.applications || []).map((item) => ({ ...item, response_type: "application" })),
    ...(submissions.registrations || []).map((item) => ({ ...item, response_type: "registration" }))
  ].sort((first, second) => Date.parse(second.submitted_at) - Date.parse(first.submitted_at)), [submissions]);

  function openDialog(item = null) {
    setEditingId(item?.id ?? null);
    setDraft(item ? {
      title: item.title || "",
      company_name: item.company_name || "",
      opportunity_type: item.opportunity_type || "internship",
      category: item.category || "",
      description: item.description || "",
      location: item.location || "",
      work_mode: item.work_mode || "remote",
      season: item.season || "any",
      application_url: item.application_url || "",
      expires_at: item.expires_at || ""
    } : EMPTY_DRAFT);
    setFormMessage("");
    dialogRef.current?.showModal();
    window.setTimeout(() => titleRef.current?.focus(), 0);
  }

  function closeDialog() {
    dialogRef.current?.close();
  }

  async function saveOpportunity(event) {
    event.preventDefault();
    setSaving(true);
    setFormMessage("");
    try {
      const path = editingId ? `/admin/opportunities/${editingId}` : "/admin/opportunities";
      await apiRequest(path, jsonOptions(draft, editingId ? "PUT" : "POST"));
      closeDialog();
      if (await loadDashboard()) setMessage(editingId ? "Opportunity updated." : "Opportunity added.");
    } catch (error) {
      if (error?.status === 401) {
        closeDialog();
        navigate("/admin/login", { replace: true });
      } else {
        setFormMessage(error instanceof Error ? error.message : String(error));
      }
    } finally {
      setSaving(false);
    }
  }

  async function deleteOpportunity(item) {
    if (!window.confirm(`Delete "${item.title}"? Saved items, applications, and registrations for it will also be removed.`)) return;
    try {
      await apiRequest(`/admin/opportunities/${item.id}`, { method: "DELETE" });
      if (await loadDashboard()) setMessage("Opportunity deleted.");
    } catch (error) {
      if (error?.status === 401) navigate("/admin/login", { replace: true });
      else setMessage(error instanceof Error ? error.message : String(error));
    }
  }

  async function updateSubmissionStatus(item, status) {
    const key = `${item.response_type}-${item.submission_id}`;
    setUpdatingSubmission(key);
    try {
      const endpoint = item.response_type === "registration" ? "registrations" : "applications";
      await apiRequest(`/admin/${endpoint}/${item.submission_id}`, jsonOptions({ status }, "PUT"));
      if (await loadDashboard()) setMessage(`${item.response_type === "registration" ? "Registration" : "Application"} status updated.`);
    } catch (error) {
      if (error?.status === 401) navigate("/admin/login", { replace: true });
      else setMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setUpdatingSubmission("");
    }
  }

  async function downloadImportTemplate() {
    try {
      const response = await fetch("/api/admin/opportunities/import-template", { credentials: "include" });
      if (!response.ok) {
        if (response.status === 401) navigate("/admin/login", { replace: true });
        throw new Error("Could not download the CSV template. Check that you are logged in as admin.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "opportunityhub-import-template.csv";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (error) {
      setImportMessage(error instanceof Error ? error.message : String(error));
    }
  }

  async function uploadCsv(path) {
    const formData = new FormData();
    formData.append("file", importFile);
    const response = await fetch(`/api${path}`, { method: "POST", credentials: "include", body: formData });
    let result = {};
    try { result = await response.json(); } catch { throw new Error(`The server returned an invalid response (HTTP ${response.status}).`); }
    if (!response.ok) {
      if (response.status === 401) navigate("/admin/login", { replace: true });
      throw new Error(result.error || `Import request failed (HTTP ${response.status}).`);
    }
    return result;
  }

  async function previewCsvImport() {
    if (!importFile) {
      setImportMessage("Choose a CSV file first.");
      return;
    }
    setPreviewingImport(true);
    setImportMessage("");
    setImportPreview(null);
    try {
      const result = await uploadCsv("/admin/opportunities/import/preview");
      setImportPreview(result);
      setImportMessage("Preview ready. Review every row before importing.");
    } catch (error) {
      setImportMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setPreviewingImport(false);
    }
  }

  async function confirmCsvImport() {
    if (!importFile || !importPreview?.summary?.valid) return;
    if (!window.confirm(`Import ${importPreview.summary.valid} valid opportunities? Duplicate and invalid rows will be skipped.`)) return;
    setImporting(true);
    setImportMessage("");
    try {
      const result = await uploadCsv("/admin/opportunities/import");
      setImportMessage(`${result.message} ${result.summary.duplicates} duplicates and ${result.summary.invalid} invalid rows were skipped.`);
      setImportFile(null);
      setImportPreview(null);
      const input = document.getElementById("opportunity-csv-file");
      if (input) input.value = "";
      await loadDashboard();
    } catch (error) {
      setImportMessage(error instanceof Error ? error.message : String(error));
    } finally {
      setImporting(false);
    }
  }

  async function logout() {
    setLoggingOut(true);
    try {
      await apiRequest("/admin/logout", { method: "POST" });
      navigate("/admin/login", { replace: true });
    } catch (error) {
      if (error?.status === 401) navigate("/admin/login", { replace: true });
      else setMessage(`Sign out failed: ${error instanceof Error ? error.message : String(error)}`);
    } finally {
      setLoggingOut(false);
    }
  }

  const adminName = admin?.full_name || "Administrator";
  const firstName = adminName.split(/\s+/)[0] || "Admin";
  const activityLabels = {
    student_registered: "Student registered",
    opportunity_created: "Opportunity created",
    application_submitted: "Application submitted",
    registration_submitted: "Event registration"
  };

  return (
    <div className="app">
      <AdminSidebar admin={admin} open={sidebarOpen} onClose={() => setSidebarOpen(false)} onLogout={logout} loggingOut={loggingOut} />
      <div className="main">
        <header className="topbar">
          <button className="menu-btn" type="button" aria-expanded={sidebarOpen} aria-label="Open navigation" onClick={() => setSidebarOpen((open) => !open)}><span /><span /><span /></button>
          <span className="topbar-title">Administration</span>
          <div className="topbar-user"><span><strong>{adminName}</strong><small>Owner access</small></span><span className="avatar">{initialsFor(adminName, "A")}</span></div>
        </header>

        <main className="content" id="admin-overview">
          <section className="welcome"><div><h1>Welcome, {firstName}</h1><p>Manage listings and students, and keep OpportunityHub accurate and useful.</p></div>
            <button className="btn btn-primary" type="button" onClick={() => openDialog()}>＋ Add opportunity</button>
          </section>
          {message && <p className="inline-message" role="status" aria-live="polite">{message}</p>}

          <section className="stat-grid" aria-label="Platform statistics" aria-busy={loading}>
            {[["students", "Registered students", "Student accounts"], ["opportunities", "Total opportunities", "All listings"], ["active_opportunities", "Active opportunities", "Open to students"], ["expired_opportunities", "Expired opportunities", "Past expiry date"], ["applications", "Applications", "Internship and job responses"], ["registrations", "Event registrations", "Workshop and hackathon responses"]].map(([key, label, caption]) => (
              <article className="stat" key={key}><span className="icon-box">✓</span><span className="stat-label">{label}</span><strong className="stat-value">{statistics?.[key] ?? 0}</strong><span className="stat-caption">{caption}</span></article>
            ))}
          </section>

          <section className="panel" id="manage-opportunities" aria-labelledby="manage-opportunities-title">
            <div className="panel-head"><h2 id="manage-opportunities-title">Manage opportunities</h2><button className="btn btn-primary btn-sm" type="button" onClick={() => openDialog()}>＋ Add opportunity</button></div>
            <div className="filters" role="group" aria-label="Search and filter opportunities">
              <input type="search" value={opportunitySearch} onChange={(event) => setOpportunitySearch(event.target.value)} placeholder="Search listings, companies or locations" aria-label="Search opportunities" />
              <select value={typeFilter} onChange={(event) => setTypeFilter(event.target.value)} aria-label="Filter by type"><option value="">All types</option><option value="internship">Internships</option><option value="job">Jobs</option><option value="workshop">Workshops</option><option value="hackathon">Hackathons</option><option value="scholarship">Scholarships (legacy)</option></select>
              <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)} aria-label="Filter by status"><option value="">All statuses</option><option value="active">Active</option><option value="expired">Expired</option></select>
            </div>
            {visibleOpportunities.length > 0 ? <div className="table-wrap"><table className="table">
              <thead><tr><th>Opportunity</th><th>Type</th><th>Location</th><th>Status</th><th>Responses</th><th><span className="sr-only">Actions</span></th></tr></thead>
              <tbody>{visibleOpportunities.map((item) => <tr key={item.id}>
                <td><span className="table-primary">{item.title}</span><span className="table-secondary">{item.company_name}</span></td>
                <td><span className="badge">{item.opportunity_type}{item.season && item.season !== "any" ? ` · ${item.season}` : ""}</span></td>
                <td>{item.location}<span className="table-secondary">{item.category}</span></td>
                <td><span className={`status is-${item.status === "expired" ? "expired" : "active"}`}>{item.status}</span></td>
                <td>{Number(item.response_count) || 0}</td>
                <td><div className="table-actions"><button className="table-action" type="button" onClick={() => openDialog(item)}>Edit</button><button className="table-action is-danger" type="button" onClick={() => deleteOpportunity(item)}>Delete</button></div></td>
              </tr>)}</tbody>
            </table></div> : <div className="empty-state"><h3>{opportunities.length ? "No matching opportunities" : "No opportunities yet"}</h3><p>{opportunities.length ? "Try adjusting your search or filters." : "Add your first listing. Nothing is published until you create it."}</p>{!opportunities.length && <button className="btn btn-primary" type="button" onClick={() => openDialog()}>Add first opportunity</button>}</div>}
          </section>

          <section className="panel csv-import-panel" id="bulk-import" aria-labelledby="bulk-import-title">
            <div className="panel-head">
              <div><h2 id="bulk-import-title">Bulk import opportunities</h2><p className="panel-description">Add multiple genuine internships, jobs, workshops or hackathons from one CSV file.</p></div>
              <button className="btn btn-outline btn-sm" type="button" onClick={downloadImportTemplate}>Download CSV template</button>
            </div>
            <div className="csv-import-controls">
              <label className="csv-file-label" htmlFor="opportunity-csv-file">Choose CSV file</label>
              <input id="opportunity-csv-file" type="file" accept=".csv,text/csv" onChange={(event) => { setImportFile(event.target.files?.[0] || null); setImportPreview(null); setImportMessage(""); }} />
              <button className="btn btn-primary" type="button" onClick={previewCsvImport} disabled={!importFile || previewingImport || importing}>{previewingImport ? "Checking file…" : "Preview import"}</button>
            </div>
            <p className="csv-help">CSV UTF-8 format · Maximum 500 rows and 2 MB. Type: internship, job, workshop or hackathon. Mode: remote, onsite or hybrid. Deadline: YYYY-MM-DD (optional). Season (optional column): summer, winter or any.</p>
            {importMessage && <p className="inline-message" role="status">{importMessage}</p>}
            {importPreview && <>
              <div className="csv-summary-grid">
                <div><strong>{importPreview.summary.total_rows}</strong><span>Total rows</span></div>
                <div className="is-valid"><strong>{importPreview.summary.valid}</strong><span>Ready to import</span></div>
                <div className="is-duplicate"><strong>{importPreview.summary.duplicates}</strong><span>Duplicates</span></div>
                <div className="is-invalid"><strong>{importPreview.summary.invalid}</strong><span>Invalid rows</span></div>
              </div>
              <div className="table-wrap csv-preview-table"><table className="table">
                <thead><tr><th>CSV row</th><th>Opportunity</th><th>Company</th><th>Type</th><th>Result</th><th>Details</th></tr></thead>
                <tbody>{importPreview.rows.map((row) => <tr key={row.line}>
                  <td>{row.line}</td><td>{row.title}</td><td>{row.company}</td><td>{row.type}</td>
                  <td><span className={`csv-result is-${row.result}`}>{row.result}</span></td><td>{row.message}</td>
                </tr>)}</tbody>
              </table></div>
              <div className="csv-confirm-row"><p>Only valid, non-duplicate rows will be saved. Existing records will not be replaced.</p>
                <button className="btn btn-primary" type="button" onClick={confirmCsvImport} disabled={!importPreview.summary.valid || importing || previewingImport}>{importing ? "Importing…" : `Import ${importPreview.summary.valid} opportunities`}</button>
              </div>
            </>}
          </section>

          <section className="panel" id="manage-submissions" aria-labelledby="manage-submissions-title">
            <div className="panel-head"><h2 id="manage-submissions-title">Manage applications and registrations</h2><span className="count">{allSubmissions.length}</span></div>
            {allSubmissions.length > 0 ? <div className="table-wrap"><table className="table">
              <thead><tr><th>Student</th><th>Opportunity</th><th>Type</th><th>Response</th><th>Submitted</th><th>Status</th></tr></thead>
              <tbody>{allSubmissions.map((item) => {
                const statusOptions = item.response_type === "registration" ? REGISTRATION_STATUSES : APPLICATION_STATUSES;
                const key = `${item.response_type}-${item.submission_id}`;
                return <tr key={key}>
                  <td><span className="table-primary">{item.full_name}</span><span className="table-secondary">{item.email}</span></td>
                  <td><span className="table-primary">{item.title}</span><span className="table-secondary">{item.opportunity_type}</span></td>
                  <td>{item.response_type}</td>
                  <td>{item.response_type === "registration" ? "Event registration" : "Application"}</td>
                  <td>{formatDate(item.submitted_at)}</td>
                  <td><select value={item.status} disabled={updatingSubmission === key}
                    aria-label={`Update ${item.response_type} status for ${item.full_name}`}
                    onChange={(event) => updateSubmissionStatus(item, event.target.value)}>
                    {statusOptions.map((status) => <option value={status} key={status}>{status}</option>)}
                  </select></td>
                </tr>;
              })}</tbody>
            </table></div> : <div className="empty-state"><h3>No applications or registrations yet</h3><p>Student responses appear here after they apply or register.</p></div>}
          </section>

          
          <section className="panel" id="career-insights">
            <div className="panel-head"><div><h2>Student career insights</h2><p className="panel-description">Aggregated from real student career profiles and saved skill progress.</p></div><span className="count">{careerInsights.students_with_career_goal} profiled</span></div>
            <div className="stat-grid">
              {["beginner","learning","completed"].map(status => <article className="stat" key={status}><span className="stat-label">{status} skills</span><strong className="stat-value">{careerInsights.skill_progress?.[status] || 0}</strong><span className="stat-caption">Student skill records</span></article>)}
            </div>
            {careerInsights.career_goals?.length ? <div className="table-wrap"><table className="table"><thead><tr><th>Career goal</th><th>Students</th></tr></thead><tbody>{careerInsights.career_goals.map(row => <tr key={row.career_goal}><td>{row.career_goal}</td><td>{row.students}</td></tr>)}</tbody></table></div> : <div className="empty-state"><h3>No career goals added yet</h3><p>Career insights will appear as students complete their profiles.</p></div>}
          </section>

          <section className="panel" id="manage-students" aria-labelledby="manage-students-title">
            <div className="panel-head"><h2 id="manage-students-title">Manage students</h2></div>
            <div className="filters" style={{ gridTemplateColumns: "1fr" }}>
              <input type="search" value={studentSearch} onChange={(event) => setStudentSearch(event.target.value)} placeholder="Search by name, email or college" aria-label="Search student records" />
            </div>
            {students.length > 0 ? <div className="table-wrap"><table className="table">
              <thead><tr><th>Student</th><th>College</th><th>Applications</th><th>Event registrations</th><th>Saved</th><th>Joined</th></tr></thead>
              <tbody>{students.map((student) => <tr key={student.id}><td><span className="table-primary">{student.full_name}</span><a className="table-secondary" href={`mailto:${encodeURIComponent(student.email)}`}>{student.email}</a></td><td>{student.college_name || "Not provided"}</td><td>{Number(student.application_count) || 0}</td><td>{Number(student.registration_count) || 0}</td><td>{Number(student.saved_count) || 0}</td><td>{formatDate(student.created_at, "Not set")}</td></tr>)}</tbody>
            </table></div> : <div className="empty-state"><h3>No students found</h3><p>Student accounts appear here after registration.</p></div>}
          </section>

          <section className="panel" id="recent-activity" aria-labelledby="recent-activity-title">
            <div className="panel-head"><h2 id="recent-activity-title">Recent activity</h2></div>
            {activity.length ? activity.map((item, index) => <article className="activity-item" key={`${item.occurred_at}-${index}`}><span className="activity-copy"><strong>{activityLabels[item.event_type] || "Platform activity"}</strong> · {item.summary}</span><time className="activity-time" dateTime={item.occurred_at}>{formatDate(item.occurred_at)}</time></article>)
              : <div className="empty-state"><h3>No recent activity</h3><p>Registrations, listings and applications will appear here.</p></div>}
          </section>
          <footer className="dashboard-footer"><span>OpportunityHub admin</span><Link to="/contact">Contact support</Link></footer>
        </main>
      </div>

      <dialog className="opportunity-dialog" ref={dialogRef} aria-labelledby="opportunity-dialog-title" onClick={(event) => { if (event.target === event.currentTarget) closeDialog(); }}>
        <form className="dialog-form" onSubmit={saveOpportunity}>
          <div className="dialog-heading"><h2 id="opportunity-dialog-title">{editingId ? "Edit opportunity" : "Add opportunity"}</h2><button className="dialog-close" type="button" aria-label="Close dialog" onClick={closeDialog}>&times;</button></div>
          <label htmlFor="f-title">Title</label><input ref={titleRef} id="f-title" value={draft.title} onChange={(event) => setDraft({ ...draft, title: event.target.value })} maxLength={160} required />
          <label htmlFor="f-company">Company or organizer</label><input id="f-company" value={draft.company_name} onChange={(event) => setDraft({ ...draft, company_name: event.target.value })} maxLength={160} required />
          <div className="dialog-grid">
            <div><label htmlFor="f-type">Type</label><select id="f-type" value={draft.opportunity_type} onChange={(event) => setDraft({ ...draft, opportunity_type: event.target.value })} required><option value="internship">Internship</option><option value="job">Job</option><option value="workshop">Workshop</option><option value="hackathon">Hackathon</option><option value="scholarship">Scholarship (legacy)</option></select></div>
            <div><label htmlFor="f-category">Category or skill area</label><input id="f-category" value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })} maxLength={100} placeholder="e.g. Data Science" required /></div>
          </div>
          <label htmlFor="f-description">Description</label><textarea id="f-description" value={draft.description} onChange={(event) => setDraft({ ...draft, description: event.target.value })} rows="4" maxLength={5000} required />
          <div className="dialog-grid">
            <div><label htmlFor="f-location">Location</label><input id="f-location" value={draft.location} onChange={(event) => setDraft({ ...draft, location: event.target.value })} maxLength={160} placeholder="Remote or city" required /></div>
            <div><label htmlFor="f-mode">Work mode</label><select id="f-mode" value={draft.work_mode} onChange={(event) => setDraft({ ...draft, work_mode: event.target.value })} required><option value="remote">Remote</option><option value="onsite">On-site</option><option value="hybrid">Hybrid</option></select></div>
            <div><label htmlFor="f-season">Season <span className="field-optional">For internships</span></label><select id="f-season" value={draft.season} onChange={(event) => setDraft({ ...draft, season: event.target.value })}><option value="any">Any time</option><option value="summer">Summer</option><option value="winter">Winter</option></select></div>
          </div>
          <div className="dialog-grid">
            <div><label htmlFor="f-url">Application URL <span className="field-optional">Optional</span></label><input id="f-url" type="url" value={draft.application_url} onChange={(event) => setDraft({ ...draft, application_url: event.target.value })} placeholder="https://" /></div>
            <div><label htmlFor="f-expiry">Expiry date <span className="field-optional">Optional</span></label><input id="f-expiry" type="date" value={draft.expires_at} onChange={(event) => setDraft({ ...draft, expires_at: event.target.value })} /></div>
          </div>
          <Message>{formMessage}</Message>
          <div className="dialog-actions"><button className="btn btn-outline" type="button" onClick={closeDialog}>Cancel</button><button className="btn btn-primary" type="submit" disabled={saving}>{saving ? "Saving…" : editingId ? "Save changes" : "Save opportunity"}</button></div>
        </form>
      </dialog>
    </div>
  );
}
