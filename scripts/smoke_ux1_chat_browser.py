"""Intercepted Chat journey: per-thread drafts, one save, optional grant denial and Run history."""

import argparse
import json
from urllib.parse import parse_qs, urlsplit
from playwright.sync_api import sync_playwright


AGENT = "00000000-0000-4000-8000-000000000881"
A = "00000000-0000-4000-8000-000000000882"
B = "00000000-0000-4000-8000-000000000883"
MESSAGE = "00000000-0000-4000-8000-000000000884"
QUEUED_MESSAGE = "00000000-0000-4000-8000-000000000885"
TURN = "00000000-0000-4000-8000-000000000886"
QUEUED_TURN = "00000000-0000-4000-8000-000000000887"
RUN = "00000000-0000-4000-8000-000000000888"
COMPLETED_MESSAGE = "00000000-0000-4000-8000-000000000890"
COMPLETED_TURN = "00000000-0000-4000-8000-000000000891"


def reply(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str):
    threads = [{"id": id_, "workspace_id": workspace_id, "title": title,
                "agent_id": agent, "visibility": "private", "response_available": False,
                "created_at": "2026-11-17T00:00:00Z"}
               for id_, title, agent in ((A, "Thread A", AGENT), (B, "Thread B", None))]
    long_prompt = ("A longer saved message for the Agent. " * 12) + "End of requested context."
    messages = [{"id": id_, "conversation_id": A, "sequence": sequence,
                 "role": "user", "content": content, "created_at": "2026-11-17T00:00:00Z"}
                for id_, sequence, content in ((MESSAGE, 1, "Ask for advice"),
                                               (QUEUED_MESSAGE, 2, "Inspect running work"),
                                               (COMPLETED_MESSAGE, 3, long_prompt))]
    turns = [{"id": id_, "conversation_id": A, "message_id": message_id,
              "state": state, "blocked_reason": "MODEL_NOT_CONFIGURED" if state == "blocked" else "",
              "run_id": run_id, "response_available": False, "response_text": None,
              "grounding_state": None, "response_evidence": [], "created_at": "2026-11-17T00:00:00Z"}
             for id_, message_id, state, run_id in ((TURN, MESSAGE, "blocked", None),
                                                   (QUEUED_TURN, QUEUED_MESSAGE, "queued", RUN))]
    turns.append({"id": COMPLETED_TURN, "conversation_id": A, "message_id": COMPLETED_MESSAGE,
                  "state": "completed", "blocked_reason": "", "run_id": None,
                  "response_available": True,
                  "response_text": "# Answer\n\n[Unsafe](javascript:alert(1)) [Safe](https://example.com/path)\n\n![pixel](https://tracker.invalid/pixel.png)",
                  "grounding_state": "unverified", "response_evidence": [], "created_at": "2026-11-17T00:00:00Z"})
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 1440, "height": 900})
            writes, errors, run_reads, turn_reads = [], [], [], []
            page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            prefix = f"**/api/workspaces/{workspace_id}"
            route = f"/api/workspaces/{{workspace_id}}/conversations/{{conversation_id}}/messages"
            page.route(prefix + "/capabilities", lambda request: reply(request, {
                "mode": "local", "role": "operator", "edit": True, "review": True, "manage": True,
                "operations": [{"method": "POST", "route": route},
                               {"method": "POST", "route":
                                "/api/workspaces/{workspace_id}/conversations/{conversation_id}/turns/{turn_id}/start"}]}))
            page.route(prefix + "/organization/agents", lambda request: reply(request, [{
                "id": AGENT, "workspace_id": workspace_id, "name": "Fixture Agent", "role": "Advisor",
                "capabilities": [], "skills": [], "model_profile": "fixture-model", "enabled": True,
                "version": 1}]))
            page.route(prefix + "/conversations", lambda request: reply(request, {"items": threads, "next_cursor": None}))
            page.route(prefix + "/conversations?*", lambda request: reply(request, {"items": threads, "next_cursor": None}))
            page.route(prefix + f"/conversations/{A}", lambda request: reply(request, threads[0]))
            page.route(prefix + f"/conversations/{A}/messages*", lambda request: reply(request, {"items": messages, "next_cursor": None}))
            page.route(prefix + f"/conversations/{B}/messages*", lambda request: reply(request, {"items": [], "next_cursor": None}))
            def read_turns(request):
                turn_reads.append(request.request.url)
                reply(request, {"items": turns, "next_cursor": None})

            page.route(prefix + f"/conversations/{A}/turns", read_turns)
            page.route(prefix + f"/conversations/{B}/turns", lambda request: reply(request, {"items": [], "next_cursor": None}))
            def ready(request):
                query = parse_qs(urlsplit(request.request.url).query)
                response = {"details_available": True, "ready": True, "execution_available": True,
                            "capacity_revision": 1, "price_revision": 1, "max_reservation_microusd": 1000,
                            "recipient_name": "Fixture provider"}
                if "turn_id" in query:
                    assert query["turn_id"] == [TURN]
                    response.update(history_state="available", context_sha256="a" * 64, omitted_prior_replies=2)
                reply(request, response)

            page.route(prefix + f"/conversations/{A}/readiness*", ready)
            page.route(prefix + f"/organization/agents/{AGENT}/tool-grants", lambda request: reply(request, {"detail": "Forbidden"}, 403))

            def stale_start(request):
                assert request.request.post_data_json["expected_context_sha256"] == "a" * 64
                reply(request, {"detail": "Conversation context changed"}, 409)

            page.route(prefix + f"/conversations/{A}/turns/{TURN}/start", stale_start)

            def inspect_run(request):
                run_reads.append(request.request.url)
                reply(request, {"id": RUN, "state": "queued", "turn_state": "queued", "blocked_reason": "",
                                "created_at": "2026-11-17T00:00:00Z", "input_tokens_used": None,
                                "output_tokens_used": None, "usage_steps": [], "reservation": None,
                                "unknown_close": None, "tool_calls": [], "tool_calls_truncated": False})

            page.route(prefix + f"/conversations/{A}/turns/{QUEUED_TURN}/run", inspect_run)

            newest_event = [1]
            def events(request):
                after = "after=1" in request.request.url
                event_id = 2 if after else newest_event[0]
                reply(request, {"items": [{"id": event_id, "run_version": event_id,
                                          "state": "dispatching" if after or event_id > 1 else "queued", "reason": f"event-{event_id}",
                                          "created_at": "2026-11-17T00:00:00Z"}],
                                "next_cursor": None if after else 1, "history_complete": after})

            page.route(prefix + f"/conversations/{A}/turns/{QUEUED_TURN}/run/events*", events)

            def save(request):
                if request.request.method == "GET":
                    reply(request, {"items": [], "next_cursor": None})
                    return
                reply(request, {"id": "00000000-0000-4000-8000-000000000889", "conversation_id": B,
                                "sequence": 1, "role": "user", "content": "Draft B",
                                "created_at": "2026-11-17T00:00:00Z"}, 201)

            page.route(prefix + f"/conversations/{B}/messages", save)
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/conversations/{A}", wait_until="networkidle")
            response = page.locator(".conversation-response-text.safe-markdown")
            response.get_by_role("heading", name="Answer").wait_for()
            assert page.get_by_text("Check response setup", exact=True).count() == 1
            prompt = page.locator(".conversation-long-message")
            assert not prompt.get_by_text("End of requested context.", exact=False).is_visible()
            prompt.get_by_text("View full message", exact=False).click()
            prompt.get_by_text("End of requested context.", exact=False).wait_for()
            assert response.locator("script,img").count() == 0
            assert response.get_by_role("link", name="Safe").get_attribute("href") == "https://example.com/path"
            assert response.get_by_role("link", name="Unsafe").count() == 0
            composer = page.get_by_role("textbox", name="Your message")
            composer.fill("Draft A")
            page.locator(".conversation-list button").filter(has_text="Thread B").click()
            composer.fill("Draft B")
            page.locator(".conversation-list button").filter(has_text="Thread A").click()
            assert composer.input_value() == "Draft A"
            page.locator(".conversation-list button").filter(has_text="Thread B").click()
            assert composer.input_value() == "Draft B"
            page.get_by_role("button", name="Save message").dblclick()
            page.get_by_text("Draft B", exact=True).wait_for()
            assert page.get_by_role("button", name="Prepare Agent response").count() == 0
            assert len(writes) == 1, writes
            page.locator(".conversation-list button").filter(has_text="Thread A").click()
            page.get_by_text("Start Agent response").click()
            page.get_by_text("Tool grant choices are unavailable for this access.", exact=False).wait_for()
            page.get_by_text("Earlier replies affected by changed or unavailable references will be skipped (2).").wait_for()
            page.get_by_text("The conversation context will be shared with Fixture provider for Fixture Agent.").wait_for()
            assert page.get_by_role("button", name="Confirm and queue response").is_enabled()
            page.get_by_role("button", name="Confirm and queue response").click()
            page.get_by_text("The saved state changed.", exact=False).wait_for()
            assert page.get_by_role("button", name="Confirm and queue response").count() == 0
            page.get_by_role("button", name="Refresh response setup").click()
            page.get_by_role("button", name="Confirm and queue response").wait_for()
            assert len(writes) == 2
            page.get_by_text("Run details", exact=True).click()
            page.get_by_text("Last received:", exact=False).wait_for()
            assert page.get_by_text("Earlier transitions were not recorded for this Run.").count() == 1
            page.get_by_role("button", name="Load more events").click()
            page.get_by_text("dispatching", exact=False).wait_for()
            assert page.get_by_text("Earlier transitions were not recorded for this Run.").count() == 0
            newest_event[0] = 3
            page.get_by_role("button", name="Refresh run details").click()
            page.locator(".ux-run-event-enter").wait_for()
            assert page.locator(".ux-run-event-enter").count() == 1
            page.emulate_media(reduced_motion="reduce")
            newest_event[0] = 4
            page.get_by_role("button", name="Refresh run details").click()
            page.get_by_text("event-4", exact=False).wait_for()
            assert page.locator(".ux-run-event-enter").count() == 0
            page.wait_for_timeout(5500)
            assert len(run_reads) >= 2, run_reads
            page.evaluate("Object.defineProperty(document, 'hidden', {configurable: true, get: () => true})")
            read_count = len(run_reads)
            turn_count = len(turn_reads)
            page.wait_for_timeout(5500)
            assert len(run_reads) == read_count, run_reads
            assert len(turn_reads) == turn_count, turn_reads
            page.unroute(prefix + f"/conversations/{B}/messages", save)
            page.route(prefix + f"/conversations/{B}/messages", lambda request: request.abort())
            page.locator(".conversation-list button").filter(has_text="Thread B").click()
            composer.fill("Unknown outcome draft")
            page.get_by_role("button", name="Save message").click()
            page.get_by_text("Connection lost.", exact=False).wait_for()
            page.wait_for_timeout(500)
            assert composer.input_value() == "Unknown outcome draft"
            assert len(writes) == 3 and not errors, (writes, errors)
            page.emulate_media(reduced_motion="no-preference")
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/conversations/{A}", wait_until="networkidle")
            page.get_by_text("Run details", exact=True).click()
            page.get_by_text("event-4", exact=False).wait_for()
            assert page.locator(".ux-run-event-enter").count() == 0
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(json.dumps({"drafts": "pass", "saved_message_posts": 1, "stale_start_posts": 1,
                              "unknown_outcome_posts": 1, "optional_grant_403": "pass",
                              "run_history": "pass", "hidden_tab_pause": "pass", "pageerrors": 0, "overflow": False}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
