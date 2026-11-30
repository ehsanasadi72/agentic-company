"""Read-only UX1 preview journey against a named Local test workspace."""

import argparse
import json
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        results = []
        try:
            for width, height in ((1440, 900), (390, 844)):
                page = browser.new_page(viewport={"width": width, "height": height})
                errors: list[str] = []
                writes: list[str] = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("request", lambda request: writes.append(request.method) if request.method not in ("GET", "HEAD", "OPTIONS") else None)
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/overview", wait_until="networkidle")
                assert page.evaluate("document.documentElement.classList.contains('agentic-company-ui')"), "Agentic Company UI styles are not active"
                assert page.evaluate("document.activeElement.tagName") == "BODY", "Initial load moved focus unexpectedly"
                page.get_by_role("button", name="Map", exact=True).click()
                page.locator(".ux-graph").wait_for()
                nodes = page.locator(".react-flow__node").count()
                assert nodes > 0, "Test workspace has no configured organization nodes"
                page.get_by_role("button", name="Collaboration", exact=True).click()
                page.get_by_role("button", name="List", exact=True).click()
                page.locator(".ux-map-agents button").first.click()
                assert "Configured relationships" in page.locator(".ux-map-inspector").inner_text()
                if width == 390:
                    page.get_by_role("dialog", name="Selected Agent details").wait_for()
                    page.keyboard.press("Escape")
                    page.get_by_role("dialog", name="Selected Agent details").wait_for(state="hidden")
                    assert page.evaluate("document.activeElement === document.querySelector('.ux-map-agents button')")
                    page.locator(".ux-map-agents button").first.click()
                agent_link = page.get_by_role("link", name="Open Agent profile")
                agent_path = agent_link.get_attribute("href")
                agent_link.click()
                page.wait_for_url(f"**{agent_path}")
                page.locator(".ux-agent-profile h2").wait_for()
                page.reload(wait_until="networkidle")
                assert page.locator(".ux-agent-profile h2").count() == 1
                page.go_back(wait_until="networkidle")
                assert urlparse(page.url).path.endswith("/overview")
                if width == 390:
                    page.get_by_role("dialog", name="Selected Agent details").wait_for()
                    page.get_by_role("button", name="Close details").click()
                    more = page.get_by_role("button", name="Open workspace navigation")
                    more.click()
                    page.keyboard.press("Escape")
                    page.wait_for_timeout(100)
                    assert more.get_attribute("aria-expanded") == "false"
                    assert page.evaluate("document.activeElement.getAttribute('aria-label')") == "Open workspace navigation"
                draft = "Fixture draft for UX1 preview; do not send."
                page.get_by_role("textbox", name="What would you like to work on?").fill(draft)
                page.get_by_role("button", name="Open Chat").click()
                page.wait_for_url("**/conversations")
                page.wait_for_load_state("networkidle")
                assert page.evaluate("document.activeElement.tagName") == "H1", "Route change did not focus the page heading"
                page.wait_for_function(
                    "draft => document.querySelector('#conversation-message-input')?.value === draft || document.body.innerText.includes('Your message draft is ready')",
                    arg=draft,
                )
                composer = page.get_by_role("textbox", name="Your message")
                if composer.count():
                    assert composer.input_value() == draft
                else:
                    assert page.get_by_text("Your message draft is ready").count() == 1
                overflow = page.evaluate("document.documentElement.scrollWidth > innerWidth")
                assert not overflow and not errors and not writes, {"overflow": overflow, "errors": errors, "writes": writes}
                results.append({"width": width, "nodes": nodes, "draft_preserved": True, "writes": 0, "pageerrors": 0, "overflow": False})
                page.close()
            partial = browser.new_page(viewport={"width": 390, "height": 844})
            partial.route("**/api/workspaces/*/reviews*", lambda route: route.fulfill(status=503, content_type="application/json", body='{"detail":"Fixture unavailable"}'))
            partial.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/overview", wait_until="networkidle")
            partial.locator('.overview-activity > summary').click()
            assert partial.locator(".ux-dashboard-attention").get_by_text("Review status is unavailable", exact=True).count() == 1
            assert partial.get_by_role("button", name="List", exact=True).count() == 1
            results.append({"scenario": "review read unavailable", "map_remains": True})
            partial.close()
        finally:
            browser.close()
        print(json.dumps(results, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True, help="Explicit disposable or seeded Local workspace with Agent profiles")
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
