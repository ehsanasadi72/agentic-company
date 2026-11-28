"""Exercise the assistant review flow with intercepted writes and a settled reply fixture."""
import argparse
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from playwright.sync_api import expect, sync_playwright


AGENT = "11111111-1111-4111-8111-111111111111"
CHAT = "22222222-2222-4222-8222-222222222222"
MESSAGE = "33333333-3333-4333-8333-333333333333"
TURN = "44444444-4444-4444-8444-444444444444"
TASK = "55555555-5555-4555-8555-555555555555"
REQUEST = "Check the checkout flow."
ANSWER = "Proposed task:\n\n```task-draft\n" + (
    '{"title":"Check checkout","expected_result":"Record a reviewed checkout test result."}'
) + "\n```"


def run(web, chromium):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=chromium, headless=True)
        for width in (1360, 390):
            page = browser.new_page(viewport={"width": width, "height": 900})
            page.set_default_timeout(10000)
            workspace_response = page.request.get(web + "/api/workspaces")
            assert workspace_response.ok and workspace_response.json(), "Local Workspace required"
            wid = workspace_response.json()[0]["id"]
            root = f"/api/workspaces/{wid}"
            conversation = dict(id=CHAT, workspace_id=wid, title="Task assistant", agent_id=AGENT,
                                created_at="2026-11-22T00:00:00Z", visibility="private")
            message = dict(id=MESSAGE, conversation_id=CHAT, sequence=1, role="user", content="",
                           created_at="2026-11-22T00:00:00Z")
            turn = dict(id=TURN, conversation_id=CHAT, message_id=MESSAGE, state="blocked",
                        blocked_reason="MODEL_EXECUTION_UNAVAILABLE", run_id=None,
                        response_available=False, response_text=None, grounding_state=None,
                        response_evidence=[], saved_task_id=None, created_at="2026-11-22T00:00:00Z")
            related = dict(id=TASK, kind="standalone", mission_id=None, title="Previously saved checkout task",
                           state="pending")
            writes, errors = [], []
            page.on("pageerror", lambda error: errors.append(str(error)))

            def fixture(route):
                request = route.request
                parsed = urlsplit(request.url)
                path = parsed.path.removeprefix(root)
                thread = f"/conversations/{CHAT}"
                if request.method == "GET":
                    if path == "/conversations":
                        return route.fulfill(json={"items": [], "next_cursor": None})
                    if path == thread:
                        return route.fulfill(json=conversation)
                    if path == thread + "/messages":
                        return route.fulfill(json={"items": [message] if message["content"] else [], "next_cursor": None})
                    if path == thread + "/turns":
                        return route.fulfill(json={"items": [turn] if turn["saved_task_id"] else [], "next_cursor": None})
                    if path == thread + "/readiness":
                        return route.fulfill(json={"ready": True, "capacity_revision": 1, "price_revision": 2,
                            "max_reservation_microcredits": 1000, "reservation_currency": "codex_credit",
                            "history_state": "available", "context_sha256": "a" * 64})
                    if path == "/organization/agents":
                        return route.fulfill(json=[{"id": AGENT, "name": "Fixture Agent", "enabled": True}])
                    if path == f"/organization/agents/{AGENT}/tool-grants":
                        return route.fulfill(json={"items": []})
                    if path == "/work-inbox" and parse_qs(parsed.query).get("q") == ["checkout"]:
                        return route.fulfill(json={"items": [related], "next_cursor": None})
                    return route.continue_()
                if request.method != "POST":
                    raise AssertionError(f"Unexpected mutation {request.method} {path}")
                body = request.post_data_json
                writes.append(path)
                if path == "/conversations":
                    assert body["agent_id"] == AGENT and not body.get("project_id")
                    return route.fulfill(status=201, json=conversation)
                if path == thread + "/messages":
                    message["content"] = body["content"]
                    assert message["content"].startswith(REQUEST + "\n\nRelated task: " + related["title"])
                    assert "\n\nTask assistant request:" in message["content"]
                    assert "```task-draft" in message["content"]
                    return route.fulfill(status=201, json=message)
                if path == thread + "/turns":
                    assert body["message_id"] == MESSAGE
                    return route.fulfill(status=201, json=turn)
                if path == thread + f"/turns/{TURN}/start":
                    assert body["confirm_max_reservation_microcredits"] == 1000
                    assert body["expected_context_sha256"] == "a" * 64
                    turn.update(state="completed", blocked_reason="", response_available=True, response_text=ANSWER)
                    return route.fulfill(status=202, json=turn)
                if path == thread + f"/turns/{TURN}/task":
                    assert body["title"] == "Inspect checkout before release"
                    assert body["expected_result"] == "Record a reviewed checkout test result."
                    assert body["assign_to_self"] and body["confirm_workspace_visibility"]
                    UUID(body["request_id"])
                    turn["saved_task_id"] = TASK
                    return route.fulfill(status=201, json={"id": TASK})
                raise AssertionError(f"Unexpected mutation {path}")

            page.route("**/api/**", fixture)
            base = f"{web}/workspaces/{wid}"
            page.goto(base + "/conversations/assistant", wait_until="networkidle")
            expect(page).to_have_url(base + "/conversations/assistant")
            expect(page.get_by_role("button", name="Create conversation")).to_be_disabled()
            page.get_by_role("combobox", name="Agent", exact=True).select_option(AGENT)
            page.get_by_role("button", name="Create conversation").click()
            expect(page).to_have_url(base + f"/conversations/assistant/{CHAT}")
            page.get_by_text("Find related tasks", exact=True).click()
            page.get_by_role("searchbox", name="Search workspace tasks").fill("checkout")
            page.get_by_role("button", name="Search tasks", exact=True).click()
            expect(page.get_by_role("link", name=related["title"])).to_be_visible()
            page.get_by_label("Describe the task").fill(REQUEST)
            page.get_by_role("button", name="Add to message", exact=True).click()
            assert "Related task: " + related["title"] in page.get_by_label("Describe the task").input_value()
            page.get_by_role("button", name="Save task request").click()
            expect(page.locator(".conversation-user-message")).to_contain_text(REQUEST)
            page.get_by_role("button", name="Prepare Agent response").click()
            page.get_by_text("Start Agent response", exact=True).click()
            assert not any(path.endswith("/start") for path in writes)
            page.get_by_role("button", name="Confirm and queue response").click()
            page.get_by_text("Review task draft", exact=True).click()
            title = page.get_by_label("Task title", exact=True)
            expect(title).to_have_value("Check checkout")
            expect(page.get_by_role("textbox", name="Expected result", exact=True)).to_have_value("Record a reviewed checkout test result.")
            assert not any(path.endswith("/task") for path in writes)
            title.fill("Inspect checkout before release")
            page.get_by_role("button", name="Save task", exact=True).click()
            expect(page.get_by_role("link", name="Open task", exact=True)).to_have_attribute("href", f"/workspaces/{wid}/tasks/{TASK}")
            page.reload(wait_until="networkidle")
            expect(page.get_by_role("link", name="Open task", exact=True)).to_have_attribute("href", f"/workspaces/{wid}/tasks/{TASK}")
            expect(page.get_by_role("button", name="Save task", exact=True)).to_have_count(0)
            assert sum(path.endswith("/task") for path in writes) == 1
            assert not errors, errors
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            print(f"{width}px: related search, confirmed model-request fixture and explicit task save PASS")
            page.close()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5173")
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url.rstrip("/"), args.chrome)
