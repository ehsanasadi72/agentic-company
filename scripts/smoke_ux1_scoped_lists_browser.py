"""Check that scoped lists hide prior records when a later read fails."""

import argparse
import hashlib
import json
from pathlib import Path

from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str, output: Path | None = None) -> None:
    scenarios = (
        ("projects", "projects?*", {"items": [{"id": "p-fixture", "name": "Private project fixture", "description": "Fixture", "status": "active"}], "next_cursor": None}, "Private project fixture", "Refresh", None),
        ("goals", "goals?*", {"items": [{"id": "g-fixture", "title": "Private goal fixture", "metric_name": "Rate", "baseline_value": "2.50", "target_value": "1.25", "metric_unit": "%", "status": "active", "horizon_on": "2027-01-01"}], "next_cursor": None}, "Private goal fixture", "Refresh", None),
        ("knowledge", "knowledge/sources", {"items": [{"id": "k-fixture", "title": "Private source fixture", "current_revision": 1, "visibility": "private"}], "next_cursor": None}, "Private source fixture", "Refresh", None),
        ("knowledge", "memory", {"items": [{"id": "m-fixture", "kind": "fact", "current_revision": 1, "expired": False, "visibility": "private"}], "next_cursor": None}, "fact · v1 · private", "Refresh", "Memory"),
    )
    screenshots = []
    if output is not None:
        output.mkdir(parents=True, exist_ok=False)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            for tab, path, payload, label, refresh_label, section in scenarios:
                page = browser.new_page(viewport={"width": 390, "height": 844})
                writes, errors, calls = [], [], [0]
                unavailable = [False]
                page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
                page.on("pageerror", lambda error: errors.append(str(error)))

                def list_response(route):
                    calls[0] += 1
                    if not unavailable[0]:
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))
                    else:
                        route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')

                page.route(f"**/api/workspaces/{workspace_id}/{path}", list_response)
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/{tab}", wait_until="networkidle")
                if section:
                    page.get_by_role("button", name=section, exact=True).click()
                page.get_by_text(label, exact=False).first.wait_for()
                scope = page.locator(".memory-panel" if section else ".knowledge-panel" if tab == "knowledge" else ".projects-panel" if tab == "projects" else ".goals-panel")
                unavailable[0] = True
                scope.get_by_role("button", name=refresh_label, exact=True).first.click()
                scope.get_by_role("alert").first.wait_for()
                assert scope.get_by_text(label, exact=False).count() == 0, (tab, section)
                assert calls[0] >= 2 and not writes and not errors
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                if output is not None:
                    file = output / f"{section.lower() if section else tab}-unavailable.png"
                    content = page.screenshot(path=str(file), animations="disabled")
                    screenshots.append({"file": file.name, "sha256": hashlib.sha256(content).hexdigest(),
                                        "width": 390, "height": 844})
                page.close()
            result = {"scoped_list_error_states": 4, "stale_records_visible": 0, "writes": 0, "pageerrors": 0}
            if output is not None:
                report = {**result, "browser_version": browser.version, "screenshots": screenshots}
                (output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
            print(json.dumps(result))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    parser.add_argument("--output", type=Path, help="Record the synthetic failure states in a new directory")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome, args.output)
