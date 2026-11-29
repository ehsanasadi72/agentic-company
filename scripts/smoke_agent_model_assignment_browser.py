"""Verify model assignment against the disposable Agent Configuration fixture."""

import argparse
import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def run(state: dict, port: int, chrome: str) -> None:
    origin = f"http://127.0.0.1:{port}"
    workspace = state["workspace"]
    agent = state["qa"]
    model = state["model"]
    connection = state["connection"]
    url = f"{origin}/workspaces/{workspace}/team/agents/{agent}"
    api = f"{origin}/api/workspaces/{workspace}"
    binding = f"{api}/model-connections/agent-bindings/{agent}"

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        for width in (320, 390, 1440):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.set_default_timeout(8000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            assert page.goto(url, wait_until="networkidle").ok
            page.get_by_role("heading", name="Catalog QA", exact=True).wait_for()
            page.get_by_role("button", name="Configuration", exact=True).click()
            before = page.request.get(binding).json()
            assert before["model_profile_id"] is None

            observed_writes = []

            def restrict(route):
                if route.request.method == "GET":
                    route.continue_()
                elif route.request.method == "PUT" and route.request.url == binding:
                    observed_writes.append(route.request.post_data_json)
                    route.continue_()
                else:
                    route.abort()
                    raise AssertionError(f"Unexpected write {route.request.method}")

            page.route("**/api/**", restrict)

            def choose_model():
                page.get_by_role("button", name="Change model", exact=True).click()
                page.get_by_label("Provider connection").select_option(connection)
                page.get_by_label("Model profile").select_option(model)
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            choose_model()
            page.get_by_role("button", name="Cancel", exact=True).click()
            assert not observed_writes
            choose_model()
            page.get_by_role("button", name="Save model", exact=True).click()
            expect(page.get_by_text("cx/example-model", exact=True)).to_be_visible()
            assert observed_writes == [{"expected_version": before["version"], "model_id": model,
                                        "expected_model_version": 1, "expected_connection_version": 1}]

            page.get_by_role("button", name="Change model", exact=True).click()
            expected = page.request.get(binding).json()
            assert expected["model_profile_id"] == model
            # Simulate a concurrent administrator saving while the form remains open.
            assert page.request.put(binding, data={"expected_version": expected["version"], "model_id": None}).ok
            page.get_by_role("button", name="Remove model", exact=True).click()
            expect(page.get_by_role("alert").filter(has_text="Refresh configuration to check")).to_be_visible()
            expect(page.get_by_role("button", name="Remove model", exact=True)).to_be_disabled()
            assert observed_writes[-1] == {"expected_version": expected["version"], "model_id": None}
            page.get_by_role("button", name="Refresh configuration", exact=True).click()
            expect(page.get_by_text("No model is assigned.", exact=True)).to_have_count(2)

            choose_model()
            page.get_by_role("button", name="Save model", exact=True).click()
            expect(page.get_by_text("cx/example-model", exact=True)).to_be_visible()
            page.get_by_role("button", name="Change model", exact=True).click()
            page.get_by_role("button", name="Remove model", exact=True).click()
            expect(page.get_by_text("No model is assigned.", exact=True)).to_have_count(2)
            assert len(observed_writes) == 4 and not errors
            page.close()

        page = browser.new_page(viewport={"width": 390, "height": 900})
        privileged_reads = []
        page.on("request", lambda request: privileged_reads.append(request.url)
                if request.url.startswith(f"{api}/model-connections") else None)
        page.route(f"{api}/capabilities", lambda route: route.fulfill(json={
            "mode": "oidc", "role": "viewer", "edit": False, "review": False, "manage": False, "operations": [],
        }))
        assert page.goto(url, wait_until="networkidle").ok
        page.get_by_role("button", name="Configuration", exact=True).click()
        expect(page.get_by_text("An administrator can check model readiness.", exact=True)).to_have_count(2)
        expect(page.get_by_role("button", name="Change model", exact=True)).to_have_count(0)
        assert not privileged_reads
        browser.close()

    print("Agent model assignment passed at 320, 390 and 1440 px, including conflict and viewer access.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture_state", type=Path)
    parser.add_argument("--port", type=int, default=5186)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome-stable")
    args = parser.parse_args()
    run(json.loads(args.fixture_state.read_text()), args.port, args.chrome)
