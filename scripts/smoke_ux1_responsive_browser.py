"""Read-only responsive sweep of all main workspace sections."""

import argparse
import json

from playwright.sync_api import sync_playwright


SECTIONS = ("overview", "assistant", "conversations", "tasks", "missions", "projects",
            "goals", "team", "knowledge", "reviews", "settings")
# A 1280 px browser at 200% zoom exposes roughly 640 CSS px to responsive layout.
VIEWPORTS = ((320, 700), (390, 844), (640, 450), (768, 900), (1280, 900), (1440, 900))


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        results = []
        try:
            for width, height in VIEWPORTS:
                page = browser.new_page(viewport={"width": width, "height": height})
                errors, writes = [], []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("request", lambda request: writes.append(request.url)
                        if request.method not in ("GET", "HEAD", "OPTIONS") else None)
                for section in SECTIONS:
                    page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/{section}", wait_until="networkidle")
                    page.locator(".workspace-page-header h1, .workspace-header h1").wait_for()
                    width_check = page.evaluate("""() => ({document: document.documentElement.scrollWidth,
                        viewport: innerWidth, heading: !!document.querySelector('.workspace-page-header h1, .workspace-header h1'),
                        navigation: [...document.querySelectorAll('nav[aria-label]')].some(node => node.getBoundingClientRect().width > 0)})""")
                    assert width_check["document"] <= width_check["viewport"] + 1, (width, section, width_check)
                    assert width_check["heading"] and width_check["navigation"], (width, section, width_check)
                    if section == "overview":
                        activity = page.locator('.overview-activity > summary')
                        activity.click()
                        assert activity.evaluate('(summary) => summary.parentElement.open'), width
                        rails_fit = page.evaluate("""() => {
                            const rail = document.querySelector('.overview-rail');
                            const content = document.querySelector('.overview-console').getBoundingClientRect();
                            const bounds = rail.getBoundingClientRect();
                            const panelsFit = Array.from(rail.querySelectorAll('.ux-panel')).every(panel => {
                                const rect = panel.getBoundingClientRect();
                                return rect.left >= bounds.left && rect.right <= bounds.right + 1;
                            });
                            return panelsFit && (innerWidth >= 1080 ? bounds.right <= content.left : bounds.top >= content.bottom);
                        }""")
                        assert rails_fit, (width, 'Overview activity overlaps the main content')
                        assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 1'), width
                assert not errors and not writes, (width, errors, writes)
                results.append({"css_width": width, "sections": len(SECTIONS), "overflow": 0,
                                "writes": 0, "pageerrors": 0})
                page.close()
        finally:
            browser.close()
        print(json.dumps(results))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True, help="Explicit Local test workspace")
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
