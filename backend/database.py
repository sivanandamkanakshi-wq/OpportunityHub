"""SQLite connection helper for the OpportunityHub backend."""

import os
import re
import sqlite3
from decimal import Decimal
from pathlib import Path

try:  # PostgreSQL (Supabase) support is optional; SQLite still works without it.
    import psycopg
except ImportError:  # pragma: no cover
    psycopg = None

# Catch these in app code instead of sqlite3.* so both databases behave the same.
if psycopg is not None:
    IntegrityError = (sqlite3.IntegrityError, psycopg.IntegrityError)
    DatabaseError = (sqlite3.Error, psycopg.Error)
else:  # pragma: no cover
    IntegrityError = (sqlite3.IntegrityError,)
    DatabaseError = (sqlite3.Error,)


# In production, point OPPORTUNITYHUB_DB_PATH at a persistent disk (for example /data/opportunityhub.db).
DATABASE_PATH = Path(
    os.environ.get("OPPORTUNITYHUB_DB_PATH")
    or Path(__file__).resolve().parent / "opportunityhub.db"
)
DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)

SCHEMA_SQL = """
BEGIN IMMEDIATE;

-- Administrator accounts. id 1 is the owner created at first setup; extra administrators
-- are added only by the site owner through server environment variables (no public signup).
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY,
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
    season TEXT NOT NULL DEFAULT 'any'
        CHECK (season IN ('any', 'summer', 'winter')),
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



# --------------------------------------------------------------------------------------
# PostgreSQL / Supabase support
# Set DATABASE_URL to use it. The app code keeps writing SQLite-style SQL ("?" markers,
# lastrowid, ...); the small wrapper below translates it, so both databases share one
# code path. With DATABASE_URL unset, everything uses the local SQLite file as before.
# --------------------------------------------------------------------------------------
_NOW_TEXT = "to_char(now() AT TIME ZONE 'utc', 'YYYY-MM-DD HH24:MI:SS')"

PG_SCHEMA_SQL = f"""
CREATE TABLE IF NOT EXISTS admins (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    email TEXT NOT NULL UNIQUE CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    created_at TEXT NOT NULL DEFAULT ({_NOW_TEXT})
);
-- Databases created before co-administrators existed still carry the "id = 1" rule.
ALTER TABLE admins DROP CONSTRAINT IF EXISTS admins_id_check;
CREATE UNIQUE INDEX IF NOT EXISTS idx_admins_email_ci ON admins (lower(email));

CREATE TABLE IF NOT EXISTS students (
    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL CHECK (length(trim(full_name)) > 0),
    college_name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL CHECK (length(trim(email)) > 0),
    password_hash TEXT NOT NULL CHECK (length(trim(password_hash)) > 0),
    created_at TEXT NOT NULL DEFAULT ({_NOW_TEXT})
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_students_email_unique ON students (lower(trim(email)));

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    company_name TEXT NOT NULL CHECK (length(trim(company_name)) > 0),
    description TEXT NOT NULL CHECK (length(trim(description)) > 0),
    opportunity_type TEXT NOT NULL DEFAULT 'internship'
        CHECK (opportunity_type IN ('internship', 'job', 'workshop', 'hackathon', 'scholarship')),
    category TEXT NOT NULL CHECK (length(trim(category)) > 0),
    location TEXT NOT NULL CHECK (length(trim(location)) > 0),
    work_mode TEXT NOT NULL CHECK (work_mode IN ('remote', 'onsite', 'hybrid')),
    application_url TEXT,
    expires_at TEXT,
    season TEXT NOT NULL DEFAULT 'any' CHECK (season IN ('any', 'summer', 'winter')),
    created_by_admin_id INTEGER NOT NULL REFERENCES admins (id) ON UPDATE RESTRICT ON DELETE RESTRICT,
    created_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    updated_at TEXT NOT NULL DEFAULT ({_NOW_TEXT})
);
-- Databases created before seasons existed get the column here; existing rows become 'any'.
ALTER TABLE opportunities ADD COLUMN IF NOT EXISTS season TEXT NOT NULL DEFAULT 'any'
    CHECK (season IN ('any', 'summer', 'winter'));
CREATE UNIQUE INDEX IF NOT EXISTS idx_opportunities_listing_unique
    ON opportunities (lower(trim(title)), lower(trim(company_name)), lower(trim(location)));
CREATE INDEX IF NOT EXISTS idx_opportunities_type_created_at
    ON opportunities (opportunity_type, created_at DESC);

CREATE TABLE IF NOT EXISTS saved_opportunities (
    student_id INTEGER NOT NULL REFERENCES students (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    PRIMARY KEY (student_id, opportunity_id)
);
CREATE INDEX IF NOT EXISTS idx_saved_opportunities_opportunity_id ON saved_opportunities (opportunity_id);

CREATE TABLE IF NOT EXISTS applications (
    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'submitted'
        CHECK (status IN ('submitted', 'reviewing', 'interview', 'accepted', 'rejected', 'withdrawn')),
    applied_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    updated_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    UNIQUE (student_id, opportunity_id)
);
CREATE INDEX IF NOT EXISTS idx_applications_student_applied_at ON applications (student_id, applied_at DESC);
CREATE INDEX IF NOT EXISTS idx_applications_opportunity_id ON applications (opportunity_id);

CREATE TABLE IF NOT EXISTS registrations (
    id INTEGER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES students (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL REFERENCES opportunities (id) ON UPDATE RESTRICT ON DELETE CASCADE,
    status TEXT NOT NULL DEFAULT 'registered'
        CHECK (status IN ('registered', 'confirmed', 'attended', 'cancelled')),
    registered_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    updated_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    UNIQUE (student_id, opportunity_id)
);
CREATE INDEX IF NOT EXISTS idx_registrations_student_registered_at ON registrations (student_id, registered_at DESC);
CREATE INDEX IF NOT EXISTS idx_registrations_opportunity_id ON registrations (opportunity_id);

CREATE TABLE IF NOT EXISTS student_career_profiles (
    student_id INTEGER PRIMARY KEY REFERENCES students (id) ON DELETE CASCADE,
    education TEXT NOT NULL DEFAULT '',
    graduation_year TEXT NOT NULL DEFAULT '',
    skills TEXT NOT NULL DEFAULT '',
    interests TEXT NOT NULL DEFAULT '',
    career_goal TEXT NOT NULL DEFAULT '',
    portfolio_url TEXT NOT NULL DEFAULT '',
    linkedin_url TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL DEFAULT ({_NOW_TEXT})
);

CREATE TABLE IF NOT EXISTS student_skill_progress (
    student_id INTEGER NOT NULL REFERENCES students (id) ON DELETE CASCADE,
    career_goal TEXT NOT NULL,
    skill_key TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'beginner' CHECK (status IN ('beginner', 'learning', 'completed')),
    updated_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    PRIMARY KEY (student_id, career_goal, skill_key)
);

CREATE TABLE IF NOT EXISTS student_roadmap_progress (
    student_id INTEGER NOT NULL REFERENCES students (id) ON DELETE CASCADE,
    item_key TEXT NOT NULL,
    completed_at TEXT NOT NULL DEFAULT ({_NOW_TEXT}),
    PRIMARY KEY (student_id, item_key)
);

-- Supabase exposes the public schema through its REST API. Turning on row level security
-- with no policies blocks that route for the public keys; this app connects directly as
-- the database owner, which is not affected.
ALTER TABLE admins ENABLE ROW LEVEL SECURITY;
ALTER TABLE students ENABLE ROW LEVEL SECURITY;
ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE saved_opportunities ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications ENABLE ROW LEVEL SECURITY;
ALTER TABLE registrations ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_career_profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_skill_progress ENABLE ROW LEVEL SECURITY;
ALTER TABLE student_roadmap_progress ENABLE ROW LEVEL SECURITY;
"""

# Tables whose INSERTs should report the new row id (SQLite's cursor.lastrowid).
_TABLES_WITH_ID = {"students", "opportunities", "applications", "registrations"}


def database_url() -> str | None:
    """Return the PostgreSQL connection URL when one is configured."""
    return (os.environ.get("DATABASE_URL") or "").strip() or None


def using_postgres() -> bool:
    return database_url() is not None


class Row(dict):
    """Result row that supports row["name"], row[0], dict(row) and row.keys()."""

    __slots__ = ()

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return dict.__getitem__(self, key)


def _normalise(value):
    # SUM() and friends can come back as Decimal, which JSON would turn into a string.
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    return value


def _row_factory(cursor):
    names = [column.name for column in cursor.description] if cursor.description else []

    def make_row(values):
        return Row(zip(names, (_normalise(v) for v in values)))

    return make_row


def _translate_sql(sql: str):
    """Rewrite the app's SQLite-style SQL for PostgreSQL. Returns (sql, id_table)."""
    text = sql.strip().rstrip(";")
    if text.upper().startswith("BEGIN"):
        return "SELECT 1", None  # psycopg opens the transaction implicitly
    text = text.replace("%", "%%").replace("?", "%s")
    # PostgreSQL has no NOCASE collation; Supabase's default collation already sorts
    # letters case-insensitively enough for these ORDER BY clauses.
    text = re.sub(r"\s+COLLATE\s+NOCASE", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\bCURRENT_TIMESTAMP\b", _NOW_TEXT, text)
    insert_ignore = re.match(r"\s*INSERT\s+OR\s+IGNORE\s+INTO", text, flags=re.IGNORECASE)
    if insert_ignore:
        text = re.sub(r"INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", text, count=1, flags=re.IGNORECASE)
        text += " ON CONFLICT DO NOTHING"
    id_table = None
    match = re.match(r"\s*INSERT\s+INTO\s+(\w+)", text, flags=re.IGNORECASE)
    if match and match.group(1).lower() in _TABLES_WITH_ID and "RETURNING" not in text.upper():
        id_table = match.group(1).lower()
        text += " RETURNING id"
    return text, id_table


class PgCursor:
    """Thin cursor wrapper that adds SQLite-style lastrowid."""

    def __init__(self, cursor, id_table):
        self._cursor = cursor
        self.lastrowid = None
        if id_table:
            returned = cursor.fetchone()
            self.lastrowid = returned["id"] if returned else None

    @property
    def rowcount(self):
        return self._cursor.rowcount

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def __iter__(self):
        return iter(self._cursor)


class PgConnection:
    """Connection wrapper exposing the small sqlite3-style API the app uses."""

    def __init__(self, raw_connection):
        self._raw = raw_connection

    def execute(self, sql, params=()):
        translated, id_table = _translate_sql(sql)
        cursor = self._raw.cursor()
        cursor.execute(translated, tuple(params) if params else None)
        return PgCursor(cursor, id_table)

    def executescript(self, script):
        # Used only for the schema; run as a single multi-statement command.
        self._raw.cursor().execute(script)

    def commit(self):
        self._raw.commit()

    def rollback(self):
        self._raw.rollback()

    def close(self):
        self._raw.close()


def _connect_postgres() -> PgConnection:
    if psycopg is None:
        raise RuntimeError("DATABASE_URL is set but the psycopg package is not installed.")
    url = database_url()
    # Supabase requires TLS; ask for it unless the URL already says otherwise.
    if "sslmode=" not in url and "localhost" not in url and "127.0.0.1" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    raw = psycopg.connect(
        url,
        row_factory=_row_factory,
        prepare_threshold=None,  # required for Supabase's transaction pooler
        connect_timeout=15,
    )
    return PgConnection(raw)


def get_db_connection() -> sqlite3.Connection:
    """Open a connection: PostgreSQL when DATABASE_URL is set, else the SQLite file."""
    if using_postgres():
        return _connect_postgres()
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
    if using_postgres():
        try:
            # An advisory lock keeps two starting workers from creating tables together.
            connection.execute("SELECT pg_advisory_xact_lock(727274)")
            connection.executescript(PG_SCHEMA_SQL)
            connection.commit()
        finally:
            connection.close()
        return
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
        opportunity_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(opportunities)")
        }
        if "season" not in opportunity_columns:
            # Existing listings keep working and are treated as 'any time'.
            connection.execute(
                """
                ALTER TABLE opportunities ADD COLUMN season TEXT NOT NULL DEFAULT 'any'
                    CHECK (season IN ('any', 'summer', 'winter'))
                """
            )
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
    print("Database initialized at", database_url().split("@")[-1] if using_postgres() else DATABASE_PATH)
