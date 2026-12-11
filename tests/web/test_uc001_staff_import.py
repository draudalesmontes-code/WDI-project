"""UC-001 Flask staff upload, authorization, CSRF, and safe error contracts."""

import io
import re

import pytest
from app import create_app

HEADER = "part_number,description,list_price,stock"


def csv_data(*rows):
    return "\n".join((HEADER, *rows)) + "\n"


@pytest.fixture
def app(tmp_path):
    return create_app(
        {
            "TESTING": True,
            "DATABASE": str(tmp_path / "uc001-web.sqlite3"),
        }
    )


@pytest.fixture
def staff_client(app):
    client = app.test_client()
    response = client.post("/staff/login", data={
        "csrf": csrf(client, "/staff/login"), "email": "staff@example.com", "password": "staff-development-password",
    })
    assert response.location == "/staff/uploads"
    return client


def csrf(client, path="/staff/uploads"):
    response = client.get(path)
    assert response.status_code == 200
    token = re.search(rb'name="csrf" value="([^"]+)"', response.data)
    assert token
    return token.group(1).decode()


def upload(client, token, body):
    return client.post(
        "/staff/uploads",
        data={"csrf": token, "file": (io.BytesIO(body.encode()), "parts.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )


def test_staff_upload_renders_persisted_counts_errors_and_duplicate_warnings(staff_client):
    body = csv_data(
        "BRK-1042,First disc,10.00,1",
        "BRK-1042,Winning disc,12.00,2",
        "BRK-1042,Invalid later,,3",
        "GOOD-1,Valid part,3.00,0",
    )

    response = upload(staff_client, csrf(staff_client), body)

    text = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "PREVIEWED" in text
    assert "Accepted rows" in text and ">3<" in text
    assert "Effective valid rows" in text and ">2<" in text
    assert "Rejected rows" in text and ">1<" in text
    assert "Duplicate BRK-1042" in text
    assert "list_price is required" in text
    assert "Confirm import" in text


def test_staff_confirm_is_once_only_and_reports_active_snapshot(staff_client):
    response = upload(staff_client, csrf(staff_client), csv_data("NEW-1,New part,3.00,1"))
    match = re.search(r"/staff/uploads/(\d+)", response.get_data(as_text=True))
    assert match
    batch_id = match.group(1)
    token = csrf(staff_client)

    confirmed = staff_client.post(
        f"/staff/uploads/{batch_id}/confirm", data={"csrf": token}, follow_redirects=True
    )
    assert confirmed.status_code == 200
    assert "Import confirmed" in confirmed.get_data(as_text=True)
    assert "Active snapshot:" in confirmed.get_data(as_text=True)

    repeated = staff_client.post(
        f"/staff/uploads/{batch_id}/confirm", data={"csrf": token}
    )
    assert repeated.status_code == 409
    assert "no longer previewable" in repeated.get_data(as_text=True)
def test_zero_effective_preview_cannot_be_confirmed_and_button_is_disabled(staff_client):
    response = upload(staff_client, csrf(staff_client), csv_data("BAD-1,Missing price,,1"))
    text = response.get_data(as_text=True)
    match = re.search(r"/staff/uploads/(\d+)", text)
    assert match
    assert 'disabled>Confirm import' in text

    rejected = staff_client.post(
        f"/staff/uploads/{match.group(1)}/confirm",
        data={"csrf": csrf(staff_client)},
    )
    assert rejected.status_code == 409
    assert "zero effective valid rows" in rejected.get_data(as_text=True)


def test_staff_routes_require_csrf_and_customer_cannot_mutate_staff_state(app, staff_client):
    anonymous = app.test_client()
    assert anonymous.get("/staff/uploads").status_code in {302, 303, 401, 403}
    assert anonymous.post("/staff/rollback").status_code in {302, 303, 401, 403}

    customer = app.test_client()
    login_page = customer.get("/login")
    token = re.search(rb'name="csrf" value="([^"]+)"', login_page.data).group(1).decode()
    login = customer.post(
        "/login",
        data={"csrf": token, "email": "bronze@example.com", "password": "bronze-password"},
    )
    assert login.status_code in {302, 303}
    assert customer.get("/staff/uploads").status_code in {302, 303, 401, 403}
    assert customer.post("/staff/rollback").status_code in {302, 303, 401, 403}

    assert staff_client.post("/staff/rollback").status_code == 400


def test_root_rollback_reports_unavailable_without_deleting_root(staff_client):
    token = csrf(staff_client)
    response = staff_client.post("/staff/rollback", data={"csrf": token})
    assert response.status_code == 409
    assert "root snapshot cannot be rolled back" in response.get_data(as_text=True)
