"""Chromium fixture for explicit reviewed-child selection on the Local Task UI.

All Mission/Task/Agent/return responses and the consultation POST are intercepted.
No real Task, model or budget mutation reaches the Local API.
"""

import asyncio
import os
from pathlib import Path
from uuid import UUID

from playwright.async_api import async_playwright, expect


WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5173").rstrip("/")
MID = "11111111-1111-4111-8111-111111111111"
TID = "22222222-2222-4222-8222-222222222222"
CHILD = "33333333-3333-4333-8333-333333333333"
RETURN = "44444444-4444-4444-8444-444444444444"
OWNER = "55555555-5555-4555-8555-555555555555"
SPECIALIST = "66666666-6666-4666-8666-666666666666"
PREVIOUS = "77777777-7777-4777-8777-777777777777"
CONSULT = "88888888-8888-4888-8888-888888888888"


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
        base = f"/api/workspaces/{wid}/missions"
        task_base = f"{base}/{MID}/tasks"
        consult_path = f"{task_base}/{TID}/consult"
        posts = []
        unexpected_mutations = []
        page_errors = []
        state = {"waiting": False, "return_verified": True}
        mission = dict(id=MID, workspace_id=wid, objective="UI fixture: parent return",
                       state="approved", attempts=1, error_code=None,
                       proposal=dict(summary="Fixture only", steps=["Review child"],
                                     acceptance_criteria=["Explicit selection"], open_questions=[]))
        task = dict(id=TID, workspace_id=wid, mission_id=MID, plan_sha256="UI_FIXTURE_ONLY",
                    task_key="fixture-parent", title="Fixture: parent Task", expected_result="Bounded parent advice",
                    required_capabilities=[], owner_agent_id=OWNER, state="active", readiness="active",
                    attempts=1, attempt_limit=3, version=4, prerequisite_ids=[], waiting_for_ids=[],
                    waiting_for_delegated_child_ids=[], delegation_depth=0, delegation_hop_limit=3,
                    evidence_kind=None, evidence_ref_id=None, evidence_sha256=None,
                    review_note=None, review_level=None, consultation_id=PREVIOUS,
                    consultation_state="blocked", created_at=None)
        child = dict(task, id=CHILD, task_key="fixture-child", title="Fixture: child Task",
                     owner_agent_id=SPECIALIST, consultation_id=None, consultation_state=None)
        agent = lambda aid, name: dict(id=aid, workspace_id=wid, name=name, role=name,
                                        capabilities=["research"], skills=[], model_profile=None,
                                        enabled=True, version=1)
        returned = dict(task_id=TID, collaboration_id=RETURN, kind="delegate", to_agent_id=SPECIALIST,
                        request_state="accepted", state="returned", child_task_id=CHILD,
                        error_code=None, response="Accepted", return_status="verified",
                        child_return=dict(child_task_id=CHILD, evidence_kind="consultation",
                                          evidence_sha256="a" * 64, evidence_ref_id=CHILD,
                                          review_version=3, receipt_sha256="b" * 64,
                                          release_ready=False))

        async def route_api(route):
            request = route.request
            path = request.url.split("?", 1)[0].removeprefix(WEB)
            if request.method == "POST" and path == consult_path:
                body = request.post_data_json
                assert body["delegation_return_id"] == RETURN
                assert body["expected_version"] == 4
                assert body["to_agent_id"] == SPECIALIST
                assert body["purpose"] == "Review the child finding"
                assert body["expected_result"] == "Bounded parent advice"
                assert body["request_key"].startswith("task-")
                UUID(body["request_key"][5:])
                posts.append(body)
                state["waiting"] = True
                await route.fulfill(status=202, json={"collaboration_id": CONSULT, "state": "waiting"})
                return
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                unexpected_mutations.append(request.url)
                await route.abort()
                return
            if path == base:
                await route.fulfill(json=[mission])
            elif path == task_base:
                current = dict(task)
                if state["waiting"]:
                    current["consultation_id"] = CONSULT
                    current["consultation_state"] = "waiting"
                await route.fulfill(json=[current, child])
            elif path == task_base + f"/{TID}/interactions":
                await route.fulfill(json=[returned] if state["return_verified"] else [])
            elif path == f"/api/workspaces/{wid}/organization/agents":
                await route.fulfill(json=[agent(OWNER, "Owner"), agent(SPECIALIST, "Specialist")])
            elif path == f"/api/workspaces/{wid}/organization/collaborations":
                await route.fulfill(json=[])
            elif path == task_base + f"/{TID}/development":
                await route.fulfill(json={"task_id": TID, "state": "not_requested",
                                           "static_qa_state": None, "functional_tests": "not_run",
                                           "functional_qa": None})
            elif path == task_base + f"/{TID}/functional-qa":
                await route.fulfill(json=None)
            elif path == f"{base}/{MID}/plan/revisions":
                await route.fulfill(json={"items": []})
            else:
                await route.continue_()

        await context.route("**/api/**", route_api)
        artifacts = Path(os.environ.get("AGENTIC_COMPANY_BROWSER_ARTIFACT_DIR",
                                        ".local/acceptance/parent-return-browser"))
        artifacts.mkdir(parents=True, exist_ok=True, mode=0o700)
        for width, height, label in ((1360, 900, "desktop"), (390, 844, "mobile")):
            state["waiting"] = False
            page = await context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            await page.set_viewport_size({"width": width, "height": height})
            await page.goto(f"{WEB}/workspaces/{wid}/missions/{MID}/tasks/{TID}", wait_until="networkidle")
            await expect(page.get_by_role("heading", name="Fixture: parent Task")).to_be_visible()
            await page.get_by_role("button", name="Relations", exact=True).click()
            button = page.get_by_role("button", name="Consult specialist")
            await expect(button).to_have_count(0)
            await page.get_by_role("button", name="Show delegation returns").click()
            await expect(page.get_by_text("Return: verified")).to_be_visible()
            await expect(page.get_by_role("link", name="Fixture: child Task")).to_have_attribute(
                "href", f"/workspaces/{wid}/missions/{MID}/tasks/{CHILD}")
            await expect(button).to_be_disabled()
            await page.get_by_role("button", name="Use this return for parent consultation").click()
            await page.locator(".mission-task-consult select").last.select_option(SPECIALIST)
            await page.locator(".mission-task-consult textarea").first.fill("Review the child finding")
            await expect(button).to_be_enabled()
            assert len(posts) == (0 if label == "desktop" else 1)
            await button.click()
            await expect(page.get_by_text("Specialist consultation: waiting")).to_be_visible()
            assert len(posts) == (1 if label == "desktop" else 2)
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), label
            await page.screenshot(path=str(artifacts / f"{label}.png"), full_page=True)
            await page.close()
        task["consultation_count"] = 6
        task["consultation_limit"] = 6
        task["waiting_for_delegated_child_ids"] = [CHILD]
        state["waiting"] = False
        page = await context.new_page()
        await page.goto(f"{WEB}/workspaces/{wid}/missions/{MID}/tasks/{TID}", wait_until="networkidle")
        await expect(page.get_by_text("Task consultation limit reached.", exact=False)).to_be_visible()
        delegated = page.get_by_role("region", name="Delegated subtasks")
        await expect(delegated.get_by_text("Specialist", exact=False)).to_be_visible()
        await delegated.get_by_role("link", name="Fixture: child Task").click()
        await expect(page.get_by_role("heading", name="Fixture: child Task")).to_be_visible()
        await page.go_back(wait_until="networkidle")
        await page.get_by_role("button", name="Relations", exact=True).click()
        await page.get_by_role("button", name="Show delegation returns").click()
        await expect(page.get_by_role("button", name="Consult specialist")).to_have_count(0)
        assert len(posts) == 2
        await page.close()
        assert not unexpected_mutations, unexpected_mutations
        assert not page_errors, page_errors
        await browser.close()
        print("PARENT RETURN BROWSER FIXTURE PASS: explicit verified selection, one intercepted POST per viewport, capped stop")
        print("Evidence: response fixture on Local Web; no real Task mutation or model request")


if __name__ == "__main__":
    asyncio.run(main())
