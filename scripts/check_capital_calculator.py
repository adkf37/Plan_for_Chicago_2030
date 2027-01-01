"""Optional desktop/mobile Chromium check. Requires Playwright and Chromium."""

import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from src.config import PROJECT_ROOT, SITE_DIR
from src.rail_deck_economics import evaluate, load_project


def check_financing(page):
    page.locator('a[href="rail-deck.html"]').click()
    page.wait_for_url("**/rail-deck.html", wait_until="load")
    page.locator("#noi_per_sf").wait_for()
    assert "$897.7M" in page.locator("#npv").inner_text()
    assert "$226.2M" in page.locator("#fiscal").inner_text()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.evaluate("document.querySelectorAll('aside details').forEach(d=>d.open=true)")
    page.fill("#annual_tif", "100")
    assert (
        page.locator("#warning").is_visible()
        and page.locator("#download").is_disabled()
    )
    page.fill("#annual_tif", "25")
    page.fill("#noi_per_sf", "31")
    page.fill("#minutes_saved", "-4")
    page.fill("#social_rate", "0")
    page.fill("#development_surplus_override", "0")
    with TemporaryDirectory() as folder, page.expect_download() as download:
        page.locator("#download").click()
        export = Path(folder) / "rail-deck.json"
        download.value.save_as(export)
        py = evaluate(load_project(export))
        js = page.evaluate("calculate(inputs())")
        for name, ledger, field in [
            ("social", "social", "npv"),
            ("combined", "fiscal", "combined_npv"),
            ("land", "developer", "residual_land_value"),
            ("gap", "funding", "gap_after_tif"),
        ]:
            assert math.isclose(js[name], py[ledger][field], abs_tol=1e-6)
    page.locator("#reset").click()
    assert "$897.7M" in page.locator("#npv").inner_text()


def compare_export(page):
    with TemporaryDirectory() as folder, page.expect_download() as download:
        page.locator("#download").click()
        export = Path(folder) / "scenario.json"
        download.value.save_as(export)
        saved = json.loads(export.read_bytes())
        replay = json.loads(
            subprocess.check_output(
                [
                    sys.executable,
                    "-m",
                    "src.capital_investment",
                    "--scenario",
                    str(export),
                ],
                cwd=PROJECT_ROOT,
            )
        )
        assert replay["count"] == saved["count"]
        for key in ("manual", "best_build", "choice"):
            for name, value in saved[key].items():
                assert math.isclose(replay[key][name], value, abs_tol=1e-6)
        for site, bids in saved["near_south_bids"].items():
            for level, value in bids.items():
                assert math.isclose(
                    replay["near_south_bids"][site][level], value, abs_tol=1e-6
                )


def check(browser, width):
    page = browser.new_page(viewport={"width": width, "height": 900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(5000)
    page.goto((SITE_DIR / "investment.html").as_uri())
    assert "No build" in page.locator("#choice").inner_text()
    assert page.locator("#bids tr").count() == 4
    original = page.locator("#npv").inner_text()
    line = page.locator("#chart polyline").first
    points = line.get_attribute("points")
    page.select_option("#market", "Loop")
    assert line.get_attribute("points") != points
    page.locator("#apply").click()
    assert page.input_value("#acres") == "5"
    page.evaluate(
        "document.querySelectorAll('aside details').forEach(d => d.open = true)"
    )
    page.locator("#value").press("End")
    assert "No build" not in page.locator("#choice").inner_text()
    page.locator("#apply").click()
    assert page.locator("#npv").inner_text() in page.locator("#choice").inner_text()
    compare_export(page)
    page.locator("#budget").press("Home")
    assert page.locator("#apply").is_hidden()
    assert page.locator("#warning").is_visible()
    page.locator("#reset").click()
    assert page.locator("#npv").inner_text() == original
    page.locator("#markets button").last.click()
    assert page.input_value("#market") == "Near North Side"
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    check_financing(page)
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (1280, 390, 320):
            check(browser, width)
            print(f"Passed at {width}px")
        browser.close()
