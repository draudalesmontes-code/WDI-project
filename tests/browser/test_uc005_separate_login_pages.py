"""Role-specific login pages reject the other account type before signing in."""

import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize("portal,email,password,other_email,other_password,home", [
    ("customer", "bronze@example.com", "bronze-password", "staff@example.com", "staff-development-password", "/catalogue"),
    ("staff", "staff@example.com", "staff-development-password", "bronze@example.com", "bronze-password", "/staff/uploads"),
])
def test_separate_login_pages(playwright_page, browser_base_url, screenshot_path,
                              portal, email, password, other_email, other_password, home):
    page = playwright_page
    path = "/staff/login" if portal == "staff" else "/login"
    heading = f"{portal.title()} login"
    page.goto(browser_base_url + path)
    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    page.get_by_label("Email").fill(other_email)
    page.get_by_label("Password").fill(other_password)
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(page).to_have_url(browser_base_url + path)
    expect(page.get_by_role("alert")).to_have_text("Invalid email or password.")
    assert all(cookie["name"] != "session" for cookie in page.context.cookies())
    page.screenshot(path=screenshot_path / f"{portal}-wrong-role.png", full_page=True)
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in", exact=True).click()
    expect(page).to_have_url(browser_base_url + home)
    page.get_by_role("button", name="Log out", exact=True).click()
    expect(page).to_have_url(browser_base_url + path)
    expect(page.get_by_role("heading", name=heading, exact=True)).to_be_visible()
