"""Drive the compiled Work view against the disposable API through in-process transport."""
import mimetypes
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
import pytest

from agentic_company.chat_dispatch import dispatch_reserved_chat_run
from agentic_company.oidc import SecuritySettings
from test_chat_tool_dispatch import answer
from test_model_connections import master_key  # noqa: F401
from test_native_decisions import ask_for_region, envelope
from test_task_native_execution import native_task, start_task  # noqa: F401


@pytest.mark.parametrize("width,height", [(1366, 768), (390, 844)])
def test_work_quotes_then_confirms_answer(native_task, width, height):
    client, factory, models, wid, task_url, task, _, model = native_task
    path = task_url + "/native-run"
    _, parent = start_task(client, factory, wid, path, task)
    response = answer(model)
    response["choices"][0]["message"]["content"] = envelope(ask_for_region())
    result = dispatch_reserved_chat_run(models, SecuritySettings(), wid, parent["run_id"],
                                        send=lambda *_args, **_kwargs: response)
    assert result.state == "completed"
    dist = Path("apps/web/dist").resolve(strict=True)
    origin = "http://127.0.0.1:39271"
    writes = []

    def transport(route):
        req = route.request
        url = urlsplit(req.url)
        if url.scheme + "://" + url.netloc != origin:
            route.abort()
            return
        if url.path.startswith("/api/"):
            if req.method != "GET":
                assert req.method == "POST" and url.path in {path, path + "/quote"}
                writes.append(url.path)
            reply = client.request(req.method, url.path + ("?" + url.query if url.query else ""),
                                   content=req.post_data_buffer, headers={"content-type": "application/json"})
            route.fulfill(status=reply.status_code, content_type=reply.headers.get("content-type"),
                          body=reply.content)
            return
        asset = (dist / url.path.lstrip("/")).resolve()
        assert asset.is_relative_to(dist)
        if not asset.is_file():
            assert req.is_navigation_request()
            asset = dist / "index.html"
        route.fulfill(path=asset, content_type=mimetypes.guess_type(str(asset))[0])

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
        page.route("**/*", transport)
        page.goto(origin + f"/workspaces/{wid}/conversations/{parent['conversation_id']}")
        target = page.get_by_role("link", name="Open Task to review and answer")
        expect(target).to_have_attribute("href", task_url.removeprefix("/api"))
        target.click()
        panel = page.get_by_role("region", name="Native Task execution")
        expect(panel.get_by_text(ask_for_region()["question"], exact=True)).to_be_visible()
        expect(panel.get_by_text("Attach", exact=True)).to_have_count(0)
        panel.get_by_role("textbox", name="Region").fill("North")
        panel.get_by_role("button", name="Review answer and next attempt quote").click()
        confirm = panel.get_by_role("button", name="Confirm answer and queue next attempt")
        expect(confirm).to_be_disabled()
        assert writes == [path + "/quote"]
        expected_writes = [path + "/quote"]
        if width == 390:
            page.evaluate("window.dispatchEvent(new Event('agentic_company:permissions-refresh'))")
            expect(confirm).to_have_count(0)
            assert writes == expected_writes
            page.reload()
            panel.get_by_role("textbox", name="Region").fill("North")
            panel.get_by_role("button", name="Review answer and next attempt quote").click()
            expect(confirm).to_be_disabled()
            expected_writes.append(path + "/quote")
        panel.get_by_role("checkbox").check()
        confirm.click()
        expect(confirm).to_have_count(0)
        assert writes == [*expected_writes, path]
        browser.close()
    assert client.get(path).json()["run_id"] != parent["run_id"]
