# OpportunityHub

A student platform for discovering internships, jobs, workshops and hackathons.
Students can register, save opportunities and track applications. The owner manages
listings and students from an admin dashboard.

**Stack:** React and Vite frontend. Flask and SQLite backend.

## Project structure

```
OpportunityHub/
  frontend/                                 React/Vite app, pages, styles and npm project
  backend/app.py, database.py               Flask API and SQLite schema
  backend/test_admin_auth.py                backend tests
```

## Run locally

You need Python 3.10+ and Node.js 20+. The login API requires the site to run through the
development server. Browsers block API calls from HTML files opened directly with `file://`;
double-clicking `index.html` cannot start the frontend or API servers.

### Start the React frontend

Open PowerShell in the `OpportunityHub` folder and run:

```powershell
cd frontend
npm install
npm run dev
```

After installing dependencies once, start it with `cd frontend` and `npm run dev`.
Open http://127.0.0.1:5173. Login and dashboard features also require the Flask backend.

### Manual start (Windows PowerShell)

1. Backend (terminal 1):

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r backend\requirements.txt
$env:OPPORTUNITYHUB_SECRET_KEY = "replace-with-a-long-random-string"   # required, or login returns 503
$env:OPPORTUNITYHUB_COOKIE_SECURE = "0"     # local http only; keep the default (1) in production
cd backend
python -m flask --app app init-admin        # first time only: creates the owner admin
python app.py
```

2. Frontend (terminal 2), from the `OpportunityHub` folder:

```powershell
cd frontend
npm install      # first time only
npm run dev
```

3. Open http://127.0.0.1:5173. Vite also supports the old `.html` page URLs.

Vite proxies `/api` requests to the Flask API on port 5000. This keeps local requests same-origin
and avoids browser CORS errors during development.

### Logging in

- Student: register at `student-registration.html` (password 12+ characters), then sign in at `student-login.html`.
- Admin: there is no public signup. Run `python -m flask --app app init-admin` once (inside `backend`) to create the owner account, then sign in at `admin-login.html` (password 10+ characters).

### Opportunity workflows

- Internships and jobs use student applications. Admins can update application statuses to submitted, reviewing, interview, accepted, rejected, or withdrawn.
- Workshops and hackathons use student registrations. Admins can update registration statuses to registered, confirmed, attended, or cancelled.
- Students can search listings and filter by opportunity type and category. Their dashboard keeps applications and event registrations in separate lists.
- Admins can add, edit, delete, search, and filter opportunities, review each student response, and update its status.
- Existing scholarship records remain supported as a legacy opportunity type so the database migration preserves prior data.

### Student career development features

- **Career profile:** students can save their education, graduation year, skills, interests, career goal, portfolio URL and LinkedIn URL.
- **Smart opportunity matches:** recommendations are calculated from keywords in the student's own career profile and currently open database listings. The matching score is a keyword overlap indicator, not an AI prediction or a guarantee of eligibility.
- **Application tracker:** student applications and event registrations remain separate and display their real saved status. Admins manage response statuses from the admin dashboard.
- **Saved opportunities:** students can save and remove listings; saved items are linked to their own account.
- **Career roadmap:** a full-stack learning checklist lets each student mark steps complete. Completion is stored per student and starts at zero.
- **Admin dashboard:** existing opportunity management, student records, submissions, bulk import and database-backed statistics are retained.

The database initialization now creates two additional tables (`student_career_profiles` and `student_roadmap_progress`) using `CREATE TABLE IF NOT EXISTS`. Existing students, opportunities, saved items, applications and registrations are preserved; new profile and roadmap progress start empty.

### Troubleshooting

- "opened from disk" message: do not double-click `index.html`; run Vite from the `frontend` folder and open http://127.0.0.1:5173.
- "Could not reach the OpportunityHub API": keep the Flask backend running on port 5000 as well as Vite on port 5173.
- "sessions are not configured": set `OPPORTUNITYHUB_SECRET_KEY` before starting the backend.
- Login works but the dashboard sends you back to login: keep the site and API on the same host name (both 127.0.0.1 or both localhost) and keep `OPPORTUNITYHUB_COOKIE_SECURE=0` on plain http.

Run the backend tests from the project root: `python -m unittest backend.test_admin_auth`

## Build for production

Run `npm run build`; Vite writes the React app to `dist/`. Configure the production web server to
serve the built files and proxy `/api` to Flask. Use HTTPS, keep `OPPORTUNITYHUB_COOKIE_SECURE=1`,
and set a strong `OPPORTUNITYHUB_SECRET_KEY`.

### CSV bulk opportunity import

The owner administrator can import multiple opportunities from the **Bulk import opportunities** panel
in the Admin Dashboard (`/admin/dashboard`). Use **Download CSV template** to get the exact column
headers, fill one opportunity per row, choose the file, and select **Preview import**. Review the
row-by-row validation results, then confirm the import. Only valid, non-duplicate rows are saved.

CSV columns (keep this exact order): `Title, Company, Type, Category, Location, Mode, Description, Application URL, Deadline`.

- `Type`: `internship`, `job`, `workshop`, or `hackathon`.
- `Mode`: `remote`, `onsite`, or `hybrid` (the form also accepts `on-site` as `onsite`).
- `Application URL`: optional; if supplied, it must be an `http://` or `https://` URL.
- `Deadline`: optional; if supplied, use `YYYY-MM-DD`.
- CSV must be UTF-8, no larger than 2 MB, with at most 500 data rows.

The CSV preview does not write to the database. The administrator must explicitly confirm the import.
Duplicate rows and invalid rows are skipped and reported. Imported listings are stored in the existing
`opportunities` table and therefore use the same student-facing listing and application/registration flows
as manually created opportunities.
