"""Container configuration uses persistent data without a Flask debugger."""

from app.runtime import create_runtime_app


def test_runtime_preserves_secret_and_database_on_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("BALLYKEEL_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("BALLYKEEL_SECRET_KEY", raising=False)
    monkeypatch.delenv("BALLYKEEL_LOCAL_DEMO", raising=False)
    first = create_runtime_app()
    second = create_runtime_app()
    assert first.secret_key == second.secret_key
    assert (tmp_path / "ballykeel.sqlite3").exists()
    assert not first.debug
    assert first.test_client().get("/staff/uploads").status_code == 302


def test_legacy_demo_flag_cannot_grant_access_with_https_cookie_settings(tmp_path, monkeypatch):
    monkeypatch.setenv("BALLYKEEL_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("BALLYKEEL_LOCAL_DEMO", "true")
    monkeypatch.setenv("BALLYKEEL_SECRET_KEY", "runtime-test-secret")
    monkeypatch.setenv("BALLYKEEL_SECURE_COOKIES", "true")
    app = create_runtime_app()
    assert not app.debug and app.secret_key == "runtime-test-secret"
    assert app.config["AUTH_COOKIE_SECURE"] and app.config["SESSION_COOKIE_SECURE"]
    assert app.test_client().get("/staff/uploads").status_code == 302
