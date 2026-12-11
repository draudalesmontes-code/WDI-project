"""UC-002 authentication through the Flask cookie and SQLite boundaries."""

import hashlib
import re
import sqlite3
from contextlib import closing
from datetime import datetime

import pytest
from app import create_app
from app.db import connect
from app.identity.infrastructure.sessions import InvalidSession, resolve_session
from werkzeug.security import check_password_hash


@pytest.fixture
def client(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "auth.sqlite")})
    return app.test_client()


@pytest.fixture
def db(client):
    with closing(connect(client.application.config["DATABASE"])) as connection:
        yield connection


@pytest.fixture
def csrf(client):
    page = client.get("/login")
    assert client.get_cookie("ballykeel_csrf")
    assert client.get_cookie("session") is None
    return re.search(r'name="csrf" value="([^"]+)"', page.text)[1]


def login(client, csrf, **options):
    return client.post("/login", data={
        "csrf": csrf, "email": "bronze@example.com", "password": "bronze-password",
    }, **options)


def test_generic_credential_failures(client, csrf, db):
    responses = []
    for email, password in [
        ("bronze@example.com", "wrong"), ("unknown@example.com", "wrong"),
        ("", ""), ("malformed", ""), ("staff@example.com", "wrong"),
    ]:
        response = client.post("/login", data={"email": email, "password": password, "csrf": csrf})
        assert response.status_code == 401
        responses.append(response.data)
    assert len(set(responses)) == 1
    assert b"Invalid email or password." in responses[0]
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    assert client.get_cookie("session") is None


def test_persistence_rotation_and_expiry(client, csrf, db):
    saved = db.execute("SELECT id, password_hash FROM users WHERE email = 'bronze@example.com'").fetchone()
    assert check_password_hash(saved["password_hash"], "bronze-password")
    assert login(client, csrf).location == "/catalogue"
    first = client.get_cookie("session").value
    assert login(client, csrf).location == "/catalogue"
    current = client.get_cookie("session").value
    assert current != first
    with pytest.raises(InvalidSession):
        resolve_session(db, first)
    row, = db.execute("SELECT * FROM sessions").fetchall()
    assert row["id_hash"] == hashlib.sha256(current.encode()).hexdigest()
    assert row["user_id"] == saved["id"]
    expiry = datetime.fromisoformat(row["expires_at"])
    assert expiry > datetime.fromisoformat(row["created_at"])
    with pytest.raises(InvalidSession):
        resolve_session(db, current, now=expiry)
    with db:
        db.execute("UPDATE sessions SET expires_at = created_at")
    assert client.get("/catalogue").location.startswith("/login")


def test_cookie_policy_and_fixed_destination(client, csrf):
    for scheme, forced, expected in [("http", False, False), ("http", True, True), ("https", False, True)]:
        client.application.config["AUTH_COOKIE_SECURE"] = forced
        response = login(client, csrf, base_url=f"{scheme}://localhost",
                         query_string={"next": "https://outside.example/path"})
        assert response.location == "/catalogue"
        cookie = client.get_cookie("session")
        assert cookie.secure is expected
        assert cookie.http_only and cookie.same_site == "Lax"


def test_csrf_logout_and_replay(client, csrf, db):
    assert login(client, csrf).status_code == 302
    token = client.get_cookie("session").value
    for invalid in ("", "incorrect", "é"):
        assert login(client, invalid).status_code == 400
        assert client.post("/logout", data={"csrf": invalid}).status_code == 400
        assert client.get_cookie("session").value == token
        assert client.get("/catalogue").status_code == 200
    assert client.post("/logout", data={"csrf": csrf}).location == "/login"
    assert client.get_cookie("session") is None
    assert db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0
    for replay in (None, token, "malformed"):
        if replay:
            client.set_cookie("session", replay)
        assert client.get("/catalogue").location.startswith("/login")
        assert client.post("/logout", data={"csrf": csrf}).location == "/login"


def test_customer_context_and_role_isolation(client, csrf, db):
    gold = db.execute("SELECT customer_id FROM users WHERE email='gold@example.com'").fetchone()[0]
    client.set_cookie("price_level", "GOLD")
    client.post("/login", data={"csrf": csrf, "email": "bronze@example.com", "password": "bronze-password",
                                "customer_id": gold, "price_level": "GOLD", "role": "STAFF"})
    response = client.get("/catalogue", query_string={"customer_id": gold, "price_level": "GOLD"})
    assert "bronze@example.com" in response.text and "gold@example.com" not in response.text
    token = client.get_cookie("session").value
    identity = resolve_session(db, token)
    assert identity.customer_id != gold and identity.price_level.value == "BRONZE"
    with db:
        db.execute("UPDATE customers SET price_level='SILVER' WHERE id=?", (identity.customer_id,))
    assert resolve_session(db, token).price_level.value == "SILVER"
    assert client.get("/staff/uploads").location.startswith("/staff/login")
    response = client.post("/login", data={
        "csrf": csrf, "email": "gold@example.com", "password": "gold-password",
        "customer_id": identity.customer_id, "price_level": "BRONZE",
    })
    assert response.location == "/catalogue"
    gold_identity = resolve_session(db, client.get_cookie("session").value)
    assert gold_identity.customer_id == gold and gold_identity.price_level.value == "GOLD"
    response = client.post("/staff/login", data={
        "csrf": csrf, "email": "staff@example.com", "password": "staff-development-password",
    })
    assert response.location == "/staff/uploads"
    assert client.get("/staff/uploads").status_code == 200
    assert client.get("/catalogue").location.startswith("/login")


def test_persistence_failure_preserves_existing_session(client, csrf, db):
    login(client, csrf)
    original = client.get_cookie("session").value
    for operation in ("INSERT", "DELETE"):
        with db:
            db.execute(f"""CREATE TRIGGER fail_session BEFORE {operation} ON sessions
                           BEGIN SELECT RAISE(ABORT, 'database unavailable'); END""")
        response = login(client, csrf) if operation == "INSERT" else client.post("/logout", data={"csrf": csrf})
        assert response.status_code == 503
        assert client.get_cookie("session").value == original
        assert client.get("/catalogue").status_code == 200
        with db:
            db.execute("DROP TRIGGER fail_session")


def test_lookup_database_error_is_not_an_anonymous_redirect(client, csrf, db):
    login(client, csrf)
    with db:
        db.execute("DROP TABLE sessions")
    with pytest.raises(sqlite3.OperationalError):
        client.get("/catalogue")
