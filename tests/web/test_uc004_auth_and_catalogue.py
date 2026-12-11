"""UC-004 Flask-boundary checks for authorization and safe projections."""

import importlib

import pytest


@pytest.fixture
def client(tmp_path):
    try:
        module = importlib.import_module("app")
    except ModuleNotFoundError as exc:
        pytest.skip(f"application package is not implemented: {exc}")

    factory = getattr(module, "create_app", None)
    if factory is None:
        pytest.skip("app.create_app is not available")

    try:
        application = factory(
            {"TESTING": True, "DATABASE": str(tmp_path / "uc004.sqlite3")}
        )
    except TypeError:
        application = factory()
        application.config.update(
            TESTING=True,
            DATABASE=str(tmp_path / "uc004.sqlite3"),
        )
    return application.test_client()


def test_staff_upload_is_not_available_to_anonymous_users(client):
    """UC004-AC-11: staff operations require an authenticated staff context."""
    response = client.get("/staff/uploads")

    assert response.status_code in {302, 303, 401, 403, 405}
    assert "password" not in response.get_data(as_text=True).lower()


def test_customer_cannot_mutate_staff_state_without_a_session(client):
    """UC004-I-05/07: anonymous mutation attempts fail safely."""
    response = client.post("/staff/rollback", follow_redirects=False)

    assert response.status_code in {302, 303, 401, 403, 405}
