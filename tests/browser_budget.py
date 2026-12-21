"""Run on a disposable disarmed workstation with genuine equity history."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"),
        args=["--no-sandbox", "--no-proxy-server"],
    )
    page = browser.new_page(viewport={"width": 1380, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_default_timeout(30000)
    page.goto("http://127.0.0.1:3000")

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    click("Opportunities")
    box = page.locator("section.budget")
    expect(
        box.get_by_text("NO SUITABLE OPPORTUNITY FOR CURRENT BUDGET.", exact=True)
    ).to_be_visible()
    capital = page.get_by_label("Virtual capital (₹)", exact=True)
    for n in (100, 500, 1000, 5000, 10000, 600):
        click(f"₹{n:,}")
        expect(capital).to_have_value(str(n))
        expect(box.locator("dd").first).to_have_text(f"₹{n:,.2f}", timeout=15000)
    expect(box.locator("dd").nth(1)).to_have_text("₹450.00")
    expect(box.locator("dd").nth(3)).to_have_text("₹1.50")
    box.get_by_text("Historical budget study", exact=True).click()
    with page.expect_response(
        lambda r: r.url.endswith("/budget/research") and r.request.method == "POST"
    ) as result:
        click("Compare budgets")
    assert result.value.ok
    body = result.value.json()
    assert len(body["trials"]) == 6 and body["classification"] == "HISTORICAL"
    expect(box.locator("tbody tr")).to_have_count(6)
    expect(box).to_contain_text(body["key"])
    capital.fill("99")
    expect(box.get_by_role("alert")).to_be_visible()
    expect(box.locator("tbody tr")).to_have_count(0)
    capital.fill("731")
    click("Compare budgets")
    expect(box.locator("tbody tr")).to_have_count(7, timeout=15000)
    for width in (360, 390, 430):
        page.set_viewport_size({"width": width, "height": 840})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1380, "height": 900})
    click("Paper account settings")
    expect(page.get_by_label("Virtual ₹", exact=True)).to_have_value("731")
    expect(page.get_by_role("button", name="Enable live paper")).to_be_disabled()
    assert not errors, errors
    browser.close()
    print(
        "Budget presets, historical study, invalid input, mobile and disarmed handoff passed"
    )
