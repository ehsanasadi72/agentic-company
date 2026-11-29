"""Chromium fixture for explicit unknown reservation closure in the Local UI.

The Workspace and UI are real; the unknown Run and POST result are intercepted.
No model request or budget mutation reaches the Local API.
"""

import asyncio
import os
from pathlib import Path
from uuid import UUID

from playwright.async_api import async_playwright, expect


WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5173").rstrip("/")
RUN_ID = "11111111-1111-4111-8111-111111111111"


async def main() -> None:
    async with async_playwright() as playwright:
        launch = {"headless": True, "args": ["--no-sandbox"]}
        if os.environ.get("AGENTIC_COMPANY_CHROMIUM_PATH"):
            launch["executable_path"] = os.environ["AGENTIC_COMPANY_CHROMIUM_PATH"]
        browser = await playwright.chromium.launch(**launch)
        context = await browser.new_context(viewport={"width": 1360, "height": 900})
        response = await context.request.get(WEB + "/api/workspaces")
        assert response.ok, "Local Workspace API is unavailable"
        workspaces = await response.json()
        assert workspaces, "A real Local Workspace is required"
        wid = workspaces[0]["id"]
        budget_path = f"/api/workspaces/{wid}/model-connections/budget-policy/current"
        unknown_path = f"/api/workspaces/{wid}/model-runs/unknown"
        close_path = f"/api/workspaces/{wid}/model-runs/{RUN_ID}/close-unknown"
        closed = False
        posts = []
        unexpected_mutations = []
        page_errors = []

        async def route_api(route):
            nonlocal closed
            request = route.request
            path = request.url.split("?", 1)[0].removeprefix(WEB)
            if request.method == "GET" and path == budget_path:
                await route.fulfill(json={
                    "configured": True, "currency": "USD", "period": "fixed",
                    "limit_microusd": 100_000_000,
                    "reserved_microusd": 0 if closed else 4_000_000,
                    "spent_microusd": 4_000_000 if closed else 0,
                    "version": 2 if closed else 1, "enforcement_available": True,
                })
                return
            if request.method == "GET" and path == unknown_path:
                await route.fulfill(json={"items": [{
                    "run_id": RUN_ID, "run_version": 4 if closed else 3,
                    "created_at": "2026-11-16T09:00:00Z",
                    "reservation_state": "settled" if closed else "reserved",
                    "reserved_microusd": 4_000_000,
                    "charge_source": "conservative_declared_max" if closed else None,
                    "first_usage_recorded": True,
                    "model": {"provider_kind": "nine_router", "model_id": "cx/example-model"},
                    "model_calls": [
                        {"sequence": 1, "state": "recorded", "started_at": "2026-11-16T09:00:01Z",
                         "finished_at": "2026-11-16T09:00:04Z", "input_tokens": 120, "output_tokens": 20},
                        {"sequence": 2, "state": "unknown", "started_at": "2026-11-16T09:00:05Z",
                         "finished_at": None, "input_tokens": None, "output_tokens": None},
                    ],
                }], "next_cursor": None})
                return
            if request.method == "POST" and path == close_path:
                body = request.post_data_json
                assert not closed and body["expected_run_version"] == 3
                assert body["confirm_charge_full_reservation"] is True
                assert UUID(body["request_id"]).version == 4
                posts.append(body)
                closed = True
                await route.fulfill(json={"run_id": RUN_ID, "state": "unknown",
                    "reservation_state": "settled", "charged_microusd": 4_000_000,
                    "source": "conservative_declared_max", "version": 4,
                    "created_at": "2026-11-16T09:01:00Z"})
                return
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                unexpected_mutations.append(request.url)
                await route.abort()
                return
            await route.continue_()

        await context.route("**/api/**", route_api)
        for width, height, name in ((1360, 900, "desktop"), (390, 844, "mobile")):
            if name == "mobile":
                closed = False
            before_posts = len(posts)
            page = await context.new_page()
            await page.set_viewport_size({"width": width, "height": height})
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            await page.goto(f"{WEB}/workspaces/{wid}/settings", wait_until="networkidle")
            await page.get_by_text("Budget and unresolved model requests", exact=True).click()
            budget = page.get_by_role("region", name="Model budget")
            unknown = page.get_by_role("region", name="Unknown model reservations")
            button = unknown.get_by_role("button", name="Close reservation")
            await expect(budget).to_contain_text("Reserved $4")
            await expect(button).to_be_disabled()
            await unknown.get_by_text("Reconciliation details", exact=True).click()
            await expect(unknown.get_by_text("9Router · cx/example-model", exact=True)).to_be_visible()
            await expect(unknown.get_by_text("120 input / 20 output tokens")).to_be_visible()
            await expect(unknown.get_by_text("Call 2 · unknown · Started")).to_be_visible()
            await expect(unknown.locator('time[datetime="2026-11-16T09:00:05Z"]')).to_be_visible()
            assert len(posts) == before_posts
            await unknown.get_by_role("checkbox", name="Charge the full declared maximum to this Workspace budget").check()
            await expect(button).to_be_enabled()
            await button.click()
            await expect(budget).to_contain_text("Reserved $0 · Recorded $4")
            await expect(unknown).to_contain_text("maximum charged; outcome remains unknown")
            await expect(button).to_have_count(0)
            assert len(posts) == before_posts + 1
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), name
            directory = Path(os.environ.get("AGENTIC_COMPANY_BROWSER_ARTIFACT_DIR", ".local/acceptance/unknown-run-browser"))
            directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            await page.screenshot(path=str(directory / (name + "-closed.png")), full_page=True)
            await page.close()
        assert len(posts) == 2, posts
        assert not unexpected_mutations, unexpected_mutations
        assert not page_errors, page_errors
        await browser.close()
        print("UNKNOWN RUN BROWSER FIXTURE PASS: explicit consent, one POST per viewport, budget refresh")
        print("Evidence: intercepted Run and close responses; no Local budget mutation or Provider call")


if __name__ == "__main__":
    asyncio.run(main())
