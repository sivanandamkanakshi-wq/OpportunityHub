"""Flask application and student account API for OpportunityHub."""

import csv
import io
import os
import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path
from functools import wraps
from urllib.parse import urlsplit

import click
from flask import Flask, Response, jsonify, request, send_from_directory, session
from werkzeug.routing import BaseConverter
from werkzeug.security import check_password_hash, generate_password_hash

if __package__:
    from .database import (
        DatabaseError,
        IntegrityError,
        get_db_connection,
        initialize_database,
        using_postgres,
    )
else:
    from database import (
        DatabaseError,
        IntegrityError,
        get_db_connection,
        initialize_database,
        using_postgres,
    )


app = Flask(__name__)
app.config.update(
    # Set this environment variable to a long random value before using sessions.
    SECRET_KEY=os.environ.get("OPPORTUNITYHUB_SECRET_KEY"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("OPPORTUNITYHUB_COOKIE_SECURE", "1") == "1",
    PERMANENT_SESSION_LIFETIME=timedelta(minutes=30),
)

# Permit the standard local static-server origins to call this API during development.
LOCAL_FRONTEND_ORIGINS = {
    "http://127.0.0.1:5500",
    "http://localhost:5500",
}
LOCAL_FRONTEND_API_PATHS = {
    "/api/opportunities",
    "/api/students/register",
    "/api/students/login",
    "/api/students/logout",
    "/api/students/me",
    "/api/students/dashboard",
    "/api/students/saved",
    "/api/students/applications",
    "/api/students/registrations",
    "/api/students/career-profile",
    "/api/students/matches",
    "/api/students/roadmap",
    "/api/students/career-skills",
    "/api/admin/career-insights",
    "/api/admin/login",
    "/api/admin/logout",
    "/api/admin/me",
    "/api/admin/dashboard",
    "/api/admin/opportunities",
    "/api/admin/opportunities/import/preview",
    "/api/admin/opportunities/import",
    "/api/admin/opportunities/import-template",
    "/api/admin/submissions",
    "/api/admin/students",
}


@app.after_request
def add_local_frontend_cors_headers(response):
    """Allow the local frontend server to call the API without opening CORS globally."""
    origin = request.headers.get("Origin")
    is_dynamic_api_path = (
        request.path.startswith("/api/students/saved/")
        or request.path.startswith("/api/admin/applications/")
        or request.path.startswith("/api/admin/opportunities/")
        or request.path.startswith("/api/admin/registrations/")
        or request.path.startswith("/api/students/roadmap/")
    )
    if (
        (request.path in LOCAL_FRONTEND_API_PATHS or is_dynamic_api_path)
        and origin in LOCAL_FRONTEND_ORIGINS
    ):
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.vary.add("Origin")
    return response


# Create the schema and apply the college-name migration before serving requests.
initialize_database()

# Built React app (created by `npm run build` in /frontend). Flask serves it in production
# so the site and the /api routes share one origin, which keeps session cookies working.
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 12
ADMIN_MIN_PASSWORD_LENGTH = 10
MAX_PASSWORD_LENGTH = 128
OPPORTUNITY_TYPES = {"internship", "job", "workshop", "hackathon", "scholarship"}
REGISTRATION_TYPES = {"workshop", "hackathon"}
APPLICATION_STATUSES = {
    "submitted",
    "reviewing",
    "interview",
    "accepted",
    "rejected",
    "withdrawn",
}
REGISTRATION_STATUSES = {"registered", "confirmed", "attended", "cancelled"}
WORK_MODES = {"remote", "onsite", "hybrid"}
SEASONS = {"any", "summer", "winter"}
SEASON_ALIASES = {"": "any", "all": "any", "anytime": "any", "any time": "any", "year-round": "any", "year round": "any"}


def _read_json_object():
    """Return a JSON object or a response explaining why the body is invalid."""
    if not request.is_json:
        return None, (jsonify({"error": "Content-Type must be application/json."}), 415)

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, (jsonify({"error": "Request body must be a JSON object."}), 400)

    return payload, None


def _required_text(payload, field, label, max_length, errors):
    """Read, trim, and validate a required text field."""
    value = payload.get(field)
    if not isinstance(value, str):
        errors[field] = f"{label} is required."
        return ""

    value = value.strip()
    if not value:
        errors[field] = f"{label} is required."
    elif len(value) > max_length:
        errors[field] = f"{label} must be {max_length} characters or fewer."
    return value


def _validate_opportunity_payload(payload):
    """Validate an admin opportunity create/update payload."""
    errors = {}
    title = _required_text(payload, "title", "Title", 160, errors)
    company_name = _required_text(payload, "company_name", "Company name", 160, errors)
    description = _required_text(payload, "description", "Description", 5000, errors)
    category = _required_text(payload, "category", "Category", 100, errors)
    location = _required_text(payload, "location", "Location", 160, errors)

    raw_type = payload.get("opportunity_type")
    opportunity_type = raw_type.strip().lower() if isinstance(raw_type, str) else ""
    if opportunity_type not in OPPORTUNITY_TYPES:
        errors["opportunity_type"] = (
            "Choose internship, job, workshop, hackathon, or scholarship."
        )

    raw_work_mode = payload.get("work_mode")
    work_mode = raw_work_mode.strip().lower() if isinstance(raw_work_mode, str) else ""
    if work_mode not in WORK_MODES:
        errors["work_mode"] = "Choose remote, onsite, or hybrid."

    raw_season = payload.get("season")
    season = raw_season.strip().lower() if isinstance(raw_season, str) else ("" if raw_season is None else None)
    season = SEASON_ALIASES.get(season, season)
    if season not in SEASONS:
        errors["season"] = "Choose summer, winter, or any time."

    application_url = payload.get("application_url")
    if application_url is None or application_url == "":
        application_url = None
    elif not isinstance(application_url, str):
        errors["application_url"] = "Application URL must be a URL."
    else:
        application_url = application_url.strip()
        parsed_url = urlsplit(application_url)
        if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
            errors["application_url"] = "Use a valid http or https application URL."

    expires_at = payload.get("expires_at")
    if expires_at in (None, ""):
        expires_at = None
    elif not isinstance(expires_at, str):
        errors["expires_at"] = "Expiry date must use YYYY-MM-DD."
    else:
        try:
            expires_at = date.fromisoformat(expires_at.strip()).isoformat()
        except ValueError:
            errors["expires_at"] = "Expiry date must use YYYY-MM-DD."

    if errors:
        return None, errors

    return {
        "title": title,
        "company_name": company_name,
        "description": description,
        "opportunity_type": opportunity_type,
        "category": category,
        "location": location,
        "work_mode": work_mode,
        "season": season,
        "application_url": application_url,
        "expires_at": expires_at,
    }, None


def _serialize_opportunity(row):
    """Convert an opportunity row and its derived date status into JSON fields."""
    opportunity = dict(row)
    expires_at = opportunity.get("expires_at")
    opportunity["status"] = (
        "active"
        if expires_at is None or expires_at >= date.today().isoformat()
        else "expired"
    )
    return opportunity


def _opportunity_select_sql():
    return """
        SELECT id, title, company_name, description, opportunity_type,
               category, location, work_mode, season, application_url, expires_at,
               created_by_admin_id, created_at, updated_at
        FROM opportunities
    """


def _session_key_is_configured():
    return bool(app.config.get("SECRET_KEY"))


def student_required(view_function):
    """Require a signed-in student session for a route."""
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not _session_key_is_configured():
            return jsonify({"error": "Student sessions are not configured."}), 503
        if type(session.get("student_id")) is not int or "admin_id" in session:
            return jsonify({"error": "Student login is required."}), 401
        return view_function(*args, **kwargs)

    return wrapped_view


def admin_required(view_function):
    """Require the separately authenticated owner-admin session."""
    @wraps(view_function)
    def wrapped_view(*args, **kwargs):
        if not _session_key_is_configured():
            return jsonify({"error": "Administrator sessions are not configured."}), 503
        if type(session.get("admin_id")) is not int or "student_id" in session:
            return jsonify({"error": "Administrator login is required."}), 401
        return view_function(*args, **kwargs)

    return wrapped_view


@app.cli.command("init-admin")
def initialize_owner_admin():
    """Interactively provision the one owner administrator; no public signup exists."""
    connection = get_db_connection()
    try:
        existing_admin = connection.execute(
            "SELECT 1 FROM admins LIMIT 1"
        ).fetchone()
    finally:
        connection.close()

    if existing_admin:
        raise click.ClickException("The owner administrator account is already initialized.")

    full_name = click.prompt("Owner full name").strip()
    email = click.prompt("Owner email").strip().lower()
    password = click.prompt(
        "Admin password",
        hide_input=True,
        confirmation_prompt=True,
    )

    errors = []
    if not full_name or len(full_name) > 120:
        errors.append("Full name must be between 1 and 120 characters.")
    if len(email) > 254 or not EMAIL_PATTERN.fullmatch(email):
        errors.append("Enter a valid owner email address.")
    if not ADMIN_MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        errors.append(
            f"Password must be between {ADMIN_MIN_PASSWORD_LENGTH} and "
            f"{MAX_PASSWORD_LENGTH} characters."
        )
    if errors:
        raise click.ClickException(" ".join(errors))

    password_hash = generate_password_hash(password)
    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM admins LIMIT 1").fetchone():
            raise click.ClickException("The owner administrator account is already initialized.")
        connection.execute(
            """
            INSERT INTO admins (id, full_name, email, password_hash)
            VALUES (1, ?, ?, ?)
            """,
            (full_name, email, password_hash),
        )
        connection.commit()
    except IntegrityError as error:
        connection.rollback()
        raise click.ClickException(
            "Could not initialize the owner administrator; verify the database state."
        ) from error
    except click.ClickException:
        connection.rollback()
        raise
    finally:
        connection.close()

    click.echo(f"Owner administrator initialized for {email}.")


@app.get("/api/health")
def health_check():
    """Return a simple response to confirm the API is running."""
    return jsonify(
        {
            "status": "success",
            "message": "OpportunityHub backend is running",
            "database": "postgres" if using_postgres() else "sqlite",
        }
    )


@app.get("/api/opportunities")
@student_required
def list_public_opportunities():
    """Return current opportunities only to authenticated students."""
    connection = get_db_connection()
    try:
        opportunities = connection.execute(
            """
            SELECT id, title, company_name, description, opportunity_type,
                   category, location, work_mode, season, application_url, expires_at
            FROM opportunities
            WHERE expires_at IS NULL OR date(expires_at) >= date('now')
            ORDER BY created_at DESC, id DESC
            LIMIT 50
            """
        ).fetchall()
    finally:
        connection.close()

    return jsonify(
        {"opportunities": [_serialize_opportunity(row) for row in opportunities]}
    )


@app.post("/api/students/register")
def register_student():
    """Validate and create a student account with a hashed password."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    errors = {}
    full_name = _required_text(payload, "full_name", "Full name", 120, errors)
    email = _required_text(payload, "email", "Email", 254, errors).lower()
    college_name = _required_text(payload, "college_name", "College name", 200, errors)
    password = payload.get("password")

    if email and not EMAIL_PATTERN.fullmatch(email):
        errors["email"] = "Enter a valid email address."
    if not isinstance(password, str):
        errors["password"] = "Password is required."
    elif not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        errors["password"] = (
            f"Password must be between {MIN_PASSWORD_LENGTH} "
            f"and {MAX_PASSWORD_LENGTH} characters."
        )

    if errors:
        return jsonify({"error": "Please correct the registration fields.", "fields": errors}), 400

    password_hash = generate_password_hash(password)
    connection = get_db_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO students (full_name, email, password_hash, college_name)
            VALUES (?, ?, ?, ?)
            """,
            (full_name, email, password_hash, college_name),
        )
        connection.commit()
        student_id = cursor.lastrowid
    except IntegrityError:
        connection.rollback()
        existing_student = connection.execute(
            "SELECT 1 FROM students WHERE lower(trim(email)) = ?",
            (email,),
        ).fetchone()
        if existing_student:
            return jsonify({"error": "An account with this email already exists."}), 409
        raise
    finally:
        connection.close()

    return jsonify(
        {
            "status": "success",
            "message": "Student account created.",
            "student": {
                "id": student_id,
                "full_name": full_name,
                "email": email,
                "college_name": college_name,
            },
        }
    ), 201


@app.post("/api/students/login")
def login_student():
    """Verify student credentials and start a signed session."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(email, str) or not EMAIL_PATTERN.fullmatch(email.strip()):
        return jsonify({"error": "Enter a valid email address."}), 400
    if not isinstance(password, str) or not password:
        return jsonify({"error": "Password is required."}), 400
    if len(password) > MAX_PASSWORD_LENGTH:
        return jsonify({"error": "Password is too long."}), 400
    if not _session_key_is_configured():
        return jsonify({"error": "Student sessions are not configured."}), 503

    connection = get_db_connection()
    try:
        student = connection.execute(
            """
            SELECT id, full_name, email, college_name, password_hash
            FROM students
            WHERE lower(trim(email)) = ?
            """,
            (email.strip().lower(),),
        ).fetchone()
    finally:
        connection.close()

    if student is None or not check_password_hash(student["password_hash"], password):
        return jsonify({"error": "Invalid email or password."}), 401

    # Discard any old session data before assigning the authenticated identity.
    session.clear()
    session["student_id"] = student["id"]
    session.permanent = True

    return jsonify(
        {
            "status": "success",
            "message": "Student login successful.",
            "student": {
                "id": student["id"],
                "full_name": student["full_name"],
                "email": student["email"],
                "college_name": student["college_name"],
            },
        }
    )


@app.post("/api/admin/login")
def login_admin():
    """Verify the owner administrator and start a separate signed session."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    email = payload.get("email")
    password = payload.get("password")
    if not isinstance(email, str) or not EMAIL_PATTERN.fullmatch(email.strip()):
        return jsonify({"error": "Enter a valid administrator email address."}), 400
    if not isinstance(password, str) or not password:
        return jsonify({"error": "Password is required."}), 400
    if len(password) > MAX_PASSWORD_LENGTH:
        return jsonify({"error": "Password is too long."}), 400
    if not _session_key_is_configured():
        return jsonify({"error": "Administrator sessions are not configured."}), 503

    connection = get_db_connection()
    try:
        admin = connection.execute(
            """
            SELECT id, full_name, email, password_hash
            FROM admins
            WHERE lower(trim(email)) = ?
            """,
            (email.strip().lower(),),
        ).fetchone()
    finally:
        connection.close()

    if admin is None or not check_password_hash(admin["password_hash"], password):
        return jsonify({"error": "Invalid administrator email or password."}), 401

    session.clear()
    session["admin_id"] = admin["id"]
    session.permanent = True

    return jsonify(
        {
            "status": "success",
            "message": "Administrator login successful.",
            "admin": {
                "id": admin["id"],
                "full_name": admin["full_name"],
                "email": admin["email"],
            },
        }
    )


@app.post("/api/admin/logout")
@admin_required
def logout_admin():
    """Clear the owner administrator session."""
    session.clear()
    return jsonify({"status": "success", "message": "Administrator logged out."})


@app.get("/api/admin/me")
@admin_required
def get_current_admin():
    """Return the authenticated administrator without exposing credential data."""
    connection = get_db_connection()
    try:
        admin = connection.execute(
            "SELECT id, full_name, email FROM admins WHERE id = ?",
            (session["admin_id"],),
        ).fetchone()
    finally:
        connection.close()

    if admin is None:
        session.clear()
        return jsonify({"error": "Administrator account was not found."}), 401

    return jsonify(
        {
            "status": "success",
            "admin": {
                "id": admin["id"],
                "full_name": admin["full_name"],
                "email": admin["email"],
            },
        }
    )


@app.post("/api/students/logout")
def logout_student():
    """Clear the current student session."""
    if not _session_key_is_configured():
        return jsonify({"error": "Student sessions are not configured."}), 503
    session.clear()
    return jsonify({"status": "success", "message": "Student logged out."})


@app.get("/api/students/me")
@student_required
def get_current_student():
    """Return the signed-in student's profile without password data."""
    connection = get_db_connection()
    try:
        student = connection.execute(
            """
            SELECT id, full_name, email, college_name, created_at
            FROM students
            WHERE id = ?
            """,
            (session["student_id"],),
        ).fetchone()
    finally:
        connection.close()

    if student is None:
        session.clear()
        return jsonify({"error": "Student account was not found."}), 401

    return jsonify(
        {
            "status": "success",
            "student": {
                "id": student["id"],
                "full_name": student["full_name"],
                "email": student["email"],
                "college_name": student["college_name"],
                "created_at": student["created_at"],
            },
        }
    )





CAREER_SKILL_PATHS = {
    "full stack developer": [
        ("html", "HTML", "Structure accessible web pages."),
        ("css", "CSS", "Build responsive layouts and styling."),
        ("javascript", "JavaScript", "Create interactive browser experiences."),
        ("python", "Python", "Learn programming, functions and OOP."),
        ("flask", "Flask", "Build backend APIs and server-side features."),
        ("react", "React", "Build component-based user interfaces."),
        ("sql", "SQL & Databases", "Model data and write queries."),
        ("git", "Git & GitHub", "Version control and collaboration."),
        ("rest", "REST APIs", "Design and consume HTTP APIs."),
        ("deployment", "Deployment", "Deploy and monitor full-stack applications.")
    ],
    "frontend developer": [
        ("html", "HTML", "Semantic and accessible page structure."),
        ("css", "CSS", "Responsive layouts, Flexbox and Grid."),
        ("javascript", "JavaScript", "DOM, events, async and browser APIs."),
        ("react", "React", "Components, hooks and state management."),
        ("typescript", "TypeScript", "Typed JavaScript for maintainable apps."),
        ("git", "Git & GitHub", "Version control and collaboration."),
        ("testing", "Frontend Testing", "Test components and user flows."),
        ("deployment", "Deployment", "Build and publish frontend applications.")
    ],
    "backend developer": [
        ("python", "Python", "Programming, data structures and OOP."),
        ("flask", "Flask", "Routing, validation and backend services."),
        ("sql", "SQL & Databases", "Schema design, joins and transactions."),
        ("rest", "REST APIs", "HTTP methods, status codes and API design."),
        ("auth", "Authentication", "Sessions, password hashing and authorization."),
        ("git", "Git & GitHub", "Version control and collaboration."),
        ("testing", "Backend Testing", "Unit and integration testing."),
        ("deployment", "Deployment", "Deploy APIs and configure production settings.")
    ],
    "data analyst": [
        ("excel", "Excel", "Clean, organize and analyze tabular data."),
        ("sql", "SQL", "Query and aggregate relational data."),
        ("python", "Python", "Analyze data with Python."),
        ("pandas", "Pandas", "Clean and transform datasets."),
        ("visualization", "Data Visualization", "Communicate findings with charts."),
        ("statistics", "Statistics", "Understand distributions and inference."),
        ("powerbi", "Power BI", "Build interactive business dashboards.")
    ],
    "ai engineer": [
        ("python", "Python", "Programming and data structures."),
        ("math", "Math & Statistics", "Linear algebra, probability and calculus basics."),
        ("numpy", "NumPy", "Numerical computing."),
        ("pandas", "Pandas", "Prepare and explore datasets."),
        ("ml", "Machine Learning", "Train and evaluate ML models."),
        ("deep-learning", "Deep Learning", "Neural networks and model training."),
        ("apis", "Model APIs", "Integrate and serve AI models."),
        ("git", "Git & GitHub", "Version control and collaboration.")
    ],
        "cybersecurity": [
        ("networking", "Computer Networking", "Understand networks and protocols."),
        ("linux", "Linux", "Learn Linux commands and administration."),
        ("python", "Python", "Learn scripting and automation."),
        ("security", "Security Fundamentals", "Understand security principles."),
        ("cryptography", "Cryptography", "Learn encryption and hashing."),
        ("web-security", "Web Security", "Understand common web vulnerabilities."),
        ("ethical-hacking", "Ethical Hacking", "Learn authorized security testing."),
        ("incident-response", "Incident Response", "Learn security monitoring and response.")
    ],
    "cloud computing": [
        ("linux", "Linux", "Learn Linux administration."),
        ("networking", "Networking", "Understand cloud networking."),
        ("python", "Python", "Learn automation with Python."),
        ("aws", "AWS", "Understand Amazon cloud services."),
        ("azure", "Microsoft Azure", "Learn Azure cloud services."),
        ("docker", "Docker", "Learn containerization."),
        ("kubernetes", "Kubernetes", "Manage containerized applications."),
        ("deployment", "Deployment", "Deploy and monitor applications.")
    ],
    "ui ux designer": [
        ("design", "Design Principles", "Learn visual design fundamentals."),
        ("figma", "Figma", "Create interface designs and prototypes."),
        ("wireframing", "Wireframing", "Plan interface structures."),
        ("prototyping", "Prototyping", "Create interactive prototypes."),
        ("typography", "Typography", "Understand fonts and readability."),
        ("color-theory", "Color Theory", "Learn effective color combinations."),
        ("user-research", "User Research", "Understand user needs."),
        ("usability", "Usability Testing", "Evaluate user experiences.")
    ],
    "mobile app developer": [
        ("programming", "Programming Fundamentals", "Learn programming concepts."),
        ("java", "Java", "Learn Java programming."),
        ("kotlin", "Kotlin", "Develop Android applications."),
        ("dart", "Dart", "Learn Dart programming."),
        ("flutter", "Flutter", "Build cross-platform mobile applications."),
        ("api", "API Integration", "Connect applications to backend APIs."),
        ("database", "Mobile Databases", "Store and manage application data."),
        ("testing", "Mobile Testing", "Test mobile applications.")
    ],
    "devops engineer": [
        ("linux", "Linux", "Learn Linux administration."),
        ("python", "Python", "Automate development workflows."),
        ("git", "Git & GitHub", "Manage source code."),
        ("docker", "Docker", "Build and manage containers."),
        ("kubernetes", "Kubernetes", "Orchestrate containers."),
        ("ci-cd", "CI/CD", "Automate build and deployment pipelines."),
        ("cloud", "Cloud Platforms", "Understand cloud infrastructure."),
        ("monitoring", "Monitoring", "Monitor application performance.")
    ],
    
}

def _career_path_key(value):
    value = re.sub(r"[^a-z0-9 ]", " ", str(value or "").lower())
    value = " ".join(value.split())
    aliases = {
        "fsd": "full stack developer",
        "fullstack developer": "full stack developer",
        "full stack development": "full stack developer",
        "frontend development": "frontend developer",
        "front end developer": "frontend developer",
        "backend development": "backend developer",
        "back end developer": "backend developer",
        "data analytics": "data analyst",
        "ai ml engineer": "ai engineer",
        "artificial intelligence engineer": "ai engineer",
    }
    return aliases.get(value, value)

@app.get("/api/students/career-skills")
@student_required
def get_career_skills():
    connection = get_db_connection()
    try:
        profile = connection.execute(
            "SELECT career_goal FROM student_career_profiles WHERE student_id = ?",
            (session["student_id"],)
        ).fetchone()
        goal = profile["career_goal"] if profile else ""
        path_key = _career_path_key(goal)
        skills = CAREER_SKILL_PATHS.get(path_key, [])
        saved = connection.execute(
            "SELECT skill_key, status FROM student_skill_progress WHERE student_id = ? AND career_goal = ?",
            (session["student_id"], goal)
        ).fetchall()
    finally:
        connection.close()
    statuses = {row["skill_key"]: row["status"] for row in saved}
    items = [{"key": key, "name": name, "detail": detail,
              "status": statuses.get(key, "beginner")} for key, name, detail in skills]
    return jsonify({"career_goal": goal, "supported": bool(skills), "skills": items,
                    "completed": sum(x["status"] == "completed" for x in items),
                    "total": len(items)})

@app.put("/api/students/career-skills/<skill_key>")
@student_required
def update_career_skill(skill_key):
    payload = request.get_json(silent=True) or {}
    status = payload.get("status")
    if status not in {"beginner", "learning", "completed"}:
        return jsonify({"error": "Status must be beginner, learning or completed."}), 400
    connection = get_db_connection()
    try:
        profile = connection.execute(
            "SELECT career_goal FROM student_career_profiles WHERE student_id = ?",
            (session["student_id"],)
        ).fetchone()
        goal = profile["career_goal"] if profile else ""
        allowed = {item[0] for item in CAREER_SKILL_PATHS.get(_career_path_key(goal), [])}
        if skill_key not in allowed:
            return jsonify({"error": "This skill is not part of your selected career path."}), 404
        connection.execute("""
            INSERT INTO student_skill_progress (student_id, career_goal, skill_key, status, updated_at)
            VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(student_id, career_goal, skill_key)
            DO UPDATE SET status=excluded.status, updated_at=CURRENT_TIMESTAMP
        """, (session["student_id"], goal, skill_key, status))
        connection.commit()
    finally:
        connection.close()
    return jsonify({"status": "success", "skill_status": status})


CAREER_ROADMAP = [
    {"key": "html-css", "title": "HTML & CSS foundations", "detail": "Build accessible, responsive page layouts."},
    {"key": "javascript", "title": "JavaScript fundamentals", "detail": "Learn DOM, events, async code and APIs."},
    {"key": "python", "title": "Python programming", "detail": "Practice functions, data structures and OOP."},
    {"key": "sql", "title": "SQL & databases", "detail": "Design tables and write useful queries."},
    {"key": "flask", "title": "Backend with Flask", "detail": "Build REST APIs, authentication and validation."},
    {"key": "react", "title": "React frontend", "detail": "Create reusable components and manage state."},
    {"key": "git", "title": "Git & GitHub", "detail": "Track changes and collaborate with branches."},
    {"key": "portfolio", "title": "Build a full-stack project", "detail": "Ship and document a project using your own data."},
]


@app.get("/api/students/career-profile")
@student_required
def get_career_profile():
    connection = get_db_connection()
    try:
        row = connection.execute(
            "SELECT * FROM student_career_profiles WHERE student_id = ?",
            (session["student_id"],),
        ).fetchone()
    finally:
        connection.close()
    fields = ("education", "graduation_year", "skills", "interests",
              "career_goal", "portfolio_url", "linkedin_url")
    profile = {field: (row[field] if row else "") for field in fields}
    return jsonify({"status": "success", "profile": profile})


@app.put("/api/students/career-profile")
@student_required
def update_career_profile():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON profile is required."}), 400
    fields = ("education", "graduation_year", "skills", "interests",
              "career_goal", "portfolio_url", "linkedin_url")
    values = {field: str(payload.get(field, "")).strip() for field in fields}
    limits = {"education": 120, "graduation_year": 4, "skills": 1000,
              "interests": 600, "career_goal": 120, "portfolio_url": 300,
              "linkedin_url": 300}
    for field, value in values.items():
        if len(value) > limits[field]:
            return jsonify({"error": f"{field.replace('_', ' ').title()} is too long."}), 400
    for field in ("portfolio_url", "linkedin_url"):
        value = values[field]
        if value and urlsplit(value).scheme not in {"http", "https"}:
            return jsonify({"error": f"{field.replace('_', ' ').title()} must start with http:// or https://."}), 400
    connection = get_db_connection()
    try:
        connection.execute(
            """
            INSERT INTO student_career_profiles
                (student_id, education, graduation_year, skills, interests,
                 career_goal, portfolio_url, linkedin_url, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(student_id) DO UPDATE SET
                education=excluded.education, graduation_year=excluded.graduation_year,
                skills=excluded.skills, interests=excluded.interests,
                career_goal=excluded.career_goal, portfolio_url=excluded.portfolio_url,
                linkedin_url=excluded.linkedin_url, updated_at=CURRENT_TIMESTAMP
            """,
            (session["student_id"], *(values[field] for field in fields)),
        )
        connection.commit()
    finally:
        connection.close()
    return jsonify({"status": "success", "profile": values})


@app.get("/api/students/roadmap")
@student_required
def get_student_roadmap():
    connection = get_db_connection()
    try:
        rows = connection.execute(
            "SELECT item_key FROM student_roadmap_progress WHERE student_id = ?",
            (session["student_id"],),
        ).fetchall()
    finally:
        connection.close()
    completed = {row["item_key"] for row in rows}
    items = [{**item, "completed": item["key"] in completed} for item in CAREER_ROADMAP]
    return jsonify({"status": "success", "items": items,
                    "completed": len(completed), "total": len(items)})


@app.put("/api/students/roadmap/<item_key>")
@student_required
def update_student_roadmap_item(item_key):
    if item_key not in {item["key"] for item in CAREER_ROADMAP}:
        return jsonify({"error": "Unknown roadmap item."}), 404
    payload = request.get_json(silent=True) or {}
    if type(payload.get("completed")) is not bool:
        return jsonify({"error": "completed must be true or false."}), 400
    connection = get_db_connection()
    try:
        if payload["completed"]:
            connection.execute(
                "INSERT OR IGNORE INTO student_roadmap_progress (student_id, item_key) VALUES (?, ?)",
                (session["student_id"], item_key),
            )
        else:
            connection.execute(
                "DELETE FROM student_roadmap_progress WHERE student_id = ? AND item_key = ?",
                (session["student_id"], item_key),
            )
        connection.commit()
    finally:
        connection.close()
    return jsonify({"status": "success", "completed": payload["completed"]})


@app.get("/api/students/matches")
@student_required
def get_student_matches():
    connection = get_db_connection()
    try:
        profile = connection.execute(
            "SELECT skills, interests, career_goal FROM student_career_profiles WHERE student_id = ?",
            (session["student_id"],),
        ).fetchone()
        if not profile or not any(str(profile[field] or "").strip()
                                  for field in ("skills", "interests", "career_goal")):
            return jsonify({"status": "success", "matches": [], "needs_profile": True})
        terms = []
        for field in ("skills", "interests", "career_goal"):
            terms.extend(part.strip().lower() for part in re.split(r"[,;\n]", profile[field] or "")
                         if len(part.strip()) > 1)
        path_key = _career_path_key(profile["career_goal"] or "")
        terms.extend(name.lower() for _, name, _ in CAREER_SKILL_PATHS.get(path_key, []))
        terms = list(dict.fromkeys(terms))[:40]
        rows = connection.execute(
            """
            SELECT id, title, company_name, description, opportunity_type, category,
                   location, work_mode, season, application_url, expires_at
            FROM opportunities
            WHERE expires_at IS NULL OR date(expires_at) >= date('now')
            ORDER BY created_at DESC
            """
        ).fetchall()
        matches = []
        for row in rows:
            searchable = " ".join(str(row[field] or "").lower()
                                  for field in ("title", "company_name", "description",
                                                "opportunity_type", "category", "location"))
            score = sum(1 for term in terms if term in searchable)
            if score:
                matches.append(({key: row[key] for key in row.keys()}, score))
        matches.sort(key=lambda entry: (-entry[1], entry[0]["title"].lower()))
        output = []
        for item, score in matches[:8]:
            item["match_score"] = round(score / max(len(terms), 1) * 100)
            output.append(item)
    finally:
        connection.close()
    return jsonify({"status": "success", "matches": output, "needs_profile": False})


@app.get("/api/students/dashboard")
@student_required
def get_student_dashboard():
    """Return only the signed-in student's profile and dashboard records."""
    search_term = request.args.get("q", "").strip()
    opportunity_type = request.args.get("type", "").strip().lower()
    category = request.args.get("category", "").strip()
    season_filter = request.args.get("season", "").strip().lower()
    if opportunity_type and opportunity_type not in OPPORTUNITY_TYPES:
        return jsonify({"error": "Unsupported opportunity type."}), 400
    if season_filter and season_filter not in {"summer", "winter"}:
        return jsonify({"error": "Season must be summer or winter."}), 400
    if len(category) > 100:
        return jsonify({"error": "Category must be 100 characters or fewer."}), 400

    conditions = ["(expires_at IS NULL OR date(expires_at) >= date('now'))"]
    parameters = []
    if opportunity_type:
        conditions.append("opportunity_type = ?")
        parameters.append(opportunity_type)
    if season_filter:
        conditions.append("season = ?")
        parameters.append(season_filter)
    if category:
        conditions.append("lower(category) = lower(?)")
        parameters.append(category)
    if search_term:
        conditions.append(
            """
            (
                lower(title) LIKE lower(?) OR
                lower(company_name) LIKE lower(?) OR
                lower(description) LIKE lower(?) OR
                lower(category) LIKE lower(?) OR
                lower(location) LIKE lower(?)
            )
            """
        )
        search_pattern = f"%{search_term}%"
        parameters.extend([search_pattern] * 5)

    student_id = session["student_id"]
    connection = get_db_connection()
    try:
        student = connection.execute(
            """
            SELECT id, full_name, email, college_name, created_at
            FROM students
            WHERE id = ?
            """,
            (student_id,),
        ).fetchone()
        if student is None:
            session.clear()
            return jsonify({"error": "Student account was not found."}), 401

        opportunities = connection.execute(
            _opportunity_select_sql()
            + " WHERE "
            + " AND ".join(conditions)
            + " ORDER BY created_at DESC, id DESC LIMIT 100",
            parameters,
        ).fetchall()
        categories = connection.execute(
            """
            SELECT category
            FROM opportunities
            WHERE expires_at IS NULL OR date(expires_at) >= date('now')
            GROUP BY category
            ORDER BY lower(category), category
            """
        ).fetchall()
        saved = connection.execute(
            """
            SELECT o.id, o.title, o.company_name, o.description,
                   o.opportunity_type, o.category, o.location, o.work_mode, o.season,
                   o.application_url, o.expires_at, o.created_by_admin_id,
                   o.created_at, o.updated_at, s.created_at AS saved_at
            FROM saved_opportunities AS s
            JOIN opportunities AS o ON o.id = s.opportunity_id
            WHERE s.student_id = ?
            ORDER BY s.created_at DESC
            """,
            (student_id,),
        ).fetchall()
        applications = connection.execute(
            """
            SELECT a.id AS application_id, a.status AS application_status,
                   a.applied_at, a.updated_at AS application_updated_at,
                   o.id AS opportunity_id, o.title, o.company_name,
                   o.opportunity_type, o.category, o.location, o.work_mode,
                   o.application_url, o.expires_at
            FROM applications AS a
            JOIN opportunities AS o ON o.id = a.opportunity_id
            WHERE a.student_id = ?
            ORDER BY a.applied_at DESC
            """,
            (student_id,),
        ).fetchall()
        registrations = connection.execute(
            """
            SELECT r.id AS registration_id, r.status AS registration_status,
                   r.registered_at, r.updated_at AS registration_updated_at,
                   o.id AS opportunity_id, o.title, o.company_name,
                   o.opportunity_type, o.category, o.location, o.work_mode,
                   o.application_url, o.expires_at
            FROM registrations AS r
            JOIN opportunities AS o ON o.id = r.opportunity_id
            WHERE r.student_id = ?
            ORDER BY r.registered_at DESC
            """,
            (student_id,),
        ).fetchall()
    finally:
        connection.close()

    serialized_applications = []
    for application in applications:
        item = dict(application)
        expires_at = item.get("expires_at")
        item["opportunity_status"] = (
            "active"
            if expires_at is None or expires_at >= date.today().isoformat()
            else "expired"
        )
        serialized_applications.append(item)

    serialized_registrations = []
    for registration in registrations:
        item = dict(registration)
        expires_at = item.get("expires_at")
        item["opportunity_status"] = (
            "active"
            if expires_at is None or expires_at >= date.today().isoformat()
            else "expired"
        )
        serialized_registrations.append(item)

    return jsonify(
        {
            "student": dict(student),
            "opportunities": [_serialize_opportunity(row) for row in opportunities],
            "categories": [row["category"] for row in categories],
            "saved_opportunities": [_serialize_opportunity(row) for row in saved],
            "applications": serialized_applications,
            "registrations": serialized_registrations,
        }
    )


@app.post("/api/students/saved")
@student_required
def save_student_opportunity():
    """Save an active opportunity for the authenticated student."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    opportunity_id = payload.get("opportunity_id")
    if type(opportunity_id) is not int or opportunity_id < 1:
        return jsonify({"error": "A valid opportunity_id is required."}), 400

    connection = get_db_connection()
    try:
        opportunity = connection.execute(
            """
            SELECT 1 FROM opportunities
            WHERE id = ? AND (expires_at IS NULL OR date(expires_at) >= date('now'))
            """,
            (opportunity_id,),
        ).fetchone()
        if opportunity is None:
            return jsonify({"error": "Active opportunity not found."}), 404

        try:
            connection.execute(
                """
                INSERT INTO saved_opportunities (student_id, opportunity_id)
                VALUES (?, ?)
                """,
                (session["student_id"], opportunity_id),
            )
            connection.commit()
        except IntegrityError:
            connection.rollback()
            existing = connection.execute(
                """
                SELECT 1 FROM saved_opportunities
                WHERE student_id = ? AND opportunity_id = ?
                """,
                (session["student_id"], opportunity_id),
            ).fetchone()
            if existing:
                return jsonify({"error": "Opportunity is already saved."}), 409
            raise
    finally:
        connection.close()

    return jsonify({"status": "success", "message": "Opportunity saved."}), 201


@app.delete("/api/students/saved/<int:opportunity_id>")
@student_required
def remove_saved_student_opportunity(opportunity_id):
    """Remove a saved opportunity belonging to the authenticated student."""
    connection = get_db_connection()
    try:
        cursor = connection.execute(
            """
            DELETE FROM saved_opportunities
            WHERE student_id = ? AND opportunity_id = ?
            """,
            (session["student_id"], opportunity_id),
        )
        connection.commit()
    finally:
        connection.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Saved opportunity not found."}), 404
    return jsonify({"status": "success", "message": "Saved opportunity removed."})


@app.get("/api/students/applications")
@student_required
def get_student_applications():
    """Return applications owned by the authenticated student only."""
    connection = get_db_connection()
    try:
        applications = connection.execute(
            """
            SELECT a.id AS application_id, a.status AS application_status,
                   a.applied_at, a.updated_at AS application_updated_at,
                   o.id AS opportunity_id, o.title, o.company_name,
                   o.opportunity_type, o.category, o.location, o.work_mode,
                   o.application_url, o.expires_at
            FROM applications AS a
            JOIN opportunities AS o ON o.id = a.opportunity_id
            WHERE a.student_id = ?
            ORDER BY a.applied_at DESC
            """,
            (session["student_id"],),
        ).fetchall()
    finally:
        connection.close()

    return jsonify({"applications": [dict(row) for row in applications]})


@app.post("/api/students/applications")
@student_required
def apply_to_opportunity():
    """Record an application for an internship, job, or legacy scholarship."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    opportunity_id = payload.get("opportunity_id")
    if type(opportunity_id) is not int or opportunity_id < 1:
        return jsonify({"error": "A valid opportunity_id is required."}), 400

    connection = get_db_connection()
    try:
        opportunity = connection.execute(
            """
            SELECT id, opportunity_type FROM opportunities
            WHERE id = ? AND (expires_at IS NULL OR date(expires_at) >= date('now'))
            """,
            (opportunity_id,),
        ).fetchone()
        if opportunity is None:
            return jsonify({"error": "Active opportunity not found."}), 404
        if opportunity["opportunity_type"] in REGISTRATION_TYPES:
            return jsonify(
                {"error": "Workshops and hackathons require registration, not an application."}
            ), 400

        try:
            cursor = connection.execute(
                """
                INSERT INTO applications (student_id, opportunity_id)
                VALUES (?, ?)
                """,
                (session["student_id"], opportunity_id),
            )
            connection.commit()
        except IntegrityError:
            connection.rollback()
            existing = connection.execute(
                """
                SELECT id FROM applications
                WHERE student_id = ? AND opportunity_id = ?
                """,
                (session["student_id"], opportunity_id),
            ).fetchone()
            if existing:
                return jsonify({"error": "You have already applied to this opportunity."}), 409
            raise
    finally:
        connection.close()

    return jsonify(
        {
            "status": "success",
            "message": "Application recorded.",
            "application_id": cursor.lastrowid,
        }
    ), 201


@app.get("/api/students/registrations")
@student_required
def get_student_registrations():
    """Return registrations owned by the authenticated student only."""
    connection = get_db_connection()
    try:
        registrations = connection.execute(
            """
            SELECT r.id AS registration_id, r.status AS registration_status,
                   r.registered_at, r.updated_at AS registration_updated_at,
                   o.id AS opportunity_id, o.title, o.company_name,
                   o.opportunity_type, o.category, o.location, o.work_mode,
                   o.application_url, o.expires_at
            FROM registrations AS r
            JOIN opportunities AS o ON o.id = r.opportunity_id
            WHERE r.student_id = ?
            ORDER BY r.registered_at DESC
            """,
            (session["student_id"],),
        ).fetchall()
    finally:
        connection.close()

    return jsonify({"registrations": [dict(row) for row in registrations]})


@app.post("/api/students/registrations")
@student_required
def register_for_opportunity():
    """Record a workshop or hackathon registration for the current student."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response

    opportunity_id = payload.get("opportunity_id")
    if type(opportunity_id) is not int or opportunity_id < 1:
        return jsonify({"error": "A valid opportunity_id is required."}), 400

    connection = get_db_connection()
    try:
        opportunity = connection.execute(
            """
            SELECT id, opportunity_type FROM opportunities
            WHERE id = ? AND (expires_at IS NULL OR date(expires_at) >= date('now'))
            """,
            (opportunity_id,),
        ).fetchone()
        if opportunity is None:
            return jsonify({"error": "Active opportunity not found."}), 404
        if opportunity["opportunity_type"] not in REGISTRATION_TYPES:
            return jsonify(
                {"error": "Only workshop and hackathon opportunities accept registrations."}
            ), 400

        try:
            cursor = connection.execute(
                """
                INSERT INTO registrations (student_id, opportunity_id)
                VALUES (?, ?)
                """,
                (session["student_id"], opportunity_id),
            )
            connection.commit()
        except IntegrityError:
            connection.rollback()
            existing = connection.execute(
                """
                SELECT id FROM registrations
                WHERE student_id = ? AND opportunity_id = ?
                """,
                (session["student_id"], opportunity_id),
            ).fetchone()
            if existing:
                return jsonify({"error": "You are already registered for this opportunity."}), 409
            raise
    finally:
        connection.close()

    return jsonify(
        {
            "status": "success",
            "message": "Registration recorded.",
            "registration_id": cursor.lastrowid,
        }
    ), 201


@app.get("/api/admin/dashboard")
@admin_required
def get_admin_dashboard():
    """Return database-backed administrator statistics and recent activity."""
    connection = get_db_connection()
    try:
        admin = connection.execute(
            "SELECT id, full_name, email FROM admins WHERE id = ?",
            (session["admin_id"],),
        ).fetchone()
        if admin is None:
            session.clear()
            return jsonify({"error": "Administrator account was not found."}), 401

        student_count = connection.execute(
            "SELECT COUNT(*) FROM students"
        ).fetchone()[0]
        opportunity_stats = connection.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE
                       WHEN expires_at IS NULL OR date(expires_at) >= date('now')
                       THEN 1 ELSE 0
                   END) AS active,
                   SUM(CASE
                       WHEN expires_at IS NOT NULL AND date(expires_at) < date('now')
                       THEN 1 ELSE 0
                   END) AS expired
            FROM opportunities
            """
        ).fetchone()
        activities = connection.execute(
            """
            SELECT event_type, summary, occurred_at
            FROM (
                SELECT 'student_registered' AS event_type,
                       full_name AS summary, created_at AS occurred_at
                FROM students
                UNION ALL
                SELECT 'opportunity_created', title, created_at
                FROM opportunities
                UNION ALL
                SELECT 'application_submitted',
                       students.full_name || ' applied to ' || opportunities.title,
                       applications.applied_at
                FROM applications
                JOIN students ON students.id = applications.student_id
                JOIN opportunities ON opportunities.id = applications.opportunity_id
                UNION ALL
                SELECT 'registration_submitted',
                       students.full_name || ' registered for ' || opportunities.title,
                       registrations.registered_at
                FROM registrations
                JOIN students ON students.id = registrations.student_id
                JOIN opportunities ON opportunities.id = registrations.opportunity_id
            )
            ORDER BY occurred_at DESC
            LIMIT 10
            """
        ).fetchall()
        submission_counts = connection.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM applications) AS applications,
                (SELECT COUNT(*) FROM registrations) AS registrations
            """
        ).fetchone()
    finally:
        connection.close()

    return jsonify(
        {
            "admin": dict(admin),
            "statistics": {
                "students": int(student_count),
                "opportunities": int(opportunity_stats["total"] or 0),
                "active_opportunities": int(opportunity_stats["active"] or 0),
                "expired_opportunities": int(opportunity_stats["expired"] or 0),
                "applications": int(submission_counts["applications"]),
                "registrations": int(submission_counts["registrations"]),
            },
            "recent_activity": [dict(row) for row in activities],
        }
    )


@app.get("/api/admin/opportunities")
@admin_required
def get_admin_opportunities():
    """List actual opportunity records for owner management."""
    connection = get_db_connection()
    try:
        opportunities = connection.execute(
            """
            SELECT o.id, o.title, o.company_name, o.description,
                   o.opportunity_type, o.category, o.location, o.work_mode, o.season,
                   o.application_url, o.expires_at, o.created_by_admin_id,
                   o.created_at, o.updated_at,
                   COUNT(DISTINCT a.id) AS application_count,
                   COUNT(DISTINCT r.id) AS registration_count,
                   COUNT(DISTINCT a.id) + COUNT(DISTINCT r.id) AS response_count
            FROM opportunities AS o
            LEFT JOIN applications AS a ON a.opportunity_id = o.id
            LEFT JOIN registrations AS r ON r.opportunity_id = o.id
            GROUP BY o.id
            ORDER BY o.created_at DESC, o.id DESC
            """
        ).fetchall()
    finally:
        connection.close()

    return jsonify(
        {"opportunities": [_serialize_opportunity(row) for row in opportunities]}
    )


CSV_OPPORTUNITY_HEADERS = [
    "Title", "Company", "Type", "Category", "Location", "Mode",
    "Description", "Application URL", "Deadline",
]
# "Season" is an optional tenth column: summer, winter or any (blank means any).
CSV_OPPORTUNITY_HEADERS_WITH_SEASON = CSV_OPPORTUNITY_HEADERS + ["Season"]
MAX_OPPORTUNITY_CSV_BYTES = 2 * 1024 * 1024
MAX_OPPORTUNITY_CSV_ROWS = 500


def _read_opportunity_csv():
    """Read and normalize an uploaded CSV without writing to the database."""
    uploaded = request.files.get("file")
    if uploaded is None or not uploaded.filename:
        return None, (jsonify({"error": "Choose a CSV file to upload."}), 400)
    if not uploaded.filename.lower().endswith(".csv"):
        return None, (jsonify({"error": "Upload a .csv file."}), 400)

    raw = uploaded.stream.read(MAX_OPPORTUNITY_CSV_BYTES + 1)
    if len(raw) > MAX_OPPORTUNITY_CSV_BYTES:
        return None, (jsonify({"error": "CSV file must be 2 MB or smaller."}), 413)
    try:
        content = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, (jsonify({"error": "CSV must use UTF-8 encoding. Save it as CSV UTF-8 and try again."}), 400)

    try:
        reader = csv.DictReader(io.StringIO(content, newline=""))
        headers = [str(header or "").strip() for header in (reader.fieldnames or [])]
        if headers not in (CSV_OPPORTUNITY_HEADERS, CSV_OPPORTUNITY_HEADERS_WITH_SEASON):
            return None, (jsonify({
                "error": "CSV columns do not match the template.",
                "expected_headers": CSV_OPPORTUNITY_HEADERS_WITH_SEASON,
                "received_headers": headers,
            }), 400)

        rows = []
        for line_number, raw_row in enumerate(reader, start=2):
            if line_number > MAX_OPPORTUNITY_CSV_ROWS + 1:
                return None, (jsonify({"error": f"A maximum of {MAX_OPPORTUNITY_CSV_ROWS} data rows is allowed per import."}), 400)
            # Extra unnamed columns indicate a malformed row.
            if None in raw_row:
                rows.append({"line": line_number, "raw": None, "pre_error": "This row has more columns than the template."})
                continue
            values = {key: (value or "").strip() for key, value in raw_row.items()}
            if not any(values.values()):
                continue
            payload = {
                "title": values.get("Title", ""),
                "company_name": values.get("Company", ""),
                "opportunity_type": values.get("Type", "").lower(),
                "category": values.get("Category", ""),
                "location": values.get("Location", ""),
                "work_mode": values.get("Mode", "").lower().replace("-", ""),
                "description": values.get("Description", ""),
                "application_url": values.get("Application URL", ""),
                "expires_at": values.get("Deadline", ""),
                "season": values.get("Season", ""),
            }
            rows.append({"line": line_number, "raw": payload})
    except csv.Error:
        return None, (jsonify({"error": "The CSV file could not be parsed. Check its formatting."}), 400)

    if not rows:
        return None, (jsonify({"error": "The CSV contains no opportunity rows."}), 400)
    return rows, None


def _validate_import_rows(rows):
    """Validate each CSV row and mark database or within-file duplicates."""
    connection = get_db_connection()
    seen_in_file = set()
    results = []
    try:
        for row in rows:
            if row.get("pre_error"):
                results.append({"line": row["line"], "title": "—", "company": "—", "type": "—", "result": "invalid", "message": row["pre_error"]})
                continue
            opportunity, errors = _validate_opportunity_payload(row["raw"])
            if errors:
                results.append({
                    "line": row["line"], "title": row["raw"].get("title") or "—",
                    "company": row["raw"].get("company_name") or "—",
                    "type": row["raw"].get("opportunity_type") or "—",
                    "result": "invalid", "message": " ".join(errors.values()),
                })
                continue

            key = (opportunity["title"].strip().casefold(), opportunity["company_name"].strip().casefold(), opportunity["location"].strip().casefold())
            if key in seen_in_file:
                results.append({"line": row["line"], "title": opportunity["title"], "company": opportunity["company_name"], "type": opportunity["opportunity_type"], "result": "duplicate", "message": "Duplicate of another row in this CSV."})
                continue
            seen_in_file.add(key)
            existing = connection.execute(
                """SELECT 1 FROM opportunities
                   WHERE lower(trim(title)) = lower(trim(?))
                     AND lower(trim(company_name)) = lower(trim(?))
                     AND lower(trim(location)) = lower(trim(?)) LIMIT 1""",
                (opportunity["title"], opportunity["company_name"], opportunity["location"]),
            ).fetchone()
            if existing:
                results.append({"line": row["line"], "title": opportunity["title"], "company": opportunity["company_name"], "type": opportunity["opportunity_type"], "result": "duplicate", "message": "This opportunity already exists in OpportunityHub."})
                continue
            results.append({"line": row["line"], "title": opportunity["title"], "company": opportunity["company_name"], "type": opportunity["opportunity_type"], "result": "valid", "message": "Ready to import.", "data": opportunity})
    finally:
        connection.close()
    return results


def _opportunity_import_summary(results):
    return {
        "total_rows": len(results),
        "valid": sum(item["result"] == "valid" for item in results),
        "duplicates": sum(item["result"] == "duplicate" for item in results),
        "invalid": sum(item["result"] == "invalid" for item in results),
    }


@app.get("/api/admin/opportunities/import-template")
@admin_required
def download_opportunity_import_template():
    """Download the official CSV template used by bulk opportunity import."""
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(CSV_OPPORTUNITY_HEADERS_WITH_SEASON)
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="opportunityhub-import-template.csv"'},
    )


@app.post("/api/admin/opportunities/import/preview")
@admin_required
def preview_opportunity_import():
    """Validate an uploaded CSV and return a row-by-row preview without saving."""
    rows, error_response = _read_opportunity_csv()
    if error_response:
        return error_response
    results = _validate_import_rows(rows)
    return jsonify({"summary": _opportunity_import_summary(results), "rows": [
        {key: value for key, value in item.items() if key != "data"} for item in results
    ]})


@app.post("/api/admin/opportunities/import")
@admin_required
def import_opportunities_from_csv():
    """Import valid CSV rows in one transaction after admin confirmation."""
    rows, error_response = _read_opportunity_csv()
    if error_response:
        return error_response
    results = _validate_import_rows(rows)
    valid_rows = [item for item in results if item["result"] == "valid"]
    if not valid_rows:
        return jsonify({"error": "There are no valid new opportunities to import.", "summary": _opportunity_import_summary(results), "rows": [{key: value for key, value in item.items() if key != "data"} for item in results]}), 400

    connection = get_db_connection()
    imported = 0
    try:
        connection.execute("BEGIN IMMEDIATE")
        for item in valid_rows:
            opportunity = item["data"]
            connection.execute(
                """INSERT INTO opportunities (
                    title, company_name, description, opportunity_type, category,
                    location, work_mode, season, application_url, expires_at, created_by_admin_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (opportunity["title"], opportunity["company_name"], opportunity["description"],
                 opportunity["opportunity_type"], opportunity["category"], opportunity["location"],
                 opportunity["work_mode"], opportunity["season"], opportunity["application_url"],
                 opportunity["expires_at"], session["admin_id"]),
            )
            imported += 1
        connection.commit()
    except IntegrityError:
        connection.rollback()
        return jsonify({"error": "The database changed during import. No rows were imported; preview the CSV again.", "summary": _opportunity_import_summary(results)}), 409
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    summary = _opportunity_import_summary(results)
    summary["imported"] = imported
    return jsonify({"status": "success", "message": f"Successfully imported {imported} opportunities.", "summary": summary}), 201


@app.get("/api/admin/submissions")
@admin_required
def get_admin_submissions():
    """List actual student applications and event registrations for management."""
    connection = get_db_connection()
    try:
        applications = connection.execute(
            """
            SELECT a.id AS submission_id, a.status, a.applied_at AS submitted_at,
                   a.updated_at, students.id AS student_id, students.full_name,
                   students.email, opportunities.id AS opportunity_id,
                   opportunities.title, opportunities.opportunity_type
            FROM applications AS a
            JOIN students ON students.id = a.student_id
            JOIN opportunities ON opportunities.id = a.opportunity_id
            ORDER BY a.applied_at DESC, a.id DESC
            """
        ).fetchall()
        registrations = connection.execute(
            """
            SELECT r.id AS submission_id, r.status, r.registered_at AS submitted_at,
                   r.updated_at, students.id AS student_id, students.full_name,
                   students.email, opportunities.id AS opportunity_id,
                   opportunities.title, opportunities.opportunity_type
            FROM registrations AS r
            JOIN students ON students.id = r.student_id
            JOIN opportunities ON opportunities.id = r.opportunity_id
            ORDER BY r.registered_at DESC, r.id DESC
            """
        ).fetchall()
    finally:
        connection.close()

    return jsonify(
        {
            "applications": [dict(row) for row in applications],
            "registrations": [dict(row) for row in registrations],
        }
    )


def _update_submission_status(table, submission_id, allowed_statuses, label):
    payload, error_response = _read_json_object()
    if error_response:
        return error_response
    status = payload.get("status")
    status = status.strip().lower() if isinstance(status, str) else ""
    if status not in allowed_statuses:
        return jsonify({"error": f"Choose a valid {label} status."}), 400

    connection = get_db_connection()
    try:
        cursor = connection.execute(
            f"""
            UPDATE {table}
            SET status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (status, submission_id),
        )
        connection.commit()
    finally:
        connection.close()

    if cursor.rowcount == 0:
        return jsonify({"error": f"{label.capitalize()} not found."}), 404
    return jsonify(
        {"status": "success", "message": f"{label.capitalize()} status updated."}
    )


@app.put("/api/admin/applications/<int:application_id>")
@admin_required
def update_application_status(application_id):
    """Update an application's review status."""
    return _update_submission_status(
        "applications", application_id, APPLICATION_STATUSES, "application"
    )


@app.put("/api/admin/registrations/<int:registration_id>")
@admin_required
def update_registration_status(registration_id):
    """Update a workshop or hackathon registration status."""
    return _update_submission_status(
        "registrations", registration_id, REGISTRATION_STATUSES, "registration"
    )


@app.post("/api/admin/opportunities")
@admin_required
def create_opportunity():
    """Create an opportunity authored by the authenticated administrator."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response
    opportunity, errors = _validate_opportunity_payload(payload)
    if errors:
        return jsonify({"error": "Please correct the opportunity fields.", "fields": errors}), 400

    connection = get_db_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO opportunities (
                title, company_name, description, opportunity_type, category,
                location, work_mode, season, application_url, expires_at, created_by_admin_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                opportunity["title"],
                opportunity["company_name"],
                opportunity["description"],
                opportunity["opportunity_type"],
                opportunity["category"],
                opportunity["location"],
                opportunity["work_mode"],
                opportunity["season"],
                opportunity["application_url"],
                opportunity["expires_at"],
                session["admin_id"],
            ),
        )
        connection.commit()
        opportunity_id = cursor.lastrowid
    except IntegrityError:
        connection.rollback()
        duplicate = connection.execute(
            """
            SELECT 1 FROM opportunities
            WHERE lower(trim(title)) = lower(trim(?))
              AND lower(trim(company_name)) = lower(trim(?))
              AND lower(trim(location)) = lower(trim(?))
            """,
            (
                opportunity["title"],
                opportunity["company_name"],
                opportunity["location"],
            ),
        ).fetchone()
        if duplicate:
            return jsonify({"error": "This opportunity already exists."}), 409
        raise
    finally:
        connection.close()

    return jsonify(
        {
            "status": "success",
            "message": "Opportunity created.",
            "opportunity_id": opportunity_id,
        }
    ), 201


@app.put("/api/admin/opportunities/<int:opportunity_id>")
@admin_required
def update_opportunity(opportunity_id):
    """Update an opportunity record after validating all editable fields."""
    payload, error_response = _read_json_object()
    if error_response:
        return error_response
    opportunity, errors = _validate_opportunity_payload(payload)
    if errors:
        return jsonify({"error": "Please correct the opportunity fields.", "fields": errors}), 400

    connection = get_db_connection()
    try:
        existing = connection.execute(
            "SELECT 1 FROM opportunities WHERE id = ?",
            (opportunity_id,),
        ).fetchone()
        if existing is None:
            return jsonify({"error": "Opportunity not found."}), 404

        connection.execute(
            """
            UPDATE opportunities
            SET title = ?, company_name = ?, description = ?,
                opportunity_type = ?, category = ?, location = ?, work_mode = ?,
                season = ?, application_url = ?, expires_at = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                opportunity["title"],
                opportunity["company_name"],
                opportunity["description"],
                opportunity["opportunity_type"],
                opportunity["category"],
                opportunity["location"],
                opportunity["work_mode"],
                opportunity["season"],
                opportunity["application_url"],
                opportunity["expires_at"],
                opportunity_id,
            ),
        )
        connection.commit()
    except IntegrityError:
        connection.rollback()
        duplicate = connection.execute(
            """
            SELECT 1 FROM opportunities
            WHERE id != ?
              AND lower(trim(title)) = lower(trim(?))
              AND lower(trim(company_name)) = lower(trim(?))
              AND lower(trim(location)) = lower(trim(?))
            """,
            (
                opportunity_id,
                opportunity["title"],
                opportunity["company_name"],
                opportunity["location"],
            ),
        ).fetchone()
        if duplicate:
            return jsonify({"error": "This opportunity already exists."}), 409
        raise
    finally:
        connection.close()

    return jsonify({"status": "success", "message": "Opportunity updated."})


@app.delete("/api/admin/opportunities/<int:opportunity_id>")
@admin_required
def delete_opportunity(opportunity_id):
    """Delete an opportunity; related saved and application rows cascade."""
    connection = get_db_connection()
    try:
        cursor = connection.execute(
            "DELETE FROM opportunities WHERE id = ?",
            (opportunity_id,),
        )
        connection.commit()
    finally:
        connection.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Opportunity not found."}), 404
    return jsonify({"status": "success", "message": "Opportunity deleted."})



@app.get("/api/admin/career-insights")
@admin_required
def get_admin_career_insights():
    """Aggregate actual student career goals and skill progress for the owner."""
    connection = get_db_connection()
    try:
        goals = connection.execute("""
            SELECT COALESCE(NULLIF(trim(career_goal), ''), 'Not specified') AS career_goal,
                   COUNT(*) AS students
            FROM students
            LEFT JOIN student_career_profiles ON student_career_profiles.student_id = students.id
            GROUP BY COALESCE(NULLIF(trim(career_goal), ''), 'Not specified')
            ORDER BY students DESC, career_goal COLLATE NOCASE
        """).fetchall()
        progress = connection.execute("""
            SELECT status, COUNT(*) AS total
            FROM student_skill_progress
            GROUP BY status
        """).fetchall()
        profiled = connection.execute("""
            SELECT COUNT(*) FROM student_career_profiles
            WHERE trim(career_goal) <> ''
        """).fetchone()[0]
    finally:
        connection.close()
    return jsonify({
        "career_goals": [dict(row) for row in goals],
        "skill_progress": {row["status"]: row["total"] for row in progress},
        "students_with_career_goal": profiled
    })

@app.get("/api/admin/students")
@admin_required
def get_admin_students():
    """List real student records for the administrator."""
    search_term = request.args.get("q", "").strip()
    parameters = []
    condition = ""
    if search_term:
        condition = """
            WHERE lower(full_name) LIKE lower(?)
               OR lower(email) LIKE lower(?)
               OR lower(college_name) LIKE lower(?)
        """
        search_pattern = f"%{search_term}%"
        parameters = [search_pattern] * 3

    connection = get_db_connection()
    try:
        students = connection.execute(
            f"""
            SELECT students.id, students.full_name, students.email,
                   students.college_name, students.created_at,
                   COUNT(DISTINCT applications.id) AS application_count,
                   COUNT(DISTINCT registrations.id) AS registration_count,
                   COUNT(DISTINCT saved_opportunities.opportunity_id) AS saved_count
            FROM students
            LEFT JOIN applications ON applications.student_id = students.id
            LEFT JOIN registrations ON registrations.student_id = students.id
            LEFT JOIN saved_opportunities ON saved_opportunities.student_id = students.id
            {condition}
            GROUP BY students.id
            ORDER BY students.created_at DESC, students.id DESC
            LIMIT 500
            """,
            parameters,
        ).fetchall()
    finally:
        connection.close()

    return jsonify({"students": [dict(row) for row in students]})


def _bootstrap_owner_admin_from_env():
    """Create the owner admin from env vars on first start (for hosts without a shell).

    Set OPPORTUNITYHUB_ADMIN_EMAIL, OPPORTUNITYHUB_ADMIN_PASSWORD and optionally
    OPPORTUNITYHUB_ADMIN_NAME. Does nothing if an admin already exists.
    """
    email = (os.environ.get("OPPORTUNITYHUB_ADMIN_EMAIL") or "").strip().lower()
    password = os.environ.get("OPPORTUNITYHUB_ADMIN_PASSWORD") or ""
    full_name = (os.environ.get("OPPORTUNITYHUB_ADMIN_NAME") or "Owner").strip()
    if not email or not password:
        return
    if (
        len(email) > 254
        or not EMAIL_PATTERN.fullmatch(email)
        or not ADMIN_MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        or not 1 <= len(full_name) <= 120
    ):
        print("Admin bootstrap skipped: invalid OPPORTUNITYHUB_ADMIN_* values.")
        return
    connection = get_db_connection()
    try:
        connection.execute("BEGIN IMMEDIATE")
        if connection.execute("SELECT 1 FROM admins LIMIT 1").fetchone():
            connection.rollback()
            return
        connection.execute(
            "INSERT INTO admins (id, full_name, email, password_hash) VALUES (1, ?, ?, ?)",
            (full_name, email, generate_password_hash(password)),
        )
        connection.commit()
        print(f"Owner administrator created for {email}.")
    except DatabaseError as error:
        connection.rollback()
        print(f"Admin bootstrap failed: {error}")
    finally:
        connection.close()


_bootstrap_owner_admin_from_env()


def _bootstrap_coadmin_from_env():
    """Add (or update the password of) a second administrator from environment variables.

    Set OPPORTUNITYHUB_COADMIN_EMAIL, OPPORTUNITYHUB_COADMIN_PASSWORD and optionally
    OPPORTUNITYHUB_COADMIN_NAME. The owner account must already exist. Only the person who
    controls the server settings can add an administrator; there is no public signup.
    """
    email = (os.environ.get("OPPORTUNITYHUB_COADMIN_EMAIL") or "").strip().lower()
    password = os.environ.get("OPPORTUNITYHUB_COADMIN_PASSWORD") or ""
    full_name = (os.environ.get("OPPORTUNITYHUB_COADMIN_NAME") or "Administrator").strip()
    if not email or not password:
        return
    if (
        len(email) > 254
        or not EMAIL_PATTERN.fullmatch(email)
        or not ADMIN_MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH
        or not 1 <= len(full_name) <= 120
    ):
        print("Co-admin skipped: invalid OPPORTUNITYHUB_COADMIN_* values.")
        return
    connection = get_db_connection()
    try:
        if not connection.execute("SELECT 1 FROM admins WHERE id = 1").fetchone():
            print("Co-admin skipped: the owner administrator does not exist yet.")
            return
        existing = connection.execute(
            "SELECT id, password_hash FROM admins WHERE lower(trim(email)) = ?", (email,)
        ).fetchone()
        if existing is None:
            connection.execute(
                """
                INSERT INTO admins (id, full_name, email, password_hash)
                VALUES ((SELECT COALESCE(MAX(id), 0) + 1 FROM admins), ?, ?, ?)
                """,
                (full_name, email, generate_password_hash(password)),
            )
            connection.commit()
            print(f"Co-administrator created for {email}.")
        elif existing["id"] != 1 and not check_password_hash(existing["password_hash"], password):
            connection.execute(
                "UPDATE admins SET password_hash = ?, full_name = ? WHERE id = ?",
                (generate_password_hash(password), full_name, existing["id"]),
            )
            connection.commit()
            print(f"Co-administrator password updated for {email}.")
    except DatabaseError as error:
        connection.rollback()
        print(f"Co-admin setup failed: {error}")
    finally:
        connection.close()


_bootstrap_coadmin_from_env()


class NonApiPathConverter(BaseConverter):
    """Match any path except /api/..., so unknown API routes keep returning 404."""

    regex = r"(?!api(?:/|$)).*"
    part_isolating = False


app.url_map.converters["nonapi"] = NonApiPathConverter


@app.get("/", defaults={"path": ""})
@app.get("/<nonapi:path>")
def serve_frontend(path):
    """Serve the built React app; unknown non-API paths fall back to index.html."""
    if not FRONTEND_DIST.is_dir():
        return jsonify({"error": "Frontend build not found. Run `npm run build` in /frontend."}), 404
    requested = (FRONTEND_DIST / path).resolve()
    if path and requested.is_file() and FRONTEND_DIST.resolve() in requested.parents:
        return send_from_directory(FRONTEND_DIST, path)
    return send_from_directory(FRONTEND_DIST, "index.html")


if __name__ == "__main__":
    # Keep the development server local and enable debug mode only on request.
    debug_mode = os.environ.get("FLASK_DEBUG") == "1"
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")), debug=debug_mode)
