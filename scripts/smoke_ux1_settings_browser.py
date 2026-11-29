"""Settings distinguish saved, disabled, unverified and unknown model outcomes."""

import argparse
import json

from playwright.sync_api import sync_playwright


def reply(route, body):
    route.fulfill(status=200, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            writes, errors = [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            root = f"**/api/workspaces/{workspace_id}"
            page.route(root + "/capabilities", lambda route: reply(route, {"mode": "local", "role": "operator", "edit": True, "review": True, "manage": True, "operations": []}))
            connection = lambda cid, enabled, credential: {"id": cid, "workspace_id": workspace_id,
                "name": "Provider " + cid, "provider_kind": "openai_compatible", "transport": "openai_chat",
                "base_url": "https://example.invalid/v1", "enabled": enabled, "version": 1,
                "credential_saved": credential, "connectivity": "not_checked", "execution_available": False}
            page.route(root + "/model-connections", lambda route: reply(route, [connection("one", True, True), connection("two", False, False)]))
            model = {"id": "model-one", "workspace_id": workspace_id, "connection_id": "one", "name": "Saved model",
                     "model_id": "example/model", "reasoning_effort": "medium", "timeout_seconds": 60,
                     "enabled": True, "version": 1, "connection_enabled": True, "connection_version": 1,
                     "availability": "not_checked", "execution_available": False}
            page.route(root + "/model-connections/one/models", lambda route: reply(route, {"items": [model], "next_cursor": None}))
            page.route(root + "/model-connections/one/models/model-one/pricing", lambda route: reply(route, {
                "configured": False, "revision": 0, "input_microusd_per_million": None,
                "output_microusd_per_million": None, "currency": "USD", "source": "administrator_declared",
                "verified": False, "estimation_available": False}))
            page.route(root + "/model-connections/budget-policy/current", lambda route: reply(route, {
                "configured": False, "currency": "USD", "period": "fixed", "limit_microusd": None,
                "reserved_microusd": 250000, "spent_microusd": 0, "version": 1, "enforcement_available": False}))
            page.route(root + "/model-runs/unknown", lambda route: reply(route, {"items": [{
                "run_id": "unknown-run", "run_version": 1, "created_at": "2026-01-01T00:00:00Z",
                "reservation_state": "reserved", "reserved_microusd": 250000,
                "charge_source": None, "first_usage_recorded": False}], "next_cursor": None}))
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/settings", wait_until="networkidle")
            page.get_by_text("2 saved connections", exact=False).wait_for()
            assert page.locator(".model-readiness dd").get_by_text("Missing", exact=True).count() == 1
            assert page.locator(".model-readiness dd").get_by_text("Not checked", exact=True).count() == 2
            assert page.locator(".model-readiness dd").get_by_text("Saved", exact=True).count() == 1
            assert page.locator(".model-readiness dd").get_by_text("Unavailable", exact=True).count() == 0
            page.get_by_text("Models for this connection").first.click()
            page.get_by_text("Saved model", exact=True).wait_for()
            assert page.get_by_text("not checked · execution unavailable", exact=False).count() >= 1
            page.get_by_text("Configure token pricing").click()
            page.get_by_text("No pricing configured.").wait_for()
            page.get_by_role("link", name="Workspace model budget").click()
            page.get_by_text("No budget configured.").wait_for()
            page.get_by_text("unknown-run").wait_for()
            assert "No unknown requests found" not in page.locator(".model-connections").inner_text()
            assert not writes and not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth"), (writes, errors)
            print(json.dumps({"settings_readiness": "pass", "missing_price": "pass", "unknown_usage": "pass",
                              "writes": 0, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
