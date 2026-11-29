"""Read-only Chromium fixture for the combined Workspace Task inbox."""

import asyncio
import os
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.async_api import async_playwright, expect


WEB = os.environ.get("AGENTIC_COMPANY_WEB_URL", "http://127.0.0.1:5174").rstrip("/")
MISSION = "11111111-1111-4111-8111-111111111111"
MISSION_TASK = "22222222-2222-4222-8222-222222222222"
STANDALONE = "33333333-3333-4333-8333-333333333333"


async def main():
    async with async_playwright() as playwright:
        launch = {"headless": True, "args": ["--no-sandbox"]}
        if os.environ.get("AGENTIC_COMPANY_CHROMIUM_PATH"):
            launch["executable_path"] = os.environ["AGENTIC_COMPANY_CHROMIUM_PATH"]
        browser = await playwright.chromium.launch(**launch)
        context = await browser.new_context(viewport={"width": 1360, "height": 900})
        response = await context.request.get(WEB + "/api/workspaces")
        if not response.ok:
            raise RuntimeError("Local Workspace read failed")
        workspaces = await response.json()
        if not workspaces:
            raise RuntimeError("A real local Workspace is required")
        wid = workspaces[0]["id"]
        base = f"{WEB}/workspaces/{wid}/tasks"
        mode = {"error": False}
        fixture_hits = []
        mutations = []
        page_errors = []
        items = [dict(id=MISSION_TASK, kind="mission", mission_id=MISSION,
                      title="Fixture: Mission task", state="review_ready", owner_agent_id=None,
                      owner_type="unassigned", owner_is_current_user=False,
                      priority="high", due_on=None, created_at="2026-11-16T06:00:00Z", tags=["SEO"]),
                 dict(id=STANDALONE, kind="standalone", mission_id=None,
                      title="Fixture: Standalone task", state="pending", owner_agent_id=None,
                      owner_type="human", owner_is_current_user=True,
                      priority="normal", due_on=None, created_at="2026-11-16T05:00:00Z", tags=[])]

        async def route_api(route):
            request = route.request
            if request.method not in ("GET", "HEAD", "OPTIONS"):
                mutations.append(request.url)
                await route.abort()
                return
            if request.url.split("?", 1)[0].endswith(f"/api/workspaces/{wid}/work-inbox"):
                fixture_hits.append(request.url)
                if mode["error"]:
                    await route.fulfill(status=503, json={"detail": "fixture unavailable"})
                    return
                query = parse_qs(urlsplit(request.url).query)
                if query.get("attention") == ["true"]:
                    await route.fulfill(json={"items": items[:1], "next_cursor": None})
                    return
                if query.get("owner") == ["mine"]:
                    await route.fulfill(json={"items": items[1:], "next_cursor": None})
                    return
                if query.get("tag") == ["SEO"]:
                    await route.fulfill(json={"items": items[:1], "next_cursor": None})
                    return
                if "after=" in request.url:
                    await route.fulfill(json={"items": items[1:], "next_cursor": None})
                else:
                    await route.fulfill(json={"items": items[:1], "next_cursor": MISSION_TASK})
                return
            if request.url.endswith(f"/api/workspaces/{wid}/work-tags"):
                await route.fulfill(json={"items": ["SEO"]})
                return
            if request.url.endswith(f"/api/workspaces/{wid}/work-inbox/{STANDALONE}/tags"):
                await route.fulfill(json={"tags": []})
                return
            if request.url.endswith(f"/api/workspaces/{wid}/manual-tasks/{STANDALONE}"):
                await route.fulfill(json={**items[1], "workspace_id": wid,
                                          "expected_result": "Confirm that selecting a task keeps the queue.",
                                          "origin_kind": "manual", "version": 1})
                return
            await route.continue_()

        await context.route("**/api/**", route_api)
        artifacts = Path(os.environ.get("AGENTIC_COMPANY_BROWSER_ARTIFACT_DIR", ".local/acceptance/work-inbox-browser"))
        artifacts.mkdir(parents=True, exist_ok=True, mode=0o700)
        for width, height, name in ((1360, 900, "desktop"), (390, 844, "mobile")):
            page = await context.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            await page.set_viewport_size({"width": width, "height": height})
            await page.goto(base, wait_until="networkidle")
            inbox = page.get_by_role("region", name="Workspace work inbox")
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            await inbox.get_by_role("button", name="Load more work").click()
            await expect(inbox.get_by_role("link", name="Fixture: Standalone task")).to_be_visible()
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"overflow at {width}px"
            await page.screenshot(path=str(artifacts / f"{name}.png"), full_page=True)
            await inbox.get_by_role("link", name="Fixture: Mission task").click()
            await expect(page).to_have_url(f"{WEB}/workspaces/{wid}/missions/{MISSION}/tasks/{MISSION_TASK}")
            await page.goto(base, wait_until="networkidle")
            inbox = page.get_by_role("region", name="Workspace work inbox")
            await inbox.get_by_role("button", name="Load more work").click()
            standalone = inbox.get_by_role("link", name="Fixture: Standalone task")
            await expect(standalone).to_be_visible()
            hits_before_detail = len(fixture_hits)
            await standalone.click()
            await expect(page).to_have_url(f"{base}/{STANDALONE}")
            await expect(page.get_by_role("heading", name="Fixture: Standalone task")).to_be_visible()
            await expect(page.get_by_role("heading", name="Expected result")).to_be_visible()
            if name == "desktop":
                await expect(standalone).to_have_attribute("aria-current", "page")
                await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            else:
                await expect(inbox).to_be_hidden()
            await page.get_by_role("button", name="Edit task", exact=True).click()
            title = page.get_by_label("Edit title")
            await expect(title).to_be_focused()
            await title.fill("Unsaved change")
            await expect(page.get_by_role("heading", name="Expected result")).to_be_hidden()
            assert (await page.get_by_label("Edit expected result").bounding_box())["height"] >= 135
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"detail overflow at {width}px"
            await page.get_by_role("button", name="Cancel", exact=True).click()
            await expect(page.get_by_role("heading", name="Fixture: Standalone task")).to_be_focused()
            await expect(page.get_by_role("heading", name="Expected result")).to_be_visible()
            task_detail = page.get_by_role("region", name="Standalone tasks")
            await expect(task_detail.get_by_role("region", name="Task tags")).to_have_count(1)
            await expect(task_detail.get_by_role("button", name="Start manual work")).to_have_count(1)
            await expect(task_detail.get_by_text("Manual activity", exact=True)).to_have_count(1)
            await expect(task_detail.get_by_text("Relationships", exact=True)).to_have_count(1)
            await page.get_by_role("link", name="All tasks").click()
            await expect(standalone).to_be_visible()
            assert len(fixture_hits) == hits_before_detail, "Opening or closing detail reloaded the queue"
            await inbox.get_by_role("button", name="Board", exact=True).click()
            board = inbox.get_by_role("region", name="Task board", exact=True)
            await expect(board.get_by_role("region", name="Review", exact=True).get_by_text("Advice needs review")).to_be_visible()
            await expect(board.get_by_role("region", name="To do", exact=True).get_by_role("link", name="Fixture: Standalone task")).to_be_visible()
            assert len(fixture_hits) == hits_before_detail, "Changing views refetched the task queue"
            if name == "mobile":
                await expect(inbox.get_by_role("searchbox", name="Search tasks")).to_be_visible()
                await expect(inbox.get_by_label("Tag", exact=True)).to_be_hidden()
                await inbox.get_by_role("button", name="Filters", exact=True).click()
            await inbox.get_by_label("Tag", exact=True).fill("SEO")
            await inbox.get_by_role("button", name="Apply", exact=True).click()
            await expect(board.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            await expect(board.get_by_role("link", name="Fixture: Standalone task")).to_have_count(0)
            await inbox.get_by_role("button", name="List", exact=True).click()
            if name == "mobile":
                toggle = inbox.get_by_role("button", name="Filters (1)", exact=True)
                await expect(toggle).to_have_attribute("aria-expanded", "false")
                await toggle.click()
            await expect(inbox.get_by_label("Tag", exact=True)).to_have_value("SEO")
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            await expect(inbox.get_by_role("link", name="Fixture: Standalone task")).to_have_count(0)
            assert await page.evaluate("document.documentElement.scrollWidth <= innerWidth"), f"board overflow at {width}px"
            await inbox.get_by_role("button", name="Clear filters", exact=True).click()
            mine = inbox.get_by_role("button", name="My tasks", exact=True)
            await mine.click()
            await expect(mine).to_have_attribute("aria-pressed", "true")
            await expect(inbox.get_by_role("link", name="Fixture: Standalone task")).to_be_visible()
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_have_count(0)
            await inbox.get_by_role("link", name="Fixture: Standalone task").click()
            await page.get_by_role("link", name="All tasks").click()
            await expect(mine).to_have_attribute("aria-pressed", "true")
            await mine.click()
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            review_url = f"{WEB}/workspaces/{wid}/reviews"
            await page.goto(review_url, wait_until="networkidle")
            views = page.get_by_role("navigation", name="Inbox views")
            await expect(views.get_by_role("link", name="Decisions")).to_have_attribute("aria-current", "page")
            await views.get_by_role("link", name="Work needing attention").click()
            await expect(page).to_have_url(f"{review_url}/attention")
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_visible()
            await expect(inbox.get_by_role("searchbox")).to_have_count(0)
            assert parse_qs(urlsplit(fixture_hits[-1]).query)["attention"] == ["true"]
            await inbox.get_by_role("link", name="Fixture: Mission task").click()
            await expect(page).to_have_url(f"{WEB}/workspaces/{wid}/missions/{MISSION}/tasks/{MISSION_TASK}")
            await page.go_back()
            await expect(page).to_have_url(f"{review_url}/attention")
            await expect(inbox.get_by_role("link", name="Fixture: Mission task")).to_be_focused()
            await page.close()

        page = await context.new_page()
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        mode["error"] = True
        await page.goto(base, wait_until="networkidle")
        await expect(page.get_by_role("region", name="Workspace work inbox").get_by_role("alert")).to_contain_text(
            "could not be refreshed")
        assert not await page.get_by_role("region", name="Workspace work inbox").get_by_text(
            "No tasks match these filters.").count()
        await page.close()
        assert len(fixture_hits) >= 7, fixture_hits
        assert not mutations, mutations
        assert not page_errors, page_errors
        await browser.close()
        print("WORK INBOX BROWSER FIXTURE PASS: links, pagination, failure, split detail, edit, board, My tasks, preserved filter, no mutation")
        print("Evidence: browser response fixtures over real local Workspace; no Agent execution")


if __name__ == "__main__":
    asyncio.run(main())
