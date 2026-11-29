"""Read-only Chromium acceptance for the Mission Task graph with explicit UI fixtures.

The workspace comes from a running local API. Mission and Task responses exist only
inside this browser context; this does not approve a Plan or execute an Agent.
"""

import asyncio
import os
from pathlib import Path

from playwright.async_api import async_playwright, expect


WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5173").rstrip("/")
MID = "11111111-1111-4111-8111-111111111111"
ROOT_A = "22222222-2222-4222-8222-222222222222"
ROOT_B = "33333333-3333-4333-8333-333333333333"
CHILD = "44444444-4444-4444-8444-444444444444"


def task(wid, task_id, key, title, dependencies=()):
    return dict(
        id=task_id, workspace_id=wid, mission_id=MID, plan_sha256="UI_FIXTURE_ONLY",
        task_key=key, title=title, expected_result="Browser fixture review only",
        required_capabilities=[], owner_agent_id=None, state="pending",
        readiness="waiting_for_dependencies" if dependencies else "owner_required",
        attempts=0, attempt_limit=3, version=1,
        prerequisite_ids=list(dependencies), waiting_for_ids=list(dependencies),
        waiting_for_delegated_child_ids=[], evidence_kind=None, evidence_ref_id=None,
        evidence_sha256=None, review_note=None, review_level=None,
        consultation_id=None, consultation_state=None, created_at=None,
    )


async def main():
    async with async_playwright() as playwright:
        browser_path = os.environ.get("AGENTIC_COMPANY_CHROMIUM_PATH")
        launch = {"headless": True, "args": ["--no-sandbox"]}
        if browser_path:
            launch["executable_path"] = browser_path
        browser = await playwright.chromium.launch(**launch)
        context = await browser.new_context(viewport={"width": 1360, "height": 900})
        response = await context.request.get(WEB + "/api/workspaces")
        if not response.ok:
            raise RuntimeError("Local workspace read failed; no fixture was installed")
        workspaces = await response.json()
        if not workspaces:
            raise RuntimeError("A real local workspace is required for this UI fixture")
        wid = workspaces[0]["id"]
        mission = dict(
            id=MID, workspace_id=wid, objective="UI FIXTURE ONLY: inspect Task graph",
            state="approved", attempts=1, error_code=None,
            proposal=dict(summary="Browser response fixture; no real approval",
                          steps=["Inspect the graph"], acceptance_criteria=["UI display only"],
                          open_questions=[]),
        )
        tasks = [task(wid, ROOT_A, "root-a", "Fixture: first independent Task"),
                 task(wid, ROOT_B, "root-b", "Fixture: second independent Task"),
                 task(wid, CHILD, "child", "Fixture: dependent Task", (ROOT_A, ROOT_B))]
        mode = {"case": "valid"}
        mutation_urls = []
        page_errors = []
        fixture_hits = {"missions": 0, "tasks": 0}

        async def route_api(route):
            request = route.request
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                mutation_urls.append(request.url)
                await route.abort()
                return
            path = request.url.split("/api/", 1)[-1].split("?", 1)[0]
            base = f"workspaces/{wid}/missions"
            if path == base:
                fixture_hits["missions"] += 1
                await route.fulfill(json=[mission])
            elif path == base + f"/{MID}/tasks":
                fixture_hits["tasks"] += 1
                rows = [dict(item) for item in tasks]
                if mode["case"] == "missing":
                    rows[-1]["prerequisite_ids"] = ["55555555-5555-4555-8555-555555555555"]
                elif mode["case"] == "cycle":
                    rows[0]["prerequisite_ids"] = [CHILD]
                await route.fulfill(json=rows)
            elif path in (f"workspaces/{wid}/organization/agents",
                          f"workspaces/{wid}/organization/collaborations"):
                await route.fulfill(json=[])
            elif path == base + f"/{MID}/plan/revisions":
                await route.fulfill(json={"items": []})
            else:
                await route.continue_()

        await context.route("**/api/**", route_api)
        detail = f"{WEB}/workspaces/{wid}/missions/{MID}"
        artifacts = Path(os.environ.get("AGENTIC_COMPANY_BROWSER_ARTIFACT_DIR", ".local/acceptance/task-graph-browser"))
        artifacts.mkdir(parents=True, exist_ok=True, mode=0o700)

        for width, height, name in ((1360, 900, "desktop"), (390, 844, "mobile")):
            page = await context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            await page.set_viewport_size({"width": width, "height": height})
            await page.goto(detail, wait_until="networkidle")
            graph = page.get_by_role("region", name="Task dependency map")
            await expect(graph).to_be_visible()
            await expect(graph.get_by_role("heading", name="Stage 1")).to_be_visible()
            await expect(graph.get_by_role("heading", name="Stage 2")).to_be_visible()
            stages = graph.locator(".task-dependency-stage")
            assert await stages.count() == 2
            await expect(stages.nth(0).locator("li")).to_have_count(2)
            await expect(stages.nth(1).locator("li")).to_have_count(1)
            await expect(stages.nth(1)).to_contain_text("After: root-a, root-b")
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}px"
            await page.screenshot(path=str(artifacts / f"{name}.png"), full_page=True)
            await stages.nth(1).get_by_role("link").click()
            await expect(page).to_have_url(detail + "/tasks/" + CHILD)
            await expect(page.get_by_role("heading", name="Fixture: dependent Task")).to_be_visible()
            await page.close()

        page = await context.new_page()
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        for invalid in ("missing", "cycle"):
            mode["case"] = invalid
            await page.goto(detail, wait_until="networkidle")
            graph = page.get_by_role("region", name="Task dependency map")
            await expect(graph.get_by_role("alert")).to_contain_text(
                "The recorded Task graph cannot be shown safely")
            await expect(graph.locator(".task-dependency-stage")).to_have_count(0)
            await expect(page.locator(".mission-task-card")).to_have_count(3)
        await page.close()
        assert fixture_hits["missions"] >= 4 and fixture_hits["tasks"] >= 4, fixture_hits
        assert not mutation_urls, f"UI fixture attempted mutations: {mutation_urls}"
        assert not page_errors, page_errors
        await browser.close()
        print("TASK GRAPH BROWSER FIXTURE PASS: desktop/mobile DAG, Task link, missing edge, cycle, no mutations")
        print("Evidence: browser response fixtures on a real local UI; no Plan approval or Agent execution")


if __name__ == "__main__":
    asyncio.run(main())
