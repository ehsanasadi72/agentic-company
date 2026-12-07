"""Drive the compiled Task page through the real disposable SQLite API."""
import json
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from playwright.sync_api import expect, sync_playwright

from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from agentic_company.provider_egress import ProviderEgressError
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_native_decisions import ask_for_region, envelope
from test_task_native_execution import native_task, start_task  # noqa: F401


@pytest.mark.parametrize("width,outcome", [(1366, "final"), (390, "input"), (390, "unknown")])
def test_review_resume_from_task(native_task, width, outcome, record_property):
    api, factory, worker, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    _, parent = start_task(api, factory, wid, path, task)
    origin = "http://127.0.0.1:39148"
    dist = Path("apps/web/dist").resolve(strict=True)
    writes, network_calls, errors = [], [], []
    pause_path = path + "/pause"
    quote_path = path + "/quote"
    lose_ack = outcome == "final"

    def http(route):
        nonlocal lose_ack
        request = route.request
        url = urlsplit(request.url)
        assert url.scheme + "://" + url.netloc == origin
        if url.path.startswith("/api/"):
            if request.method != "GET":
                assert request.method == "POST" and url.path in {path, pause_path, quote_path}
                writes.append((url.path, request.post_data_json))
            reply = api.request(request.method, url.path + ("?" + url.query if url.query else ""),
                                content=request.post_data_buffer, headers={"content-type": "application/json"})
            if request.method == "POST" and url.path == path and lose_ack and reply.status_code == 202:
                lose_ack = False
                route.abort("connectionreset")
                return
            route.fulfill(status=reply.status_code, content_type=reply.headers.get("content-type"),
                          body=reply.content)
            return
        asset = (dist / url.path.lstrip("/")).resolve()
        assert asset.is_relative_to(dist)
        if not asset.is_file():
            assert request.is_navigation_request()
            asset = dist / "index.html"
        route.fulfill(path=asset, content_type=mimetypes.guess_type(str(asset))[0])

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": width, "height": 844}, service_workers="block")
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route("**/*", http)
        page.goto(origin + task_url.removeprefix("/api"))
        panel = page.get_by_role("region", name="Native Task execution")
        panel.get_by_role("button", name="Pause queued Task Run").click()
        review = panel.get_by_role("button", name="Review resume quote for current attempt")
        expect(review).to_be_visible()
        panel.get_by_role("button", name="Refresh Task and native Run").click()
        review.click()
        confirm = panel.get_by_role("button", name="Confirm resume current attempt")
        expect(confirm).to_be_disabled()
        expect(panel).to_contain_text("settled parent cost 0")
        expect(panel).to_contain_text("Attempt 1")
        assert [p for p, _ in writes] == [pause_path, quote_path]
        if outcome == "input":
            page.evaluate("window.dispatchEvent(new Event('agentic_company:permissions-refresh'))")
            expect(confirm).to_have_count(0)
            page.reload()
            review.click()
            expect(confirm).to_be_disabled()
        panel.get_by_role("checkbox").check()
        confirm.click()
        if outcome == "final":
            retry = panel.get_by_role("button", name="Repeat exact confirmation")
            expect(retry).to_be_visible()
            assert len([p for p, _ in writes if p == path]) == 1
            retry.click()
            expect(retry).to_have_count(0)
            confirmations = [body for p, body in writes if p == path]
            assert len(confirmations) == 2 and confirmations[0] == confirmations[1]
        expect(panel).to_contain_text("Continued the same Task attempt")
        child = api.get(path).json()
        assert child["run_id"] != parent["run_id"] and child["task_attempt"] == parent["task_attempt"]
        assert child["turn_id"] == parent["turn_id"] and child["conversation_id"] == parent["conversation_id"]
        expect(panel.get_by_role("link", name="Open exact private Run conversation")).to_have_attribute(
            "href", f"/workspaces/{wid}/conversations/{parent['conversation_id']}")

        def send(*args, **kwargs):
            network_calls.append(1)
            if outcome == "unknown":
                raise ProviderEgressError("PROVIDER_TIMEOUT", outcome_unknown=True)
            response = answer(model)
            if outcome == "input":
                response["choices"][0]["message"]["content"] = envelope(ask_for_region())
            return response

        result = dispatch_reserved_chat_run(worker, SecuritySettings(), wid, child["run_id"], send=send)
        assert result.state == ("unknown" if outcome == "unknown" else "completed")
        assert network_calls == [1]
        panel.get_by_role("button", name="Refresh Task and native Run").click()
        if outcome == "input":
            expect(panel.get_by_text(ask_for_region()["question"], exact=True)).to_be_visible()
            panel.get_by_role("textbox", name="Region").fill("North")
            panel.get_by_role("button", name="Review answer and next attempt quote").click()
            next_confirm = panel.get_by_role("button", name="Confirm answer and queue next attempt")
            expect(next_confirm).to_be_disabled()
            panel.get_by_role("checkbox").check()
            next_confirm.click()
            expect(next_confirm).to_have_count(0)
            assert api.get(path).json()["task_attempt"] == child["task_attempt"] + 1
        elif outcome == "unknown":
            expect(panel).to_contain_text("Reconcile the unknown outcome")
            expect(review).to_have_count(0)
            expect(panel.get_by_role("button", name="Request a new bounded attempt")).to_have_count(0)
        else:
            expect(panel).to_contain_text("Recorded response. Attach and independently review")
        assert not errors, errors
        record_property("writes", json.dumps([p.removeprefix(path) or "admit" for p, _ in writes]))
        record_property("provider_fixture_sends", len(network_calls))
        browser.close()
