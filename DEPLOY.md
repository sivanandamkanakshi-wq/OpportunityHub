# Deploying OpportunityHub (one service: Flask serves the API and the built React app)

Data is stored in Supabase (Postgres), so a free Render service is enough.
Set up the database first: see SUPABASE-SETUP.md.

## Render
1. Push this folder to a GitHub repo (the .gitignore already excludes the database, node_modules and dist).
2. Render -> New -> Web Service -> pick the repo -> Language: Docker -> Instance type: Free.
3. Environment variables:
   - DATABASE_URL: your Supabase Session pooler connection string
   - OPPORTUNITYHUB_SECRET_KEY: click Generate
   - OPPORTUNITYHUB_COOKIE_SECURE: 1
   - OPPORTUNITYHUB_ADMIN_EMAIL and OPPORTUNITYHUB_ADMIN_PASSWORD (10+ characters)
4. Deploy, then open /api/health: it should report "database": "postgres".
5. Sign in at /admin/login and use Bulk import to upload your CSV.

## Notes
- The free Render service sleeps when idle (the first visit can take about a minute), but your data is safe in Supabase.
- Keep it at one gunicorn worker (already set in the Dockerfile).
- Local development is unchanged (see README.md); without DATABASE_URL the app uses a local SQLite file.
