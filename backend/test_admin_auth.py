import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from werkzeug.security import check_password_hash

from backend import database


class AdminAuthenticationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original_database_path = database.DATABASE_PATH
        cls.temporary_directory = tempfile.TemporaryDirectory()
        database.DATABASE_PATH = Path(cls.temporary_directory.name) / "test.db"

        from backend.app import app

        cls.app = app
        cls.app.config.update(
            TESTING=True,
            SECRET_KEY="test-only-session-signing-key",
            SESSION_COOKIE_SECURE=False,
        )

    @classmethod
    def tearDownClass(cls):
        database.DATABASE_PATH = cls.original_database_path
        cls.temporary_directory.cleanup()

    def setUp(self):
        connection = database.get_db_connection()
        try:
            connection.execute("DELETE FROM registrations")
            connection.execute("DELETE FROM applications")
            connection.execute("DELETE FROM saved_opportunities")
            connection.execute("DELETE FROM opportunities")
            connection.execute("DELETE FROM students")
            connection.execute("DELETE FROM admins")
            connection.commit()
        finally:
            connection.close()

    def initialize_admin(self):
        password = "Adm1nPass!"
        self.assertEqual(len(password), 10)
        result = self.app.test_cli_runner().invoke(
            args=["init-admin"],
            input=(
                "OpportunityHub Owner\n"
                "owner@example.test\n"
                f"{password}\n"
                f"{password}\n"
            ),
        )
        self.assertEqual(result.exit_code, 0, result.output)
        return password

    def create_student(self, client, email, full_name):
        response = client.post(
            "/api/students/register",
            json={
                "full_name": full_name,
                "email": email,
                "password": "Student-Password-314!",
                "college_name": "OpportunityHub Test College",
            },
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        return response.get_json()["student"]

    def login_admin(self, client):
        response = client.post(
            "/api/admin/login",
            json={"email": "owner@example.test", "password": "Adm1nPass!"},
        )
        self.assertEqual(response.status_code, 200, response.get_json())

    def create_opportunity(self, client, **overrides):
        payload = {
            "title": "Data Fellowship",
            "company_name": "OpportunityHub Test Org",
            "description": "A test-only opportunity record.",
            "opportunity_type": "internship",
            "category": "Data Science",
            "location": "Remote",
            "work_mode": "remote",
            "application_url": "https://example.test/apply",
            "expires_at": None,
        }
        payload.update(overrides)
        return client.post("/api/admin/opportunities", json=payload)

    def test_legacy_database_migration_preserves_existing_records(self):
        legacy_path = Path(self.temporary_directory.name) / "legacy.db"
        connection = sqlite3.connect(legacy_path)
        try:
            connection.executescript(
                """
                CREATE TABLE admins (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE opportunities (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    category TEXT NOT NULL,
                    location TEXT NOT NULL,
                    work_mode TEXT NOT NULL,
                    application_url TEXT,
                    created_by_admin_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                INSERT INTO admins (id, full_name, email, password_hash)
                VALUES (1, 'Existing Owner', 'owner@example.test', 'test-hash');
                INSERT INTO students (id, full_name, email, password_hash)
                VALUES (1, 'Existing Student', 'student@example.test', 'test-hash');
                INSERT INTO opportunities (
                    id, title, company_name, description, category, location,
                    work_mode, created_by_admin_id
                ) VALUES (
                    7, 'Existing Listing', 'Existing Company', 'Existing description',
                    'Engineering', 'Remote', 'remote', 1
                );
                """
            )
        finally:
            connection.close()

        original_path = database.DATABASE_PATH
        database.DATABASE_PATH = legacy_path
        try:
            database.initialize_database()
            connection = database.get_db_connection()
            try:
                listing = connection.execute(
                    """
                    SELECT id, title, opportunity_type, expires_at
                    FROM opportunities
                    """
                ).fetchone()
                student = connection.execute(
                    "SELECT full_name, college_name FROM students"
                ).fetchone()
                self.assertEqual(listing["id"], 7)
                self.assertEqual(listing["title"], "Existing Listing")
                self.assertEqual(listing["opportunity_type"], "internship")
                self.assertIsNone(listing["expires_at"])
                self.assertEqual(student["full_name"], "Existing Student")
                self.assertEqual(student["college_name"], "")
                self.assertEqual(
                    connection.execute("SELECT COUNT(*) FROM applications").fetchone()[0],
                    0,
                )
            finally:
                connection.close()
        finally:
            database.DATABASE_PATH = original_path

    def test_owner_login_session_logout_and_single_account_provisioning(self):
        password = self.initialize_admin()

        connection = database.get_db_connection()
        try:
            admin = connection.execute(
                "SELECT id, password_hash FROM admins"
            ).fetchone()
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM admins").fetchone()[0], 1)
            self.assertEqual(admin["id"], 1)
            self.assertNotEqual(admin["password_hash"], password)
            self.assertTrue(check_password_hash(admin["password_hash"], password))
        finally:
            connection.close()

        second_setup = self.app.test_cli_runner().invoke(
            args=["init-admin"],
            input="",
        )
        self.assertNotEqual(second_setup.exit_code, 0)
        self.assertIn("already initialized", second_setup.output)

        client = self.app.test_client()
        self.assertEqual(client.get("/api/admin/me").status_code, 401)
        self.assertEqual(client.get("/api/admin/dashboard").status_code, 401)
        self.assertEqual(client.get("/api/admin/submissions").status_code, 401)
        self.assertEqual(
            client.put("/api/admin/applications/1", json={"status": "accepted"}).status_code,
            401,
        )
        self.assertEqual(client.get("/api/students/dashboard").status_code, 401)
        self.assertEqual(client.get("/api/students/registrations").status_code, 401)
        self.assertEqual(
            client.post("/api/students/registrations", json={"opportunity_id": 1}).status_code,
            401,
        )
        self.assertEqual(
            client.post(
                "/api/admin/login",
                json={"email": "owner@example.test", "password": "incorrect"},
            ).status_code,
            401,
        )
        self.assertEqual(
            client.post(
                "/api/admin/login",
                json={"email": "unknown@example.test", "password": password},
            ).status_code,
            401,
        )
        self.assertEqual(
            client.post("/api/admin/register", json={}).status_code,
            404,
        )
        self.assertEqual(
            client.post(
                "/api/admin/login",
                json={"email": " OWNER@EXAMPLE.TEST ", "password": password},
            ).status_code,
            200,
        )
        self.assertEqual(client.get("/api/admin/me").status_code, 200)
        self.assertEqual(client.get("/api/admin/dashboard").status_code, 200)
        self.assertEqual(client.get("/api/students/me").status_code, 401)
        self.assertEqual(client.get("/api/students/dashboard").status_code, 401)
        self.assertEqual(client.post("/api/admin/logout").status_code, 200)
        self.assertEqual(client.get("/api/admin/me").status_code, 401)

    def test_owner_password_minimum_is_ten_characters(self):
        password = "Abc12!xyz"
        self.assertEqual(len(password), 9)
        result = self.app.test_cli_runner().invoke(
            args=["init-admin"],
            input=(
                "OpportunityHub Owner\n"
                "owner@example.test\n"
                f"{password}\n"
                f"{password}\n"
            ),
        )
        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("between 10 and 128 characters", result.output)

        connection = database.get_db_connection()
        try:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM admins").fetchone()[0], 0)
        finally:
            connection.close()

    def test_student_authentication_remains_separate_from_admin_access(self):
        self.initialize_admin()
        client = self.app.test_client()

        short_password = client.post(
            "/api/students/register",
            json={
                "full_name": "Test Student",
                "email": "student-short@example.test",
                "password": "Abc12!xyz",
                "college_name": "Test College",
            },
        )
        self.assertEqual(short_password.status_code, 400)

        registration = client.post(
            "/api/students/register",
            json={
                "full_name": "Test Student",
                "email": "student@example.test",
                "password": "Test-Student-Password-314!",
                "college_name": "Test College",
            },
        )
        self.assertEqual(registration.status_code, 201)
        login = client.post(
            "/api/students/login",
            json={
                "email": "student@example.test",
                "password": "Test-Student-Password-314!",
            },
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(client.get("/api/students/me").status_code, 200)
        self.assertEqual(client.get("/api/admin/me").status_code, 401)
        self.assertEqual(client.post("/api/admin/logout").status_code, 401)

    def test_dashboards_use_scoped_database_records_and_admin_crud(self):
        self.initialize_admin()
        admin_client = self.app.test_client()
        self.login_admin(admin_client)

        student_one = self.create_student(
            admin_client,
            "first.student@example.test",
            "First Student",
        )
        student_two = self.create_student(
            admin_client,
            "second.student@example.test",
            "Second Student",
        )
        active = self.create_opportunity(admin_client)
        self.assertEqual(active.status_code, 201, active.get_json())
        expired_date = (date.today() - timedelta(days=1)).isoformat()
        expired = self.create_opportunity(
            admin_client,
            title="Expired Research Role",
            company_name="Another Test Org",
            opportunity_type="job",
            category="Research",
            expires_at=expired_date,
        )
        self.assertEqual(expired.status_code, 201, expired.get_json())
        public_response = self.app.test_client().get(
            "/api/opportunities",
            headers={"Origin": "http://127.0.0.1:5500"},
        )
        self.assertEqual(public_response.status_code, 200)
        public_opportunities = public_response.get_json()["opportunities"]
        self.assertEqual([item["title"] for item in public_opportunities], ["Data Fellowship"])
        self.assertEqual(
            public_response.headers["Access-Control-Allow-Origin"],
            "http://127.0.0.1:5500",
        )
        self.assertNotIn("created_by_admin_id", public_opportunities[0])

        self.assertEqual(
            self.create_opportunity(admin_client).status_code,
            409,
        )

        stats = admin_client.get("/api/admin/dashboard").get_json()
        self.assertEqual(
            stats["statistics"],
            {
                "students": 2,
                "opportunities": 2,
                "active_opportunities": 1,
                "expired_opportunities": 1,
                "applications": 0,
                "registrations": 0,
            },
        )
        self.assertEqual(len(stats["recent_activity"]), 4)

        student_one_client = self.app.test_client()
        login_one = student_one_client.post(
            "/api/students/login",
            json={
                "email": student_one["email"],
                "password": "Student-Password-314!",
            },
        )
        self.assertEqual(login_one.status_code, 200)
        filtered_dashboard = student_one_client.get(
            "/api/students/dashboard?type=internship&q=data"
        ).get_json()
        self.assertEqual(filtered_dashboard["student"]["id"], student_one["id"])
        self.assertEqual(
            [item["title"] for item in filtered_dashboard["opportunities"]],
            ["Data Fellowship"],
        )
        self.assertEqual(filtered_dashboard["saved_opportunities"], [])
        self.assertEqual(filtered_dashboard["applications"], [])

        active_id = active.get_json()["opportunity_id"]
        expired_id = expired.get_json()["opportunity_id"]
        self.assertEqual(
            student_one_client.post(
                "/api/students/saved",
                json={"opportunity_id": active_id},
            ).status_code,
            201,
        )
        self.assertEqual(
            student_one_client.post(
                "/api/students/saved",
                json={"opportunity_id": active_id},
            ).status_code,
            409,
        )
        self.assertEqual(
            student_one_client.post(
                "/api/students/applications",
                json={"opportunity_id": active_id},
            ).status_code,
            201,
        )
        self.assertEqual(
            student_one_client.post(
                "/api/students/applications",
                json={"opportunity_id": active_id},
            ).status_code,
            409,
        )
        self.assertEqual(
            student_one_client.post(
                "/api/students/applications",
                json={"opportunity_id": expired_id},
            ).status_code,
            404,
        )

        student_two_client = self.app.test_client()
        login_two = student_two_client.post(
            "/api/students/login",
            json={
                "email": student_two["email"],
                "password": "Student-Password-314!",
            },
        )
        self.assertEqual(login_two.status_code, 200)
        student_two_dashboard = student_two_client.get("/api/students/dashboard").get_json()
        self.assertEqual(student_two_dashboard["saved_opportunities"], [])
        self.assertEqual(student_two_dashboard["applications"], [])
        self.assertEqual(student_two_client.get("/api/admin/dashboard").status_code, 401)

        student_records = admin_client.get("/api/admin/students").get_json()["students"]
        self.assertEqual(len(student_records), 2)
        record_by_id = {student["id"]: student for student in student_records}
        self.assertEqual(record_by_id[student_one["id"]]["application_count"], 1)
        self.assertEqual(record_by_id[student_one["id"]]["saved_count"], 1)
        self.assertEqual(record_by_id[student_two["id"]]["application_count"], 0)

        updated_expiry = (date.today() + timedelta(days=5)).isoformat()
        update_response = admin_client.put(
            f"/api/admin/opportunities/{expired_id}",
            json={
                "title": "Expired Research Role",
                "company_name": "Another Test Org",
                "description": "An updated test-only opportunity record.",
                "opportunity_type": "job",
                "category": "Research",
                "location": "Remote",
                "work_mode": "hybrid",
                "application_url": "",
                "expires_at": updated_expiry,
            },
        )
        self.assertEqual(update_response.status_code, 200, update_response.get_json())
        updated_stats = admin_client.get("/api/admin/dashboard").get_json()["statistics"]
        self.assertEqual(updated_stats["active_opportunities"], 2)
        self.assertEqual(updated_stats["expired_opportunities"], 0)

        self.assertEqual(
            admin_client.delete(f"/api/admin/opportunities/{expired_id}").status_code,
            200,
        )
        final_stats = admin_client.get("/api/admin/dashboard").get_json()["statistics"]
        self.assertEqual(final_stats["opportunities"], 1)
        self.assertEqual(
            student_one_client.delete(f"/api/students/saved/{active_id}").status_code,
            200,
        )

    def test_four_opportunity_types_flow_through_student_and_admin_workflows(self):
        self.initialize_admin()
        admin_client = self.app.test_client()
        self.login_admin(admin_client)
        student = self.create_student(
            admin_client,
            "opportunity.workflow@example.test",
            "Workflow Student",
        )
        student_client = self.app.test_client()
        login = student_client.post(
            "/api/students/login",
            json={
                "email": student["email"],
                "password": "Student-Password-314!",
            },
        )
        self.assertEqual(login.status_code, 200)

        opportunity_types = {
            "internship": "application",
            "job": "application",
            "workshop": "registration",
            "hackathon": "registration",
        }
        opportunities = {}
        for opportunity_type in opportunity_types:
            response = self.create_opportunity(
                admin_client,
                title=f"{opportunity_type.title()} workflow listing",
                company_name=f"{opportunity_type.title()} Test Organizer",
                opportunity_type=opportunity_type,
                category="Workflow Testing",
            )
            self.assertEqual(response.status_code, 201, response.get_json())
            opportunities[opportunity_type] = response.get_json()["opportunity_id"]

        public_opportunities = self.app.test_client().get("/api/opportunities").get_json()[
            "opportunities"
        ]
        self.assertEqual(
            {item["opportunity_type"] for item in public_opportunities},
            set(opportunity_types),
        )

        invalid_type = self.create_opportunity(
            admin_client,
            title="Unsupported workflow listing",
            opportunity_type="conference",
        )
        self.assertEqual(invalid_type.status_code, 400)

        for opportunity_type, response_type in opportunity_types.items():
            opportunity_id = opportunities[opportunity_type]
            dashboard = student_client.get(
                f"/api/students/dashboard?type={opportunity_type}&q=workflow"
            ).get_json()
            self.assertEqual(
                [item["id"] for item in dashboard["opportunities"]],
                [opportunity_id],
            )

            if response_type == "application":
                response = student_client.post(
                    "/api/students/applications",
                    json={"opportunity_id": opportunity_id},
                )
                self.assertEqual(response.status_code, 201, response.get_json())
                duplicate = student_client.post(
                    "/api/students/applications",
                    json={"opportunity_id": opportunity_id},
                )
                self.assertEqual(duplicate.status_code, 409)
                wrong_response = student_client.post(
                    "/api/students/registrations",
                    json={"opportunity_id": opportunity_id},
                )
            else:
                response = student_client.post(
                    "/api/students/registrations",
                    json={"opportunity_id": opportunity_id},
                )
                self.assertEqual(response.status_code, 201, response.get_json())
                duplicate = student_client.post(
                    "/api/students/registrations",
                    json={"opportunity_id": opportunity_id},
                )
                self.assertEqual(duplicate.status_code, 409)
                wrong_response = student_client.post(
                    "/api/students/applications",
                    json={"opportunity_id": opportunity_id},
                )
            self.assertEqual(wrong_response.status_code, 400)

        student_dashboard = student_client.get("/api/students/dashboard").get_json()
        self.assertEqual(len(student_dashboard["applications"]), 2)
        self.assertEqual(len(student_dashboard["registrations"]), 2)
        self.assertEqual(len(student_dashboard["opportunities"]), 4)
        self.assertIn("Workflow Testing", student_dashboard["categories"])
        category_filter = student_client.get(
            "/api/students/dashboard?category=workflow%20testing"
        ).get_json()
        self.assertEqual(len(category_filter["opportunities"]), 4)
        self.assertEqual(
            student_client.get(
                f"/api/students/dashboard?category={'x' * 101}"
            ).status_code,
            400,
        )

        admin_submissions = admin_client.get("/api/admin/submissions").get_json()
        self.assertEqual(len(admin_submissions["applications"]), 2)
        self.assertEqual(len(admin_submissions["registrations"]), 2)
        status_by_type = {
            "internship": "reviewing",
            "job": "accepted",
            "workshop": "confirmed",
            "hackathon": "attended",
        }
        for opportunity_type, status in status_by_type.items():
            response_type = opportunity_types[opportunity_type]
            submission = next(
                item
                for item in admin_submissions[
                    "applications" if response_type == "application" else "registrations"
                ]
                if item["opportunity_id"] == opportunities[opportunity_type]
            )
            endpoint = "applications" if response_type == "application" else "registrations"
            update = admin_client.put(
                f"/api/admin/{endpoint}/{submission['submission_id']}",
                json={"status": status},
            )
            self.assertEqual(update.status_code, 200, update.get_json())

        invalid_status = admin_client.put(
            f"/api/admin/registrations/{admin_submissions['registrations'][0]['submission_id']}",
            json={"status": "rejected"},
        )
        self.assertEqual(invalid_status.status_code, 400)

        managed_opportunities = {
            item["id"]: item
            for item in admin_client.get("/api/admin/opportunities").get_json()["opportunities"]
        }
        for opportunity_type, opportunity_id in opportunities.items():
            self.assertEqual(managed_opportunities[opportunity_id]["response_count"], 1)
            self.assertEqual(
                managed_opportunities[opportunity_id]["opportunity_type"],
                opportunity_type,
            )
            updated = admin_client.put(
                f"/api/admin/opportunities/{opportunity_id}",
                json={
                    "title": f"{opportunity_type.title()} workflow listing",
                    "company_name": f"{opportunity_type.title()} Test Organizer",
                    "description": "Updated workflow test listing.",
                    "opportunity_type": opportunity_type,
                    "category": "Workflow Testing",
                    "location": "Remote",
                    "work_mode": "remote",
                    "application_url": "https://example.test/apply",
                    "expires_at": None,
                },
            )
            self.assertEqual(updated.status_code, 200, updated.get_json())

        application_states = {
            item["opportunity_type"]: item["status"]
            for item in admin_client.get("/api/admin/submissions").get_json()["applications"]
        }
        registration_states = {
            item["opportunity_type"]: item["status"]
            for item in admin_client.get("/api/admin/submissions").get_json()["registrations"]
        }
        self.assertEqual(application_states, {"internship": "reviewing", "job": "accepted"})
        self.assertEqual(registration_states, {"workshop": "confirmed", "hackathon": "attended"})
        updated_student_dashboard = student_client.get("/api/students/dashboard").get_json()
        self.assertEqual(
            {
                item["opportunity_type"]: item["application_status"]
                for item in updated_student_dashboard["applications"]
            },
            application_states,
        )
        self.assertEqual(
            {
                item["opportunity_type"]: item["registration_status"]
                for item in updated_student_dashboard["registrations"]
            },
            registration_states,
        )
        admin_student = admin_client.get("/api/admin/students").get_json()["students"][0]
        self.assertEqual(admin_student["application_count"], 2)
        self.assertEqual(admin_student["registration_count"], 2)

        stats = admin_client.get("/api/admin/dashboard").get_json()["statistics"]
        self.assertEqual(stats["opportunities"], 4)
        self.assertEqual(stats["applications"], 2)
        self.assertEqual(stats["registrations"], 2)

        for opportunity_id in opportunities.values():
            deleted = admin_client.delete(f"/api/admin/opportunities/{opportunity_id}")
            self.assertEqual(deleted.status_code, 200, deleted.get_json())
        self.assertEqual(admin_client.get("/api/admin/submissions").get_json(), {
            "applications": [],
            "registrations": [],
        })

        connection = database.get_db_connection()
        try:
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM applications").fetchone()[0], 0)
            self.assertEqual(connection.execute("SELECT COUNT(*) FROM registrations").fetchone()[0], 0)
        finally:
            connection.close()

    def test_workshop_schema_migration_preserves_existing_data_and_relationships(self):
        legacy_path = Path(self.temporary_directory.name) / "legacy_workshops.db"
        connection = sqlite3.connect(legacy_path)
        try:
            connection.executescript(
                """
                PRAGMA foreign_keys = ON;
                CREATE TABLE admins (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE students (
                    id INTEGER PRIMARY KEY,
                    full_name TEXT NOT NULL,
                    college_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE opportunities (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    company_name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    opportunity_type TEXT NOT NULL DEFAULT 'internship'
                        CHECK (opportunity_type IN ('internship', 'job', 'hackathon', 'scholarship')),
                    category TEXT NOT NULL,
                    location TEXT NOT NULL,
                    work_mode TEXT NOT NULL,
                    application_url TEXT,
                    expires_at TEXT,
                    created_by_admin_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (created_by_admin_id) REFERENCES admins (id)
                );
                CREATE TABLE applications (
                    id INTEGER PRIMARY KEY,
                    student_id INTEGER NOT NULL,
                    opportunity_id INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'submitted',
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE (student_id, opportunity_id),
                    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
                    FOREIGN KEY (opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE
                );
                CREATE TABLE saved_opportunities (
                    student_id INTEGER NOT NULL,
                    opportunity_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    PRIMARY KEY (student_id, opportunity_id),
                    FOREIGN KEY (student_id) REFERENCES students (id) ON DELETE CASCADE,
                    FOREIGN KEY (opportunity_id) REFERENCES opportunities (id) ON DELETE CASCADE
                );
                INSERT INTO admins (id, full_name, email, password_hash)
                VALUES (1, 'Existing Owner', 'owner@example.test', 'test-hash');
                INSERT INTO students (id, full_name, college_name, email, password_hash)
                VALUES (1, 'Existing Student', 'Existing College', 'student@example.test', 'test-hash');
                INSERT INTO opportunities (
                    id, title, company_name, description, opportunity_type, category,
                    location, work_mode, created_by_admin_id
                ) VALUES (
                    7, 'Existing Scholarship', 'Existing Sponsor', 'Existing listing',
                    'scholarship', 'Education', 'Remote', 'remote', 1
                );
                INSERT INTO applications (id, student_id, opportunity_id, status)
                VALUES (3, 1, 7, 'reviewing');
                INSERT INTO saved_opportunities (student_id, opportunity_id)
                VALUES (1, 7);
                """
            )
        finally:
            connection.close()

        original_path = database.DATABASE_PATH
        database.DATABASE_PATH = legacy_path
        try:
            database.initialize_database()
            connection = database.get_db_connection()
            try:
                existing = connection.execute(
                    "SELECT id, opportunity_type FROM opportunities WHERE id = 7"
                ).fetchone()
                application = connection.execute(
                    "SELECT id, status FROM applications WHERE id = 3"
                ).fetchone()
                saved = connection.execute(
                    "SELECT student_id, opportunity_id FROM saved_opportunities"
                ).fetchone()
                self.assertEqual(dict(existing), {"id": 7, "opportunity_type": "scholarship"})
                self.assertEqual(dict(application), {"id": 3, "status": "reviewing"})
                self.assertEqual(dict(saved), {"student_id": 1, "opportunity_id": 7})
                connection.execute(
                    """
                    INSERT INTO opportunities (
                        title, company_name, description, opportunity_type, category,
                        location, work_mode, created_by_admin_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        "New Workshop",
                        "New Organizer",
                        "Workshop after migration",
                        "workshop",
                        "Engineering",
                        "Remote",
                        "remote",
                        1,
                    ),
                )
                connection.commit()
                self.assertEqual(
                    connection.execute("PRAGMA foreign_key_check").fetchall(),
                    [],
                )
            finally:
                connection.close()
        finally:
            database.DATABASE_PATH = original_path


if __name__ == "__main__":
    unittest.main()
