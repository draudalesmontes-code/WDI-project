"""UC-004 browser smoke scaffolding using only approved visible contracts."""

import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize("level,price", [("bronze", "11.25"), ("silver", "10.63"), ("gold", "10.00")])
def test_customer_catalogue_smoke_and_screenshot(playwright_page, screenshot_path, level, price):
    """Real seeded-account journey; no secrets are included in screenshots."""
    page = playwright_page
    expect(page.get_by_role("heading", name="Customer login", exact=True)).to_be_visible()
    page.screenshot(path=screenshot_path / f"customer-{level}-login.png", full_page=True)
    page.get_by_label("Email").fill(f"{level}@example.com")
    page.get_by_label("Password").fill(f"{level}-password")
    page.get_by_role("button", name="Log in").click()
    page.wait_for_url("**/catalogue")
    expect(page.get_by_text(f"{level.title()} membership", exact=True)).to_be_visible()
    tier_colors = {
        "bronze": "rgb(255, 241, 226)",
        "silver": "rgb(237, 241, 246)",
        "gold": "rgb(255, 248, 223)",
    }
    expect(page.locator(".membership-badge")).to_have_css("background-color", tier_colors[level])
    page.get_by_label("Part number or description").fill("BRK-1001")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.get_by_text(f"{price} ex VAT", exact=True)).to_be_visible()
    expect(page.get_by_text(f"Your {level.title()} price", exact=True)).to_be_visible()
    expect(page.get_by_text("In stock", exact=True)).to_be_visible()
    page.screenshot(path=screenshot_path / f"customer-{level}-search.png", full_page=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_label("Part number or description").fill("FLT-2001")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.get_by_text("Out of stock", exact=True)).to_be_visible()
    assert "stock_quantity" not in page.content()
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    page.screenshot(path=screenshot_path / f"customer-{level}-mobile-stock.png", full_page=True)
    page.get_by_label("Part number or description").fill("NO-SUCH-PART")
    page.get_by_role("button", name="Search", exact=True).click()
    expect(page.get_by_role("heading", name="No parts found")).to_be_visible()
    page.screenshot(path=screenshot_path / f"customer-{level}-empty.png", full_page=True)
    page.get_by_role("button", name="Log out").click()
    page.wait_for_url("**/login")
