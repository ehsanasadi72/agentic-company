"""Revoked citation fixture clears an already open private source before reuse."""

import argparse
import json

from playwright.sync_api import sync_playwright


SOURCE = "00000000-0000-4000-8000-000000000795"


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            root = f"**/api/workspaces/{workspace_id}/knowledge"
            item = {"id": SOURCE, "workspace_id": workspace_id, "title": "Product guide", "format": "text",
                    "visibility": "private", "current_revision": 1, "content_revision": 1, "content": "Private old content",
                    "version": 1, "owner_is_current_user": False, "artifact_id": None, "parser_version": None}
            page.route(root + "/sources", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({"items": [item], "next_cursor": None})))
            page.route(root + f"/sources/{SOURCE}", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps(item)))
            hit = {"source_id": SOURCE, "source_title": "Product guide", "revision": 1,
                   "quote": "Private old content", "snippet": "Private old content", "content_sha256": "a" * 64,
                   "start": 0, "end": 19}
            page.route(root + "/search?*", lambda route: route.fulfill(status=200, content_type="application/json", body=json.dumps({"items": [hit]})))
            page.route(root + "/citations/verify", lambda route: route.fulfill(status=410, content_type="application/json", body='{"detail":"Citation revoked"}'))
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/knowledge", wait_until="networkidle")
            page.get_by_role("button", name="Product guide · v1 · private").click()
            page.get_by_text("Private old content").wait_for()
            page.get_by_label("Search knowledge").fill("product")
            page.get_by_role("button", name="Search", exact=True).click()
            page.get_by_role("button", name="Product guide · revision 1").click()
            page.get_by_text("This source or quote changed.", exact=False).wait_for()
            assert page.locator(".knowledge-source-text").count() == 0
            assert len(writes) == 1 and writes[0].endswith("/citations/verify") and not errors
            item["format"] = "markdown"
            item["content"] = "# Product Guide\n\n[Unsafe](javascript:alert(1)) [Safe](https://example.com/path)\n\n![pixel](https://tracker.invalid/x.png)\n<script>alert(1)</script>"
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/knowledge", wait_until="networkidle")
            page.get_by_role("button", name="Product guide · v1 · private").click()
            markdown = page.locator(".knowledge-source-text.safe-markdown")
            markdown.get_by_role("heading", name="Product Guide").wait_for()
            assert markdown.locator("script,img").count() == 0
            assert markdown.get_by_role("link", name="Safe").get_attribute("href") == "https://example.com/path"
            assert markdown.get_by_role("link", name="Unsafe").count() == 0
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(json.dumps({"revoked_citation": "pass", "safe_markdown": "pass", "stale_private_source_visible": False,
                              "verify_requests": 1, "model_requests": 0, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
