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
        if (
            name in ("Data center", "Local AI", "Journal", "System")
            and not page.get_by_role("button", name=name, exact=True).count()
        ):
            page.get_by_role("button", name="Settings", exact=True).first.click()
        page.get_by_role("button", name=name, exact=True).first.click()

    page.goto("http://127.0.0.1:3000")
    page.set_default_timeout(45000)
    expect(page.get_by_text("DATA UNAVAILABLE", exact=True)).to_be_visible()
    expect(page.locator("h1")).to_have_text("Stocks")
    click("Today’s news")
    expect(page.get_by_text("NO VERIFIED NEWS TODAY.", exact=True)).to_be_visible()
    expect(page.get_by_text("Verified archive · 0", exact=True)).to_be_visible()
    if os.getenv("CHECK_RELEASES"):
        page.get_by_label("Publisher", exact=True).select_option("BSE")
        with page.expect_response(lambda r: "news?source=BSE" in r.url) as received:
            click("Fetch releases")
        assert received.value.ok
        expect(page.get_by_role("status")).to_contain_text("BSE checked")
        page.wait_for_function(
            """() => Array.from(document.querySelectorAll('tr')).some(r=>r.textContent.includes('BSE')&&r.textContent.includes("Retrieved"))"""
        )
        page.set_viewport_size({"width": 360, "height": 800})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        articles = page.locator("article.evidence:visible")
        print("Publications visible today", articles.count())
        for article in articles.all():
            assert "PRIMARY SOURCE CONFIRMED" in article.inner_text()
            assert (
                article.locator("a")
                .first.get_attribute("href")
                .startswith("https://www.bseindia.com/")
            )
        if os.getenv("SHOT"):
            page.screenshot(path="/tmp/news-mobile.png", full_page=True)
        page.set_viewport_size({"width": 1350, "height": 900})
        if os.getenv("CHECK_ISSUER"):
            report = articles.filter(has_text="Research this stock").first
            link = report.locator("a").first.get_attribute("href")
            isin = report.locator(".row small").first.inner_text().split(" · ")[-1]
            report.get_by_role("button", name="Research this stock").click()
            expect(page.locator(".plot")).to_be_visible(timeout=55000)
            expect(page.locator(".identity")).to_contain_text("BSE")
            expect(page.locator(".identity")).to_contain_text(isin)
            click("Company & news")
            expect(
                page.locator(".research article.evidence:visible").first
            ).to_be_visible()
            assert link in page.locator(
                ".research article.evidence:visible a"
            ).evaluate_all("nodes=>nodes.map(n=>n.getAttribute('href'))")
            assert not errors, errors
            b.close()
            print(
                "Official release to issuer history, chart and company evidence passed"
            )
            raise SystemExit(0)
    click("Data center")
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
    expect(page.locator("h1")).to_have_text("Stocks")
    expect(page.locator(".plot")).to_have_attribute("data-levels", "8")
    expect(page.locator(".plot")).to_have_attribute("data-in-bounds", "true")
    page.locator(".plot").hover()
    page.mouse.wheel(0, -200)
    page.wait_for_timeout(150)
    expect(page.locator(".plot")).to_have_attribute("data-aligned", "true")
    expect(page.locator("output")).not_to_be_empty()
    click("Swing zones")
    expect(page.locator(".plot")).not_to_have_attribute("data-segments", "0")
    expect(page.get_by_role("columnheader", name="Wick range")).to_be_visible()
    click("Swing zones")
    expect(page.locator(".plot")).to_have_attribute("data-segments", "0")
    click("Levels")
    expect(page.locator(".plot")).to_have_attribute("data-levels", "0")
    click("Levels")
    click("Full screen chart")
    page.wait_for_function("document.fullscreenElement !== null")
    click("Full screen chart")
    click("Live")
    expect(page.get_by_text("No current verified quote", exact=False)).to_be_visible()
    expect(page.locator(".quote, .plot, .research")).to_have_count(0)
    page.context.set_offline(True)
    expect(page.locator(".sub")).to_contain_text("Unavailable")
    page.context.set_offline(False)
    click("Session history")
    expect(page.locator(".source").first).to_contain_text("HISTORICAL CLOSE")
    click("Trade levels")
    expect(page.locator(".levels div")).to_have_count(8)
    click("Outlook")
    expect(page.get_by_text("Forward record", exact=False)).to_be_visible()
    expect(page.get_by_text("Next session close", exact=False)).to_be_visible()
    click("Validation")
    click("Company & news")
    expect(page.locator(".research h3").filter(has_text="Today’s News")).to_be_visible()
    click("5m")
    click("Replay candles")
    click("Next candle")
    expect(page.locator(".replay-paper")).to_be_visible()
    expect(page.locator(".research")).to_have_count(0)
    click("Finish replay")
    click("1D")
    click("Advanced Scans")
    expect(page.get_by_text("800 tested configurations", exact=False)).to_be_visible()
    page.get_by_label("Scan formula").fill("close > 0 AND NOT (volume < 0)")
    click("Run scan")
    expect(page.get_by_text("1 matches · 1 covered")).to_be_visible()
    with page.expect_download() as download:
        click("Export private CSV")
    assert download.value.suggested_filename.startswith("private-scan-")
    page.get_by_label("Scan name").fill("Covered instruments")
    click("Save scan")
    expect(page.get_by_text("Saved on this computer")).to_be_visible()
    click("Run scan")
    expect(page.get_by_text("1 matches · 1 covered")).to_be_visible()
    with page.expect_response(lambda r: "scans/archive/" in r.url) as recorded:
        click("Inspect recorded run")
    assert recorded.value.ok
    page.get_by_text("Evidence for run #", exact=False).click()
    expect(page.get_by_text("Frozen input digest", exact=False)).to_be_visible()
    click("Chart Patterns")
    expect(page.get_by_text("25 detectors", exact=False)).to_be_visible()
    expect(page.locator(".plot")).to_have_attribute("data-levels", "2")
    expect(page.locator(".plot")).to_have_attribute("data-aligned", "true")
    page.locator(".occurrences button").nth(1).click()
    expect(page.locator(".occurrences button").nth(1)).to_have_attribute(
        "aria-pressed", "true"
    )
    click("Stock AI")
    click("മലയാളം")
    expect(page.get_by_text("പുതിയ പ്രവേശനം")).to_be_visible()
    click("Momentum")
    page.get_by_label("Lookback").select_option("63")
    expect(page.get_by_text("Score breakdown", exact=False)).to_be_visible()
    click("Fundamentals")
    expect(page.get_by_text("Annual quality", exact=True)).to_be_visible()
    click("Strategies")
    click("Compare strategies")
    expect(page.get_by_text("Trial #", exact=False)).to_be_visible()
    click("Opportunities")
    click("Watchlist")
    expect(page.locator("tr").filter(has_text="RELIANCE")).to_be_visible()
    click("Paper Trades")
    click("Replay")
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
    assert page.locator("nav button").evaluate_all(
        "buttons=>buttons.every(b=>b.scrollWidth<=b.clientWidth+2)"
    )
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
        "Replay",
        "Stocks",
        "Opportunities",
        "Watchlist",
        "Paper Trades",
        "News",
        "Stock AI",
        "Advanced Scans",
        "Chart Patterns",
        "Momentum",
        "Fundamentals",
        "Sectors",
        "Industries",
        "Strategies",
    ]:
        click(tab)
        expect(page.locator("h1")).to_have_text(tab)
        page.wait_for_timeout(400)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), tab
    assert not errors, errors
    b.close()
    print("Browser passed")
