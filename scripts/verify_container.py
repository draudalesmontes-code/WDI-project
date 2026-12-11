"""Verify the running local Compose demo; optionally restart it to test persistence."""

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright


def wait_until_ready(base_url: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            with urlopen(base_url + "/login", timeout=2) as response:
                if response.status == 200:
                    return
        except (URLError, TimeoutError, ConnectionError):
            time.sleep(0.25)
    raise RuntimeError("Local container did not become ready within 30 seconds")


def verify(base_url: str, restart: bool) -> dict:
    if urlparse(base_url).hostname not in {"localhost", "127.0.0.1"}:
        raise ValueError("Run this fixture-data check only against the local demo")
    wait_until_ready(base_url)
    evidence = Path("reports/verification/screenshots")
    evidence.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as runtime:
        browser = runtime.chromium.launch()
        customer = browser.new_page()
        customer.goto(base_url + "/login")
        customer.get_by_label("Email").fill("gold@example.com")
        customer.get_by_label("Password").fill("gold-password")
        customer.get_by_role("button", name="Log in", exact=True).click()
        customer.get_by_label("Part number or description").fill("BRK-1001")
        customer.get_by_role("button", name="Search", exact=True).click()
        expect(customer.get_by_text("Gold membership", exact=True)).to_be_visible()
        expect(customer.get_by_text("10.00 ex VAT", exact=True)).to_be_visible()
        customer.screenshot(path=evidence / "docker-customer-gold.png", full_page=True)
        if restart:
            subprocess.run(["docker", "compose", "restart", "app"], check=True)
            wait_until_ready(base_url)
            customer.reload()
            expect(customer.get_by_text("10.00 ex VAT", exact=True)).to_be_visible()
            expect(customer.get_by_text("Gold membership", exact=True)).to_be_visible()

        staff_context = browser.new_context()
        staff = staff_context.new_page()
        staff.goto(base_url + "/staff/login")
        staff.get_by_label("Email").fill("staff@example.com")
        staff.get_by_label("Password").fill("staff-development-password")
        staff.get_by_role("button", name="Log in", exact=True).click()
        expect(staff).to_have_url(base_url + "/staff/uploads")
        staff.get_by_label("CSV file").set_input_files({
            "name": "parts.csv", "mimeType": "text/csv",
            "buffer": Path("examples/parts-sample.csv").read_bytes(),
        })
        staff.get_by_role("button", name="Preview upload", exact=True).click()
        expect(staff.get_by_text("Status: PREVIEWED", exact=True)).to_be_visible()
        staff.screenshot(path=evidence / "docker-upload-preview.png", full_page=True)
        staff.get_by_role("button", name="Confirm import", exact=True).click()
        expect(staff.get_by_text("Import confirmed", exact=False)).to_be_visible()
        staff.get_by_role("link", name="Upload another CSV").click()
        staff.get_by_role("button", name="Restore previous catalogue").click()
        expect(staff.get_by_text("Catalogue rollback restored snapshot", exact=False)).to_be_visible()
        staff.screenshot(path=evidence / "docker-rollback.png", full_page=True)
        customer.reload()
        expect(customer.get_by_text("10.00 ex VAT", exact=True)).to_be_visible()
        staff_context.close()
        browser.close()
    return {"url": base_url, "customer_login": "passed", "membership_and_prefix_search": "passed",
            "upload_confirm_rollback": "passed", "customer_after_rollback": "passed",
            "restart_session_persistence": "passed" if restart else "not run",
            "screenshots": ["docker-customer-gold.png", "docker-upload-preview.png", "docker-rollback.png"]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--restart", action="store_true", help="Restart this project's Compose service during the check")
    args = parser.parse_args()
    cache = Path("/private/tmp/wdi-playwright-browsers")
    if cache.exists():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(cache))
    result = verify(args.url.rstrip("/"), args.restart)
    Path("reports/verification/container-smoke.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
