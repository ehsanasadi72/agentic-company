"""Browser-only transport fixtures for short-thread navigation and resume controls."""
import os
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright
from smoke_task_document_browser import MISSION_KEY, PARENT_ROUTE, PREFIX, TASK, TURN
from smoke_workspace_recovery_browser import WORKSPACE, recovery_records
from test_thread import CHAT, TITLE, supply
from ux1_responsive_fixtures import install

BASE = os.environ.get("COMPACT_PREVIEW", "http://127.0.0.1:46148")
CHILD = "bbb11963-7468-4589-b2d0-7ba1aa72e680"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_scoped_navigation_restores_on_resize_and_exit(theme):
    writes = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 390, "height": 300}, color_scheme=theme)
        page.route("**/api/**", lambda route: supply(route, "edit", writes))
        page.goto(f"{BASE}/workspaces/{WORKSPACE}/assistant/{CHAT}")
        expect(page.get_by_role("heading", name=TITLE, exact=True)).to_be_visible()
        shell = page.locator(".app-shell")
        nav = page.locator(".app-section-nav")
        header = page.locator(".app-header")
        for height, position in [(300, "static"), (844, "sticky"), (300, "static")]:
            page.set_viewport_size({"width": 390, "height": height})
            expect(nav).to_have_css("position", position)
            expect(header).to_have_css("position", position)
        nav.get_by_role("link", name="Agent Chat", exact=True).focus()
        nav.get_by_role("link", name="Agent Chat", exact=True).press("Enter")
        expect(page).to_have_url(f"{BASE}/workspaces/{WORKSPACE}/conversations")
        expect(nav).to_have_css("position", "sticky")
        assert not shell.evaluate("e => e.hasAttribute('data-compact-assistant-short')")
        assert writes == []
        browser.close()


@pytest.mark.parametrize("width", [390, 1366])
def test_review_resume_payload_and_lost_ack(width):
    api_path = PREFIX + MISSION_KEY + f"/tasks/{TASK}/native-run"
    responses = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": width, "height": 844})
        records = recovery_records()
        records["capabilities"]["operations"] = [
            {"method": "POST", "route": api_path + suffix} for suffix in ("", "/pause", "/quote")
        ]
        task = records[MISSION_KEY + "/tasks"][0]
        task.update(state="active", attempts=1, version=4, attempt_limit=3)
        status = dict(state="queued", run_id=TURN, task_version=4, task_attempt=1,
                      conversation_id=CHAT, can_pause=True, settlement_state="reserved",
                      reservation_amount=32, budget_unit="usd")
        writes = []
        unexpected = install(page, WORKSPACE, records=records)

        def transport(route):
            req = route.request
            path = urlsplit(req.url).path
            if req.method == "GET":
                return route.fulfill(json=status)
            data = req.post_data_json
            writes.append((path, data))
            if path == api_path + "/pause":
                assert data == {"run_id": TURN, "expected_task_version": 4, "confirm": True}
                status.update(state="paused", can_pause=False, settlement_state="settled",
                              resume_candidate=dict(run_id=TURN, output_token_bound=80, model_preset="default"))
                return route.fulfill(json=status)
            if path == api_path + "/quote":
                assert data == dict(resume_from_run_id=TURN, expected_task_version=4, model_preset="default", output_tokens=80)
                return route.fulfill(json=dict(task_version=4, task_attempt=1, input_token_bound=12,
                    output_token_bound=80, quote_sha256="b"*64, resume_checkpoint_sha256="c"*64,
                    prompt="Reviewed envelope", budget_unit="usd", reservation_amount=32, parent_settled_amount=0))
            assert path == api_path
            assert data["confirm_provider_send"] and data["expected_task_version"] == 4
            assert data["expected_quote_sha256"] == "b"*64 and data["expected_resume_checkpoint_sha256"] == "c"*64
            assert data["confirm_reservation_amount"] == 32 and data["resume_from_run_id"] == TURN
            responses.append(data)
            status.update(state="queued", run_id=CHILD, root_run_id=TURN, resume_checkpoint_sha256="c"*64,
                          resume_candidate=None, quote_sha256="b"*64, settlement_state="reserved")
            if len(responses) == 1:
                return route.abort("connectionreset")
            return route.fulfill(json=status, status=202)

        page.route("**/native-run*", transport)
        page.route("**/native-run/**", transport)
        page.goto(BASE + PARENT_ROUTE)
        panel = page.get_by_role("region", name="Native Task execution")
        panel.get_by_role("button", name="Pause queued Task Run").click()
        panel.get_by_role("button", name="Refresh Task and native Run").click()
        review = panel.get_by_role("button", name="Review resume quote for current attempt")
        review.click()
        confirm = panel.get_by_role("button", name="Confirm resume current attempt")
        expect(confirm).to_be_disabled()
        expect(panel).to_contain_text("settled parent cost 0")
        assert len(writes) == 2
        if width == 390:
            page.evaluate("window.dispatchEvent(new Event('agentic_company:permissions-refresh'))")
            expect(confirm).to_have_count(0)
            page.reload()
            review.click()
            expect(confirm).to_be_disabled()
        panel.get_by_role("checkbox").check()
        confirm.click()
        retry = panel.get_by_role("button", name="Repeat exact confirmation")
        expect(retry).to_be_visible()
        assert len(responses) == 1
        retry.click()
        expect(panel).to_contain_text("Continued the same Task attempt")
        assert len(responses) == 2 and responses[0] == responses[1]
        expect(panel.get_by_role("link", name="Open exact private Run conversation")).to_have_attribute(
            "href", f"/workspaces/{WORKSPACE}/conversations/{CHAT}")
        status.update(state="unknown", settlement_state="reserved")
        panel.get_by_role("button", name="Refresh Task and native Run").click()
        expect(panel).to_contain_text("Reconcile the unknown outcome")
        expect(review).to_have_count(0)
        expect(panel.get_by_role("button", name="Request a new bounded attempt")).to_have_count(0)
        assert not unexpected, unexpected
        browser.close()
