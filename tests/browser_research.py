"""Run on disposable services with genuine NSE and BSE equities and both benchmarks."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"),
        args=["--no-sandbox", "--no-proxy-server"],
    )
    page = browser.new_page(viewport={"width": 1370, "height": 900})
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    page.goto("http://127.0.0.1:3000")
    click("Momentum")
    expect(page.get_by_text("Session breadth")).to_be_visible()
    expect(page.get_by_text("NSE_INDEX|Nifty 50", exact=False)).to_be_visible()
    page.get_by_label("Lookback").select_option("252")
    expect(page.get_by_text("252 sessions", exact=False)).to_be_visible()
    page.get_by_label("Research exchange").select_option("BSE")
    expect(page.get_by_text("BSE_INDEX|SENSEX", exact=False)).to_be_visible()
    page.get_by_label("Research exchange").select_option("NSE")
    expect(page.get_by_text("NSE_INDEX|Nifty 50", exact=False)).to_be_visible()
    click("Advanced Scans")
    page.get_by_label("Find scan").fill("Golden")
    expect(page.locator(".scan-list button").first).to_be_visible()
    click("Chart Patterns")
    expect(page.locator(".plot")).to_have_attribute("data-levels", "2")
    click("Strategies")
    with page.expect_response(
        lambda r: "intelligence/experiments" in r.url and r.request.method == "POST"
    ) as response:
        click("Evaluate models")
    assert response.value.ok
    expect(page.get_by_text("Random forest")).to_be_visible()
    page.get_by_label("Research horizon").select_option("5")
    click("Compare stocks")
    expect(page.get_by_role("columnheader", name="Rank correlation")).to_be_visible()
    page.get_by_text("Validation dates, calibration and volatility").click()
    expect(page.get_by_role("columnheader", name="Base Brier")).to_be_visible()
    with page.expect_response(
        lambda r: "intelligence/experiments" in r.url and r.request.method == "POST"
    ) as comparison:
        click("Compare strategies")
    trial = comparison.value.json()
    policy = trial["regimePolicy"]
    assert not policy["promotion"] and policy["plan"]["trials"]
    expect(
        page.get_by_role("heading", name=f"Trial #{trial['id']}", exact=True)
    ).to_be_visible()
    page.get_by_text("Strategy selection by market regime").click()
    group = policy["plan"]["trials"][0]
    label = group["regime"] + " · " + (group["selected"] or "Abstain")
    page.get_by_text(label, exact=True).click()
    expect(page.get_by_role("columnheader", name="Double-fee net")).to_be_visible()
    page.get_by_text("Strategy selection by market regime").click()
    expect(page.get_by_text("Relative strength", exact=True).first).to_be_visible()
    page.get_by_text("Holdout results by market regime").click()
    if trial["strategies"][0]["holdout"]["cohorts"]:
        expect(
            page.get_by_role("columnheader", name="Net at double fees")
        ).to_be_visible()
    else:
        expect(
            page.get_by_text("No completed simulated trades", exact=False).first
        ).to_be_visible()
    click("Research")
    page.locator(".choices button:not(.active):enabled").first.click()
    click("Run study")
    summary = page.get_by_text("Return correlations", exact=False)
    expect(summary).to_be_visible(timeout=40000)
    summary.click()
    expect(page.get_by_text("Pearson correlation", exact=False)).to_be_visible()
    page.get_by_text("Futures & options · Historical monitor").click()
    with page.expect_response(
        lambda r: "intelligence/contracts" in r.url and r.request.method == "POST",
        timeout=95000,
    ) as received:
        click("Fetch contract history")
    assert received.value.ok, received.value.status
    rows = received.value.json()["sessions"]
    assert any(row["ratio"] is not None for row in rows)
    expect(page.get_by_role("columnheader", name="Strike PCR")).to_be_visible()
    page.set_viewport_size({"width": 360, "height": 800})
    for name in [
        "Research",
        "Chart Patterns",
        "Advanced Scans",
        "Strategies",
        "Stock AI",
        "Momentum",
        "Sectors",
        "Fundamentals",
        "News",
        "Stocks",
    ]:
        click(name)
        page.wait_for_timeout(750)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), name
    assert not errors, errors
    browser.close()
    print("Preloaded browser passed")
