"""UC-004 integration smoke contracts that do not invent application services.

These checks become executable when the approved Flask application factory is
present.  Until then they skip explicitly instead of pretending persistence or
transaction behavior exists.
"""

import importlib

import pytest


@pytest.fixture
def flask_app(tmp_path):
    try:
        module = importlib.import_module("app")
    except ModuleNotFoundError as exc:
        pytest.skip(f"application package is not implemented: {exc}")

    factory = getattr(module, "create_app", None)
    if factory is None:
        pytest.skip("app.create_app is not available")

    try:
        application = factory(
            {
                "TESTING": True,
                "DATABASE": str(tmp_path / "uc004.sqlite3"),
            }
        )
    except TypeError:
        application = factory()
        application.config.update(
            TESTING=True,
            DATABASE=str(tmp_path / "uc004.sqlite3"),
        )
    return application


def test_approved_flask_route_surface_is_available(flask_app):
    """UC004-I-05/06: verify the approved boundary when the app is available."""
    routes = {
        rule.rule
        for rule in flask_app.url_map.iter_rules()
    }

    assert {"/login", "/logout", "/catalogue"}.issubset(routes)
    assert {
        "/staff/uploads",
        "/staff/rollback",
    }.issubset(routes)


def test_catalogue_route_does_not_expose_data_to_anonymous_requests(flask_app):
    """UC004-AC-11: anonymous access must be denied or redirected safely."""
    response = flask_app.test_client().get("/catalogue")

    assert response.status_code in {302, 303, 401, 403}
    body = response.get_data(as_text=True).lower()
    assert "list_price" not in body
    assert "stock_quantity" not in body
