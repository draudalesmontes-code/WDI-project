from contextlib import closing

import pytest

from app import create_app
from app.db import active_snapshot_id, connect
from app.identity.infrastructure.sessions import create_session


@pytest.fixture
def catalogue(tmp_path):
    app = create_app({"TESTING": True, "DATABASE": str(tmp_path / "catalogue.sqlite")})
    with closing(connect(app.config["DATABASE"])) as db:
        with db:
            db.execute("INSERT INTO catalogue_parts VALUES (?, ?, ?, ?, ?)",
                       (active_snapshot_id(db), "TEST-42", "<script>sample</script>", 1010, 734621))
        yield app.test_client(), db


def sign_in(client, db, level):
    user = db.execute("SELECT id FROM users WHERE email = ?", (f"{level}@example.com",)).fetchone()
    client.set_cookie("session", create_session(db, user["id"]))


def test_each_sessions_current_price_ignores_browser_overrides(catalogue):
    client, db = catalogue
    prices = {"bronze": "9.09", "silver": "8.59", "gold": "8.08"}
    for level, price in prices.items():
        sign_in(client, db, level)
        response = client.get("/catalogue", query_string=dict(
            q="test-", customer_id="999", price_level="GOLD", discount=100,
            list_price=0, stock=0, snapshot_id=999,
        ))
        assert response.status_code == 200
        assert f"{price} ex VAT" in response.text
        assert f"{level.title()} membership" in response.text
        assert f"Your {level.title()} price" in response.text
        assert "In stock" in response.text and "&lt;script&gt;sample" in response.text
        for secret in ("734621", "10.10", "<script>sample", "customer_id", "price_level", "stock_quantity"):
            assert secret not in response.text
        for other in prices.keys() - {level}:
            assert f"{prices[other]} ex VAT" not in response.text
            assert f"{other}@example.com" not in response.text
            assert f"{other.title()} membership" not in response.text
    with db:
        db.execute("UPDATE customers SET price_level='SILVER' WHERE name='Gold Garage'")
    assert "8.59 ex VAT" in client.get("/catalogue?q=test").text
    assert "Out of stock" in client.get("/catalogue?q=flt").text


def test_empty_no_match_and_input_validation(catalogue):
    client, db = catalogue
    assert client.get("/catalogue?q=test").location.startswith("/login")
    sign_in(client, db, "bronze")
    for query, message, status in [
        ("  ", "Start your search", 200), ("<unmatched>", "&lt;unmatched&gt;", 200),
        ("%", "No parts found", 200), ("z" * 101, "100 characters", 400),
    ]:
        response = client.get("/catalogue", query_string={"q": query})
        assert response.status_code == status
        assert message in response.text and "<script>" not in response.text
        assert "TEST-42" not in response.text and "BRK-1001" not in response.text


@pytest.mark.parametrize("damage", [
    "DELETE FROM app_state",
    "UPDATE catalogue_parts SET description='' WHERE part_number='TEST-42'",
    "DROP TABLE catalogue_parts",
    "UPDATE app_state SET value=99999 WHERE key='active_snapshot_id'",
])
def test_read_failures_are_generic(catalogue, damage):
    client, db = catalogue
    sign_in(client, db, "silver")
    with db:
        db.execute(damage)
    response = client.get("/catalogue?q=test")
    assert response.status_code == 503
    assert "Catalogue unavailable." in response.text
    for private in ("Traceback", "no such table", "snapshot", "invalid stored data", "8.59 ex VAT"):
        assert private not in response.text
