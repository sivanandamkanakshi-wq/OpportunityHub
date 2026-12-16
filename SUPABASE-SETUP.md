# Store OpportunityHub data permanently in Supabase

The app now saves everything (users, opportunities, applications) in a Supabase Postgres
database whenever the `DATABASE_URL` environment variable is set. Without it, the app falls
back to the local SQLite file (fine for running on your own computer).

## 1. Create the Supabase project
1. Sign up at supabase.com and click **New project**.
2. Name it `opportunityhub`, choose a region close to you, and set a **database password**.
   Use only letters and numbers (no @ : / ? # %), because the password goes inside a URL.
   Save the password somewhere safe. You can reset it later under Project Settings -> Database.
3. Wait until the project finishes creating.

## 2. Copy the connection string
1. Click **Connect** at the top of the project page.
2. Choose the **Session pooler** connection string (not "Direct connection": Render needs the
   IPv4-compatible pooler). It looks like:
   `postgresql://postgres.abcdefghijk:[YOUR-PASSWORD]@aws-0-xx-xxxx-1.pooler.supabase.com:5432/postgres`
3. Replace `[YOUR-PASSWORD]` with your real database password (remove the square brackets).

## 3. Give it to Render
1. Render dashboard -> your `OpportunityHub` service -> **Environment**.
2. Add a variable named `DATABASE_URL` with the string from step 2 and save.
3. Render redeploys. Never paste this string into GitHub, chat, or the code.

## 4. Check it worked
Open `https://YOUR-APP.onrender.com/api/health`. It must say `"database": "postgres"`.
If it says `sqlite`, `DATABASE_URL` is missing or misspelled.

In Supabase, open **Table Editor**: you should see the tables (admins, students, opportunities,
applications, ...). Row Level Security is switched on for all of them, which blocks access
through Supabase's public API; only your app (which uses the database password) can read them.

## 5. Add your data
Sign in at `/admin/login` (the admin from your Render variables is created automatically) and use
**Bulk import** to upload your CSV. Students can register again. This data now survives restarts
and redeploys.

## Optional: copy an existing SQLite database
If you have a local `opportunityhub.db` with data you want to keep, run this on your computer
from the `backend` folder (PowerShell):

    pip install -r requirements.txt
    $env:DATABASE_URL = "your-supabase-connection-string"
    python migrate_sqlite_to_postgres.py path\to\opportunityhub.db

It only reads the SQLite file and skips rows that already exist, so it is safe to run twice.

## Good to know
- Supabase free projects can be paused after about a week without activity (as far as I know).
  Your data is kept; open the Supabase dashboard and click Restore project.
- Keep a copy of your CSV files. Supabase also offers backups, but check which plan includes them.

## Adding a second administrator (for example a teacher)
Only you (who controls the Render settings) can do this; there is no public admin signup.
1. Render -> your service -> **Environment** -> add these variables:
   - `OPPORTUNITYHUB_COADMIN_EMAIL`: her email
   - `OPPORTUNITYHUB_COADMIN_PASSWORD`: a password of 10+ characters you choose
   - `OPPORTUNITYHUB_COADMIN_NAME`: her name (optional)
2. Save. Render redeploys and creates her admin account on start-up.
3. She signs in at `/admin/login` with that email and password.
To change her password later, change the variable and redeploy. To remove her access, delete the
variables and ask for her row to be removed in Supabase (Table Editor -> admins).
An administrator can see all student details and edit or delete all listings, so share this only
with someone you trust.
