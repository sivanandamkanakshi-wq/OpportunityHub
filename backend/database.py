"""SQLite connection helper for the OpportunityHub backend."""

import os
import sqlite3
from pathlib import Path


# In production, point OPPORTUNITYHUB_DB_PATH at a persistent disk (for example /data/opportunityhub.db).
DATABASE_PATH = Path(
    os.environ.get("OPPORTUNITYHUB_DB_PATH")
    or Path(__file__).resolve().parent / "opportunityhub.db"
)
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

SCHEMA_SQL = """
BEGIN IMMEDIATE;

-- The fixed primary key reserves this table for one owner administrator.
-- The account is created later through a secure setup process.
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    email TEXT NOT NULL COLLATE NOCASE UNIQUE
        CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    college_name TEXT NOT NULL CHECK (length(trim(college_name)) > 0),
    email TEXT NOT NULL CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Treat differently-cased or whitespace-padded emails as the same address.
CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email_unique
    ON students (lower(trim(email)));

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    company_name TEXT NOT NULL CHECK (length(trim(company_name)) > 0),
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    opportunity_type TEXT NOT NULL DEFAULT 'internship'
        CHECK (opportunity_type IN ('internship', 'job', 'workshop', 'hackathon', 'scholarship')),
    category TEXT NOT NULL CHECK (length(trim(category)) > 0),
    location TEXT NOT NULL CHECK (length(trim(location)) > 0),
    work_mode TEXT NOT NULL
        CHECK (work_mode IN ('remote', 'onsite', 'hybrid')),
    application_url TEXT,
    expires_at TEXT,
    created_by_admin_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by_admin_id)
        REFERENCES admins (id)
        ON UPDATE RESTRICT
        ON DELETE RESTRICT
);

-- An administrator cannot accidentally create the same listing twice.
CREATE UNIQUE INDEX IF NOT EXISTS idx_opportunities_listing_unique
    ON opportunities (
        lower(trim(title)),
        lower(trim(company_name)),
        lower(trim(location))
    );

CREATE TABLE IF NOT EXISTS saved_opportunities (
    student_id INTEGER NOT NULL,
    opportunity_id INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, opportunity_id),
    FOREIGN KEY (student_id)
        REFERENCES students (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,
    FOREIGN KEY (opportunity_id)
        REFERENCES opportunities (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_saved_opportunities_opportunity_id
    ON saved_opportunities (opportunity_id);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    opportunity_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'reviewing', 'interview', 'accepted', 'rejected', 'withdrawn')),
    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, opportunity_id),
    FOREIGN KEY (student_id)
        REFERENCES students (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,
    FOREIGN KEY (opportunity_id)
        REFERENCES opportunities (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_applications_student_applied_at
    ON applications (student_id, applied_at DESC);

CREATE INDEX IF NOT EXISTS idx_applications_opportunity_id
    ON applications (opportunity_id);

CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL,
    opportunity_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'registered'
        CHECK (status IN ('registered', 'confirmed', 'attended', 'cancelled')),
    registered_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (student_id, opportunity_id),
    FOREIGN KEY (student_id)
        REFERENCES students (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE,
    FOREIGN KEY (opportunity_id)
        REFERENCES opportunities (id)
        ON UPDATE RESTRICT
        ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_registrations_student_registered_at
    ON registrations (student_id, registered_at DESC);

CREATE INDEX IF NOT EXISTS idx_registrations_opportunity_id
    ON registrations (opportunity_id);

-- Optional career profile and per-student roadmap progress.
CREATE TABLE IF NOT EXISTS student_career_profiles (
    student_id INTEGER PRIMARY KEY,
    education TEXT NOT NULL DEFAULT '',
    graduation_year TEXT NOT NULL DEFAULT '',
    skills TEXT NOT NULL DEFAULT '',
    interests TEXT NOT NULL DEFAULT '',
    career_goal TEXT NOT NULL DEFAULT '',
    portfolio_url TEXT NOT NULL DEFAULT '',
    linkedin_url TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);


CREATE TABLE IF NOT EXISTS student_skill_progress (
    student_id INTEGER NOT NULL,
    career_goal TEXT NOT NULL,
    skill_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'beginner' CHECK (status IN ('beginner','learning','completed')),
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, career_goal, skill_key),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS student_roadmap_progress (
    student_id INTEGER NOT NULL,
    item_key TEXT NOT NULL,
    completed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, item_key),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
);

COMMIT;
"""


def get_db_connection() -> sqlite3.Connection:
    """Open and return a connection to the backend SQLite database file."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _migrate_opportunity_type_check(connection: sqlite3.Connection) -> None:
    """Rebuild older opportunity tables to admit workshops without losing rows."""
    row = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'opportunities'"
    ).fetchone()
    if row is None or not row["sql"] or "'workshop'" in row["sql"].lower():
        return

    connection.commit()
    connection.execute("PRAGMA foreign_keys = OFF")
    try:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute(
            """
            CREATE TABLE __opportunities_type_migration (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL CHECK (length(trim(title)) > 0),
                company_name TEXT NOT NULL CHECK (length(trim(company_name)) > 0),
                description TEXT NOT NULL CHECK (length(trim(description)) > 0),
                opportunity_type TEXT NOT NULL DEFAULT 'internship'
                    CHECK (opportunity_type IN (
                        'internship', 'job', 'workshop', 'hackathon', 'scholarship'
                    )),
                category TEXT NOT NULL CHECK (length(trim(category)) > 0),
                location TEXT NOT NULL CHECK (length(trim(location)) > 0),
                work_mode TEXT NOT NULL CHECK (work_mode IN ('remote', 'onsite', 'hybrid')),
                application_url TEXT,
                expires_at TEXT,
                created_by_admin_id INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by_admin_id)
                    REFERENCES admins (id)
                    ON UPDATE RESTRICT
                    ON DELETE RESTRICT
            )
            """
        )
        connection.execute(
            """
            INSERT INTO __opportunities_type_migration (
                id, title, company_name, description, opportunity_type, category,
                location, work_mode, application_url, expires_at,
                created_by_admin_id, created_at, updated_at
            )
            SELECT id, title, company_name, description, opportunity_type, category,
                   location, work_mode, application_url, expires_at,
                   created_by_admin_id, created_at, updated_at
            FROM opportunities
            """
        )
        connection.execute("DROP TABLE opportunities")
        connection.execute(
            "ALTER TABLE __opportunities_type_migration RENAME TO opportunities"
        )
        connection.execute(
            """
            CREATE UNIQUE INDEX idx_opportunities_listing_unique
            ON opportunities (
                lower(trim(title)),
                lower(trim(company_name)),
                lower(trim(location))
            )
            """
        )
        connection.execute(
            """
            CREATE INDEX idx_opportunities_type_created_at
            ON opportunities (opportunity_type, created_at DESC)
            """
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.execute("PRAGMA foreign_keys = ON")

    violations = connection.execute("PRAGMA foreign_key_check").fetchall()
    if violations:
        raise sqlite3.IntegrityError(
            "Opportunity type migration would leave broken foreign-key references."
        )


def initialize_database() -> None:
    """Create tables and apply backward-compatible schema migrations."""
    connection = get_db_connection()
    try:
        connection.executescript(SCHEMA_SQL)
        opportunity_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(opportunities)")
        }
        if "opportunity_type" not in opportunity_columns:
            connection.execute(
                """
                ALTER TABLE opportunities ADD COLUMN opportunity_type TEXT NOT NULL
                    DEFAULT 'internship'
                    CHECK (opportunity_type IN ('internship', 'job', 'hackathon', 'scholarship'))
                """
            )
        if "expires_at" not in opportunity_columns:
            connection.execute("ALTER TABLE opportunities ADD COLUMN expires_at TEXT")
        _migrate_opportunity_type_check(connection)
        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_opportunities_type_created_at
            ON opportunities (opportunity_type, created_at DESC)
            """
        )

        student_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(students)")
        }
        if "college_name" not in student_columns:
            # Existing accounts keep working; new registrations must provide it.
            connection.execute(
                "ALTER TABLE students ADD COLUMN college_name TEXT NOT NULL DEFAULT ''"
            )
        connection.commit()
    finally:
        connection.close()


if __name__ == "__main__":
    initialize_database()
    print(f"Database initialized at {DATABASE_PATH}")
