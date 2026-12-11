"""UC-005 shared login, server-assigned roles and staff session revocation."""

import re
from contextlib import closing

import pytest
from app import create_app
from app.db import connect


@pytest.fixture
def client(tmp_path):
    app = create_app({
        "TESTING": True, "DATABASE": str(tmp_path / "staff.sqlite"),
        "DEV_STAFF_CONTEXT": True, "LOCAL_DEMO": True,
    })
    return app.test_client()


def test_legacy_config_and_client_role_cannot_grant_staff_access(client):
    client.set_cookie("role", "STAFF")
    assert client.get("/").location == "/login"
    assert client.get("/staff/uploads?role=STAFF").location.startswith("/staff/login")
    csrf = re.search(r'name="csrf" value="([^"]+)"', client.get("/login").text)[1]
    result = client.post("/login", data={
        "csrf": csrf, "role": "STAFF", "email": "bronze@example.com", "password": "bronze-password",
    })
    assert result.location == client.get("/").location == "/catalogue"
    assert client.post("/staff/rollback", data={"csrf": csrf, "role": "STAFF"}).location.startswith("/staff/login")


def test_staff_login_requires_csrf_ignores_client_role_and_revokes_on_logout(client):
    credentials = {"email": "staff@example.com", "password": "staff-development-password", "role": "CUSTOMER"}
    csrf = re.search(r'name="csrf" value="([^"]+)"', client.get("/staff/login").text)[1]
    assert client.post("/staff/login", data=credentials).status_code == 400
    assert client.get_cookie("session") is None
    response = client.post("/staff/login", data={**credentials, "csrf": csrf})
    assert response.location == client.get("/").location == "/staff/uploads"
    token = client.get_cookie("session").value
    assert client.get("/catalogue?role=CUSTOMER").location.startswith("/login")
    assert client.post("/logout").status_code == 400
    assert client.get("/staff/uploads").status_code == 200
    assert client.post("/logout", data={"csrf": csrf}).location == "/staff/login"
    assert client.get_cookie("session") is None
    client.set_cookie("session", token)
    assert client.get("/staff/uploads").location.startswith("/staff/login")
    assert client.get("/").location == "/login"


def test_staff_login_entry_uses_shared_authentication(client):
    page = client.get("/staff/login")
    assert "Staff login</h1>" in page.text
    csrf = re.search(r'name="csrf" value="([^"]+)"', page.text)[1]
    result = client.post("/staff/login", data={
        "csrf": csrf, "email": "staff@example.com", "password": "staff-development-password",
    })
    assert result.location == "/staff/uploads"
    assert client.get("/staff/uploads").status_code == 200


@pytest.mark.parametrize("path,email,password,heading", [
    ("/login", "staff@example.com", "staff-development-password", "Customer login"),
    ("/staff/login", "bronze@example.com", "bronze-password", "Staff login"),
])
def test_login_rejects_other_role_without_creating_a_session(client, path, email, password, heading):
    page = client.get(path)
    assert f">{heading}</h1>" in page.text
    csrf = re.search(r'name="csrf" value="([^"]+)"', page.text)[1]
    response = client.post(path, data={
        "csrf": csrf, "email": email, "password": password,
        "role": "STAFF" if path == "/staff/login" else "CUSTOMER",
    })
    assert response.status_code == 401
    assert "Invalid email or password." in response.text
    assert f">{heading}</h1>" in response.text
    assert client.get_cookie("session") is None
    unknown = client.post(path, data={"csrf": csrf, "email": "unknown@example.com", "password": "wrong"})
    assert unknown.status_code == 401
    assert unknown.data == response.data
    with closing(connect(client.application.config["DATABASE"])) as connection:
        assert connection.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 0


@pytest.mark.parametrize("initial_path,email,password,wrong_path", [
    ("/login", "bronze@example.com", "bronze-password", "/staff/login"),
    ("/staff/login", "staff@example.com", "staff-development-password", "/login"),
])
def test_wrong_login_page_preserves_the_existing_session(client, initial_path, email, password, wrong_path):
    csrf = re.search(r'name="csrf" value="([^"]+)"', client.get(initial_path).text)[1]
    credentials = {"csrf": csrf, "email": email, "password": password}
    assert client.post(initial_path, data=credentials).status_code == 302
    token = client.get_cookie("session").value
    home = client.get("/").location
    assert client.post(wrong_path, data=credentials).status_code == 401
    assert client.get_cookie("session").value == token
    assert client.get("/").location == home
    assert client.get(home).status_code == 200
