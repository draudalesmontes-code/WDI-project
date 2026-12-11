"""Real browser tests using an isolated database and loopback HTTP server."""

import os
import threading
from pathlib import Path

import pytest
from app import create_app
from werkzeug.serving import make_server


@pytest.fixture
def browser_base_url(tmp_path):
    app = create_app({"TESTING": True,
                      "DATABASE": str(tmp_path / "browser.sqlite3")})
    server = make_server("127.0.0.1", 0, app, threaded=True)
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    worker.join(timeout=5)
    server.server_close()


@pytest.fixture
def screenshot_path(browser_engine):
    root = Path(__file__).parents[2] / "reports" / "verification" / "screenshots"
    if browser_engine != "chromium":
        root /= browser_engine
    root.mkdir(parents=True, exist_ok=True)
    return root


@pytest.fixture(params=["chromium", "firefox", "webkit"])
def browser_engine(request):
    return request.param


@pytest.fixture
def playwright_page(browser_base_url, browser_engine):
    from playwright.sync_api import sync_playwright
    # Local cache is a fallback; standard Playwright installations work too.
    cache = Path("/private/tmp/wdi-playwright-browsers")
    if cache.exists():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(cache))
    with sync_playwright() as runtime:
        browser = getattr(runtime, browser_engine).launch()
        page = browser.new_page()
        page.goto(browser_base_url + "/login")
        yield page
        browser.close()
