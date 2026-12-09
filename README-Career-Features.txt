# OpportunityHub Career Platform

## What's updated
- Career-based required skills for Full Stack Developer, Frontend Developer, Backend Developer, Data Analyst and AI Engineer.
- Students can track each recommended skill as Beginner, Learning or Completed. Progress is saved per student and career goal.
- Smart opportunity matching now also considers the selected career path's required skills.
- Admin dashboard includes career insights aggregated from real student profiles and skill progress.
- Existing blue-and-white styling, authentication, opportunity management, CSV import and existing records are retained.

## Run locally
Backend (from `OpportunityHub-bulk-import/OpportunityHub/backend`):
```powershell
python -m pip install -r requirements.txt
$env:OPPORTUNITYHUB_SECRET_KEY="replace-with-a-long-random-secret"
$env:OPPORTUNITYHUB_COOKIE_SECURE="0"
python app.py
```
Frontend (from `OpportunityHub-bulk-import/OpportunityHub/frontend`, in another terminal):
```powershell
npm install
npm run dev
```

The new `student_skill_progress` table is created automatically by the existing database initialization on backend startup. Existing SQLite records are not deleted.
