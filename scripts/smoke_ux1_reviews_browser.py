"""Read-only Review inbox error/permission regression with synthetic GET responses."""

import argparse
import json
from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            calls = [0]
            unavailable = [False]

            def reviews(route):
                calls[0] += 1
                if not unavailable[0]:
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({
                        "items": [{"kind": "mission", "mission_id": "00000000-0000-4000-8000-000000000903",
                                   "task_id": None, "title": "Old fixture review", "state": "proposed"}],
                        "total": 1, "offset": 0, "truncated": False, "release_ready": False}))
                else:
                    route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')

            pattern = f"**/api/workspaces/{workspace_id}/reviews*"
            page.route(pattern, reviews)
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/reviews", wait_until="networkidle")
            page.get_by_text("Old fixture review").wait_for()
            unavailable[0] = True
            page.get_by_role("button", name="Refresh reviews").click()
            page.get_by_role("alert").get_by_text("Could not load this section.").wait_for()
            assert page.get_by_text("Old fixture review").count() == 0
            page.unroute(pattern, reviews)
            page.route(pattern, lambda route: route.fulfill(status=403, content_type="application/json", body='{"detail":"Forbidden"}'))
            page.get_by_role("button", name="Refresh reviews").click()
            page.get_by_text("This section is unavailable for your access.").wait_for()
            assert page.get_by_text("Old fixture review").count() == 0
            assert page.get_by_role("button", name="Try again").count() == 0
            assert not writes and not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(json.dumps({"old_review_hidden_on_error": True, "forbidden": "pass",
                              "writes": 0, "pageerrors": 0, "overflow": False}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
