"""UC-001 real browser evidence for preview, confirmation, cancel and rollback."""

import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize("width", [1280, 390])
def test_staff_import_preview_confirm_and_rollback(playwright_page, browser_base_url, screenshot_path, width):
    page = playwright_page
    page.set_viewport_size({"width": width, "height": 900})
    page.get_by_role("link", name="Staff login", exact=True).click()
    expect(page.get_by_role("heading", name="Staff login", exact=True)).to_be_visible()
    page.screenshot(path=screenshot_path / f"staff-login-{width}.png", full_page=True)
    page.get_by_label("Email").fill("staff@example.com")
    page.get_by_label("Password").fill("staff-development-password")
    page.get_by_role("button", name="Log in", exact=True).click()
    page.wait_for_url("**/staff/uploads")
    expect(page.get_by_text("Staff account", exact=True)).to_be_visible()
    workspace = page.locator(".staff-workspace").bounding_box()
    assert workspace["width"] >= width * 0.95
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path=screenshot_path / f"staff-upload-{width}.png", full_page=True)
    payload = ("part_number,description,list_price,stock\n"
               "BRK-1042,First disc,10.00,1\n"
               "BRK-1042,Winning disc,12.00,2\n"
               "BAD-1,Missing price,,1\n").encode()
    def upload():
        page.goto(f"{browser_base_url}/staff/uploads")
        page.get_by_label("CSV file").set_input_files({"name": "parts.csv", "mimeType": "text/csv", "buffer": payload})
        page.get_by_role("button", name="Preview upload").click()
    upload()
    expect(page.get_by_text("Status: PREVIEWED", exact=True)).to_be_visible()
    expect(page.get_by_text("list_price is required", exact=False)).to_be_visible()
    assert page.get_by_text("Duplicate BRK-1042", exact=False).count() >= 1
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path=screenshot_path / f"staff-preview-{width}.png", full_page=True)
    page.get_by_role("button", name="Confirm import", exact=True).click()
    expect(page.get_by_text("Import confirmed", exact=False)).to_be_visible()
    page.screenshot(path=screenshot_path / f"staff-confirmed-{width}.png", full_page=True)
    page.get_by_role("link", name="Upload another CSV").click()
    page.get_by_role("button", name="Restore previous catalogue").click()
    expect(page.get_by_text("Catalogue rollback restored snapshot", exact=False)).to_be_visible()
    page.screenshot(path=screenshot_path / f"staff-rollback-{width}.png", full_page=True)
    upload()
    page.get_by_role("button", name="Cancel preview").click()
    expect(page.get_by_text("Preview cancelled", exact=False)).to_be_visible()
    page.get_by_role("button", name="Log out", exact=True).click()
    page.wait_for_url("**/staff/login")
    page.goto(f"{browser_base_url}/staff/uploads")
    expect(page.get_by_role("heading", name="Staff login", exact=True)).to_be_visible()
