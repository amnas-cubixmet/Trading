"""Run against disposable local services only."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"),
        args=["--no-sandbox", "--no-proxy-server"],
    )
    page = b.new_page(viewport={"width": 1350, "height": 900})
    page.set_default_timeout(5000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: print(m.text[:200]) if m.type == "error" else None)
    page.on("dialog", lambda d: d.accept())

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    page.goto("http://127.0.0.1:3000")
    page.set_default_timeout(45000)
    expect(page.get_by_text("DATA UNAVAILABLE", exact=True)).to_be_visible()
    page.get_by_placeholder("Company, symbol or index").fill("RELIANCE")
    click("Search instruments")
    page.get_by_role("row").filter(
        has_text="RELIANCE INDUSTRIES LTD"
    ).first.get_by_role("button").click()
    page.get_by_label("From", exact=True).fill("2025-01-01")
    page.get_by_label("Through", exact=True).fill("2025-12-31")
    click("Fetch verified history")
    page.wait_for_selector(".plot canvas")
    page.wait_for_timeout(500)
    if os.getenv("SHOT"):
        page.screenshot(path="/tmp/ui.png")
    click("Step")
    expect(page.get_by_text("101 / 249", exact=False)).to_be_visible()
    click("Start")
    page.wait_for_timeout(1200)
    click("Emergency stop")
    click("Check health & unlock")
    click("Strategy lab")
    click("Run backtest")
    expect(page.get_by_text("Strategy comparison")).to_be_visible()
    click("Strategy lab")
    click("Create paper account")
    expect(page.get_by_text("100 / 249", exact=False)).to_be_visible()
    click("Research")
    click("Run study")
    expect(page.get_by_text("Walk-forward evaluation")).to_be_visible()
    expect(page.get_by_text("Strategy discovery")).to_be_visible()
    page.set_viewport_size({"width": 360, "height": 800})
    for tab in [
        "Research",
        "Portfolio",
        "Reports",
        "Data center",
        "Journal",
        "Local AI",
        "System",
        "Learn",
        "Strategy lab",
        "Terminal",
    ]:
        click(tab)
        expect(page.locator("h1")).to_have_text(tab)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), tab
    assert not errors, errors
    b.close()
    print("Browser passed")
