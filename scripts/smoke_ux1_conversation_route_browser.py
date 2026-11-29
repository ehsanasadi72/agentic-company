"""Direct private Conversation URL fixture, including a record beyond the list's first page."""

import argparse
import json
from playwright.sync_api import sync_playwright


TARGET = "00000000-0000-4000-8000-000000000771"
OTHER = "00000000-0000-4000-8000-000000000772"


def run(base_url: str, workspace_id: str, chrome: str):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            for allowed in (True, False):
                page = browser.new_page(viewport={"width": 390, "height": 844})
                writes, errors, list_reads, detail_reads = [], [], [], []
                page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
                page.on("pageerror", lambda error: errors.append(str(error)))
                prefix = f"**/api/workspaces/{workspace_id}/conversations"
                target = {"id": TARGET if allowed else OTHER, "workspace_id": workspace_id,
                          "title": "Old private thread", "agent_id": None, "visibility": "private",
                          "response_available": False, "created_at": "2026-01-01T00:00:00Z"}

                def list_threads(route):
                    list_reads.append(route.request.url)
                    route.fulfill(status=200, content_type="application/json", body=json.dumps({
                        "items": [{**target, "id": OTHER, "title": "First page thread"}],
                        "next_cursor": OTHER}))

                def detail(route):
                    detail_reads.append(route.request.url)
                    if allowed:
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(target))
                    else:
                        route.fulfill(status=404, content_type="application/json", body='{"detail":"Not found"}')

                page.route(prefix, list_threads)
                page.route(prefix + f"/{TARGET}", detail)
                page.route(prefix + f"/{TARGET}/messages*", lambda route: route.fulfill(status=200, content_type="application/json", body='{"items":[],"next_cursor":null}'))
                page.route(prefix + f"/{TARGET}/turns*", lambda route: route.fulfill(status=200, content_type="application/json", body='{"items":[],"next_cursor":null}'))
                page.route(f"**/api/workspaces/{workspace_id}/organization/agents", lambda route: route.fulfill(status=200, content_type="application/json", body="[]"))
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/conversations/{TARGET}", wait_until="networkidle")
                if allowed:
                    assert "Old private thread" in page.locator(".conversation-thread-header").inner_text()
                    assert page.locator(".conversation-list li").count() == 2
                    page.reload(wait_until="networkidle")
                    assert "Old private thread" in page.locator(".conversation-thread-header").inner_text()
                else:
                    assert page.get_by_text("Conversation unavailable", exact=True).count() == 1
                    assert "Old private thread" not in page.locator(".conversations-panel").inner_text()
                assert detail_reads and len(list_reads) <= 4 and not writes and not errors
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                page.close()
            print(json.dumps({"old_direct_url": "pass", "unavailable_scope": "pass",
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
