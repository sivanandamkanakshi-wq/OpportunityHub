# Deploying OpportunityHub (one service: Flask serves the API and the built React app)

## Render (uses render.yaml + Dockerfile)
1. Push this folder to a GitHub repo (the .gitignore already excludes the database, node_modules and dist).
2. Render dashboard -> New -> Blueprint -> pick the repo.
3. Enter OPPORTUNITYHUB_ADMIN_EMAIL and OPPORTUNITYHUB_ADMIN_PASSWORD (10+ characters) when asked.
   The secret key is generated for you. The owner admin is created on first start.
4. Open the URL, sign in at /admin/login, then use Bulk import in the admin dashboard to upload your CSV.

## Any other Docker host (Railway, Fly.io, a VPS)
Build the Dockerfile, mount a persistent volume at /data, and set:
OPPORTUNITYHUB_SECRET_KEY, OPPORTUNITYHUB_ADMIN_EMAIL, OPPORTUNITYHUB_ADMIN_PASSWORD.
Serve it over HTTPS (the session cookie is Secure by default).

## Notes
- SQLite lives at /data/opportunityhub.db. Without a persistent disk or volume, data is wiped on every redeploy.
- Keep it at one gunicorn worker (already set) because the database is SQLite.
- Local development is unchanged (see README.md).
