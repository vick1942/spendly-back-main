"""
Tests for Step 2: Registration feature
Spec: .claude/specs/02-registration.md

Covers:
- GET /register renders the registration form (200), with name/email/password/
  confirm_password fields and a POST form pointed at url_for('register')
- GET /register never creates a user row
- POST /register with valid, matching data:
    * redirects (302) to /login
    * creates exactly one new row in `users`
    * stores the password as a werkzeug hash, never plaintext
    * queues a flash message
    * does not create a duplicate row if the same valid data is resubmitted
      (second submission hits the duplicate-email path instead)
- POST /register with mismatched password/confirm_password:
    * re-renders the form (200, no redirect)
    * shows a "Passwords do not match" style error
    * does not insert a row
- POST /register with an already-registered email:
    * re-renders the form (200, no redirect)
    * shows an "Email already registered" style error
    * does not create a duplicate row / does not alter the existing row
- POST /register with any empty required field:
    * re-renders the form (200, no redirect)
    * shows a validation error
    * does not insert a row
- HTTP semantics: unsupported methods (e.g. PUT/DELETE) on /register return 405
- Edge cases: very long name is accepted; SQL-injection-style payloads in name/
  email are stored safely (no crash, no injection) because queries are
  parameterized
- Unit tests for database.db.create_user(): returns an int id, hashes the
  password, inserts the row, and raises sqlite3.IntegrityError on duplicate
  email
"""

import sqlite3

import pytest
from werkzeug.security import check_password_hash

import database.db as db_module
from app import app as flask_app
from database.db import create_user, init_db

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def db_path(tmp_path):
    """Return the path to a fresh, isolated SQLite database file."""
    return str(tmp_path / "test_spendly.db")


@pytest.fixture
def app(db_path, monkeypatch):
    """
    Flask app configured for testing with an isolated SQLite DB.

    monkeypatch replaces DB_PATH in database.db so that every call to
    get_db() -- whether from route handlers or helper functions -- uses the
    temp database, never the real spendly.db.
    """
    monkeypatch.setattr(db_module, "DB_PATH", db_path)

    flask_app.config.update(
        {
            "TESTING": True,
            "SECRET_KEY": "test-secret",
            "WTF_CSRF_ENABLED": False,
        }
    )

    with flask_app.app_context():
        init_db()
        yield flask_app


@pytest.fixture
def client(app):
    return app.test_client()


VALID_REG_DATA = {
    "name": "Test User",
    "email": "newuser@example.com",
    "password": "SecurePass123",
    "confirm_password": "SecurePass123",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _get_user_by_email(email):
    conn = db_module.get_db()
    row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row


def _count_users():
    conn = db_module.get_db()
    row = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()
    conn.close()
    return row["c"]


def _url_for(app, endpoint, **values):
    with app.test_request_context():
        from flask import url_for

        return url_for(endpoint, **values)


# ===========================================================================
# GET /register
# ===========================================================================


class TestGetRegister:
    def test_get_register_returns_200(self, client):
        response = client.get("/register")
        assert response.status_code == 200, "GET /register should render without errors"

    def test_get_register_contains_form_pointed_at_register_endpoint(self, client, app):
        response = client.get("/register")
        body = response.data.decode()
        action_url = _url_for(app, "register")
        assert (
            f'action="{action_url}"' in body or f"action='{action_url}'" in body
        ), "Form action should point at url_for('register')"

    def test_get_register_form_uses_post_method(self, client):
        response = client.get("/register")
        body = response.data.decode()
        assert (
            'method="POST"' in body
            or "method='POST'" in body
            or "method=POST" in body.upper()
        ), "Registration form should use method=post"

    def test_get_register_contains_name_field(self, client):
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="name"' in body, "Form should contain an input named 'name'"

    def test_get_register_contains_email_field(self, client):
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="email"' in body, "Form should contain an input named 'email'"

    def test_get_register_contains_password_field(self, client):
        response = client.get("/register")
        body = response.data.decode()
        assert 'name="password"' in body, "Form should contain an input named 'password'"

    def test_get_register_contains_confirm_password_field(self, client):
        response = client.get("/register")
        body = response.data.decode()
        assert (
            'name="confirm_password"' in body
        ), "Form should contain an input named 'confirm_password'"

    def test_get_register_does_not_create_a_user(self, client):
        client.get("/register")
        assert _count_users() == 0, "GET /register must never create a user row"


# ===========================================================================
# POST /register -- happy path
# ===========================================================================


class TestPostRegisterHappyPath:
    def test_valid_post_redirects_to_login(self, client):
        response = client.post("/register", data=VALID_REG_DATA)
        assert response.status_code == 302, "Valid registration should redirect (302)"
        assert (
            "/login" in response.headers["Location"]
        ), "Valid registration should redirect to /login"

    def test_valid_post_creates_exactly_one_user_row(self, client):
        assert _count_users() == 0, "No users should exist before registration"
        client.post("/register", data=VALID_REG_DATA)
        assert _count_users() == 1, "Exactly one user row should exist after registration"

    def test_valid_post_stores_correct_name_and_email(self, client):
        client.post("/register", data=VALID_REG_DATA)
        row = _get_user_by_email(VALID_REG_DATA["email"])
        assert row is not None, "A user row with the submitted email should exist"
        assert row["name"] == VALID_REG_DATA["name"], "Stored name should match submitted name"
        assert row["email"] == VALID_REG_DATA["email"], "Stored email should match submitted email"

    def test_valid_post_stores_hashed_password_not_plaintext(self, client):
        client.post("/register", data=VALID_REG_DATA)
        row = _get_user_by_email(VALID_REG_DATA["email"])
        assert row is not None, "User row should exist"
        assert row["password_hash"] != VALID_REG_DATA["password"], (
            "Password must never be stored as plaintext"
        )

    def test_valid_post_password_hash_is_verifiable(self, client):
        client.post("/register", data=VALID_REG_DATA)
        row = _get_user_by_email(VALID_REG_DATA["email"])
        assert check_password_hash(row["password_hash"], VALID_REG_DATA["password"]), (
            "Stored password_hash should verify against the original password via "
            "werkzeug.security.check_password_hash"
        )

    def test_valid_post_queues_a_flash_message(self, client):
        client.post("/register", data=VALID_REG_DATA)
        with client.session_transaction() as sess:
            flashes = sess.get("_flashes", [])
        assert len(flashes) >= 1, "A flash message should be queued on successful registration"

    def test_repeat_valid_submission_does_not_duplicate_user(self, client):
        client.post("/register", data=VALID_REG_DATA)
        client.post("/register", data=VALID_REG_DATA)
        assert _count_users() == 1, (
            "Resubmitting the same valid data should hit the duplicate-email path, "
            "not create a second row"
        )


# ===========================================================================
# POST /register -- password confirmation mismatch
# ===========================================================================


class TestPostRegisterPasswordMismatch:
    def _mismatched_data(self):
        return {
            "name": "Mismatch User",
            "email": "mismatch@example.com",
            "password": "SecurePass123",
            "confirm_password": "DifferentPass456",
        }

    def test_mismatched_passwords_returns_200(self, client):
        response = client.post("/register", data=self._mismatched_data())
        assert response.status_code == 200, (
            "Mismatched passwords should re-render the form with 200, not redirect"
        )

    def test_mismatched_passwords_shows_error_message(self, client):
        response = client.post("/register", data=self._mismatched_data())
        body = response.data.decode().lower()
        assert "do not match" in body or "password" in body and "match" in body, (
            "Response should contain a 'Passwords do not match' style error message"
        )

    def test_mismatched_passwords_does_not_create_user(self, client):
        client.post("/register", data=self._mismatched_data())
        assert _count_users() == 0, "No user should be created when passwords mismatch"


# ===========================================================================
# POST /register -- duplicate email
# ===========================================================================


class TestPostRegisterDuplicateEmail:
    @pytest.fixture(autouse=True)
    def existing_user(self, client):
        """Pre-register a user so subsequent tests can attempt a duplicate."""
        client.post("/register", data=VALID_REG_DATA)
        assert _count_users() == 1, "Precondition: exactly one user should exist"

    def _duplicate_data(self):
        return {
            "name": "Another Name",
            "email": VALID_REG_DATA["email"],
            "password": "AnotherPass789",
            "confirm_password": "AnotherPass789",
        }

    def test_duplicate_email_returns_200(self, client):
        response = client.post("/register", data=self._duplicate_data())
        assert response.status_code == 200, (
            "Registering with an already-used email should re-render the form with 200"
        )

    def test_duplicate_email_shows_error_message(self, client):
        response = client.post("/register", data=self._duplicate_data())
        body = response.data.decode().lower()
        assert "already registered" in body or "already" in body and "email" in body, (
            "Response should contain an 'Email already registered' style error message"
        )

    def test_duplicate_email_does_not_create_second_row(self, client):
        client.post("/register", data=self._duplicate_data())
        assert _count_users() == 1, (
            "No second user row should be created for a duplicate email"
        )

    def test_duplicate_email_leaves_original_user_unchanged(self, client):
        client.post("/register", data=self._duplicate_data())
        row = _get_user_by_email(VALID_REG_DATA["email"])
        assert row["name"] == VALID_REG_DATA["name"], (
            "The original user's name must not be overwritten by the failed duplicate "
            "registration attempt"
        )


# ===========================================================================
# POST /register -- missing / empty fields
# ===========================================================================


class TestPostRegisterMissingFields:
    def _valid_copy_with_blank(self, field):
        data = dict(VALID_REG_DATA)
        data[field] = ""
        return data

    @pytest.mark.parametrize("field", ["name", "email", "password", "confirm_password"])
    def test_empty_field_returns_200(self, client, field):
        response = client.post("/register", data=self._valid_copy_with_blank(field))
        assert response.status_code == 200, (
            f"Empty '{field}' should re-render the form with 200, not redirect"
        )

    @pytest.mark.parametrize("field", ["name", "email", "password", "confirm_password"])
    def test_empty_field_does_not_create_user(self, client, field):
        client.post("/register", data=self._valid_copy_with_blank(field))
        assert _count_users() == 0, (
            f"No user should be created when '{field}' is empty"
        )

    @pytest.mark.parametrize("field", ["name", "email", "password", "confirm_password"])
    def test_empty_field_shows_validation_error(self, client, field):
        response = client.post("/register", data=self._valid_copy_with_blank(field))
        body = response.data.decode().lower()
        assert any(
            phrase in body for phrase in ["required", "error", "empty", "invalid", "all fields"]
        ), f"Response should show a validation error when '{field}' is empty"

    def test_all_fields_empty_returns_200(self, client):
        response = client.post(
            "/register",
            data={"name": "", "email": "", "password": "", "confirm_password": ""},
        )
        assert response.status_code == 200, (
            "Submitting a completely empty form should re-render with 200"
        )

    def test_all_fields_empty_does_not_create_user(self, client):
        client.post(
            "/register",
            data={"name": "", "email": "", "password": "", "confirm_password": ""},
        )
        assert _count_users() == 0, "No user should be created from an all-empty submission"


# ===========================================================================
# HTTP semantics
# ===========================================================================


class TestRegisterHttpSemantics:
    def test_put_returns_405(self, client):
        response = client.put("/register", data=VALID_REG_DATA)
        assert response.status_code == 405, (
            "PUT /register should not be an allowed method (expected 405)"
        )

    def test_delete_returns_405(self, client):
        response = client.delete("/register")
        assert response.status_code == 405, (
            "DELETE /register should not be an allowed method (expected 405)"
        )

    def test_patch_returns_405(self, client):
        response = client.patch("/register", data=VALID_REG_DATA)
        assert response.status_code == 405, (
            "PATCH /register should not be an allowed method (expected 405)"
        )


# ===========================================================================
# Edge cases
# ===========================================================================


class TestRegisterEdgeCases:
    def test_very_long_name_is_accepted(self, client):
        data = dict(VALID_REG_DATA)
        data["name"] = "A" * 500
        data["email"] = "longname@example.com"
        response = client.post("/register", data=data)
        assert response.status_code == 302, (
            "A very long (but otherwise valid) name should not be rejected"
        )
        row = _get_user_by_email("longname@example.com")
        assert row is not None, "User with a long name should be created"
        assert row["name"] == "A" * 500, "The full long name should be stored, not truncated"

    def test_sql_injection_in_name_field_is_stored_safely(self, client):
        malicious_name = "Robert'); DROP TABLE users; --"
        data = dict(VALID_REG_DATA)
        data["name"] = malicious_name
        data["email"] = "injection-name@example.com"
        response = client.post("/register", data=data)
        assert response.status_code == 302, (
            "A SQL-injection-style name should be handled safely via parameterized "
            "queries and not crash the request"
        )
        assert _count_users() >= 1, "The users table must still exist and be queryable"
        row = _get_user_by_email("injection-name@example.com")
        assert row is not None, "User should be created with the literal (unescaped) name"
        assert row["name"] == malicious_name, (
            "The malicious string should be stored literally as data, not executed as SQL"
        )

    def test_sql_injection_in_email_field_is_stored_safely(self, client):
        malicious_email = "hacker@example.com' OR '1'='1"
        data = dict(VALID_REG_DATA)
        data["email"] = malicious_email
        response = client.post("/register", data=data)
        assert response.status_code == 302, (
            "A SQL-injection-style email should be handled safely and not crash the request"
        )
        row = _get_user_by_email(malicious_email)
        assert row is not None, (
            "User should be created with the literal (unescaped) email as stored data"
        )


# ===========================================================================
# Unit tests for database.db.create_user()
# ===========================================================================


class TestCreateUserUnit:
    def test_create_user_returns_integer_id(self, app):
        user_id = create_user("Unit User", "unit1@example.com", "unitpass1")
        assert isinstance(user_id, int), "create_user should return an integer row id"
        assert user_id > 0, "Returned id should be a positive integer"

    def test_create_user_inserts_row_with_correct_name_and_email(self, app):
        create_user("Unit User", "unit2@example.com", "unitpass2")
        row = _get_user_by_email("unit2@example.com")
        assert row is not None, "A row should exist after create_user"
        assert row["name"] == "Unit User"
        assert row["email"] == "unit2@example.com"

    def test_create_user_hashes_the_password(self, app):
        create_user("Unit User", "unit3@example.com", "plaintextpass")
        row = _get_user_by_email("unit3@example.com")
        assert row["password_hash"] != "plaintextpass", (
            "create_user must hash the password, never store it as plaintext"
        )
        assert check_password_hash(row["password_hash"], "plaintextpass"), (
            "Stored hash should verify against the original password"
        )

    def test_create_user_raises_integrity_error_on_duplicate_email(self, app):
        create_user("First User", "dupe@example.com", "pass1")
        with pytest.raises(sqlite3.IntegrityError):
            create_user("Second User", "dupe@example.com", "pass2")

    def test_create_user_duplicate_email_does_not_create_second_row(self, app):
        create_user("First User", "dupe2@example.com", "pass1")
        try:
            create_user("Second User", "dupe2@example.com", "pass2")
        except sqlite3.IntegrityError:
            pass
        conn = db_module.get_db()
        rows = conn.execute(
            "SELECT * FROM users WHERE email = ?", ("dupe2@example.com",)
        ).fetchall()
        conn.close()
        assert len(rows) == 1, "Only the first user with this email should exist"
        assert rows[0]["name"] == "First User", "The original row must remain unchanged"
