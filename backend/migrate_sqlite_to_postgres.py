r"""Copy an existing OpportunityHub SQLite database into PostgreSQL (Supabase).

Usage (from the backend folder):
    set DATABASE_URL=postgresql://...            (PowerShell: $env:DATABASE_URL="...")
    python migrate_sqlite_to_postgres.py path\to\opportunityhub.db

Safe to run more than once: rows that already exist in PostgreSQL are skipped, nothing is
deleted or overwritten, and the SQLite file is only read.
"""
import sqlite3
import sys
from pathlib import Path

import database

# Parents before children so foreign keys are satisfied.
TABLES = [
    ("admins", ["id", "full_name", "email", "password_hash", "created_at"], "id"),
    ("students", ["id", "full_name", "college_name", "email", "password_hash", "created_at"], "id"),
    ("opportunities", ["id", "title", "company_name", "description", "opportunity_type", "category",
                       "location", "work_mode", "application_url", "expires_at",
                       "created_by_admin_id", "created_at", "updated_at"], "id"),
    ("saved_opportunities", ["student_id", "opportunity_id", "created_at"], None),
    ("applications", ["id", "student_id", "opportunity_id", "status", "applied_at", "updated_at"], "id"),
    ("registrations", ["id", "student_id", "opportunity_id", "status", "registered_at", "updated_at"], "id"),
    ("student_career_profiles", ["student_id", "education", "graduation_year", "skills", "interests",
                                 "career_goal", "portfolio_url", "linkedin_url", "updated_at"], None),
    ("student_skill_progress", ["student_id", "career_goal", "skill_key", "status", "updated_at"], None),
    ("student_roadmap_progress", ["student_id", "item_key", "completed_at"], None),
]


def main() -> int:
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        print(__doc__)
        return 1
    if not database.using_postgres():
        print("Set DATABASE_URL to your Supabase connection string first.")
        return 1

    source = sqlite3.connect(f"file:{Path(sys.argv[1]).resolve().as_posix()}?mode=ro", uri=True)
    source.row_factory = sqlite3.Row
    database.initialize_database()  # make sure the tables exist in PostgreSQL
    target = database.get_db_connection()
    try:
        for table, columns, id_column in TABLES:
            try:
                rows = source.execute(f"SELECT {', '.join(columns)} FROM {table}").fetchall()
            except sqlite3.OperationalError:
                print(f"{table}: not in the SQLite file, skipped")
                continue
            marks = ", ".join(["?"] * len(columns))
            copied = 0
            for row in rows:
                cursor = target.execute(
                    f"INSERT OR IGNORE INTO {table} ({', '.join(columns)}) VALUES ({marks})",
                    tuple(row),
                )
                copied += max(cursor.rowcount, 0)
            if id_column:  # keep new ids moving past the copied ones
                target.execute(
                    f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                    f"GREATEST((SELECT COALESCE(MAX(id), 0) FROM {table}), 1))"
                ) if table != "admins" else None
            print(f"{table}: {len(rows)} in SQLite, {copied} copied")
        target.commit()
    except Exception:
        target.rollback()
        raise
    finally:
        target.close()
        source.close()
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
