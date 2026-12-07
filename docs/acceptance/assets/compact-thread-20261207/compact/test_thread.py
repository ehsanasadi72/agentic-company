"""Measure compact private conversations without sending a provider request."""
import json
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright
import pytest

from smoke_workspace_assistant_browser import AGENT, CHAT, MESSAGE, PNG, STAMP, TASK, TURN, WORKSPACE

TITLE = "Inventory review " + "\u067e\u0631\u0648\u0698\u0647 " * 4 + "REQUEST" * 22
DRAFT = "Review the attached inventory.\nInspect the summary and sample.\nKeep this draft."
FILES = ["sample-with-" + "inventory-" * 8 + str(number) + ".png" for number in range(3)]


def supply(route, mode, writes):
    url = urlsplit(route.request.url)
    root = f"/api/workspaces/{WORKSPACE}"
    path = url.path.removeprefix(root)
    if route.request.method != "GET":
        writes.append((route.request.method, path))
        route.abort()
        return
    workspace = {"id": WORKSPACE, "name": "Example inventory", "blueprint_id": "company",
                 "description": "", "created_at": STAMP, "archived_at": STAMP if mode == "archived" else None}
    conversation = {"id": CHAT, "workspace_id": WORKSPACE, "agent_id": AGENT, "title": TITLE,
                    "created_at": STAMP, "visibility": "private", "assistant_mode": True}
    turn = {"id": TURN, "conversation_id": CHAT, "message_id": MESSAGE, "state": "blocked",
            "run_id": None, "blocked_reason": "MODEL_EXECUTION_UNAVAILABLE", "response_available": False,
            "created_at": STAMP, "grounding_state": None, "response_evidence": []}
    if mode == "task":
        turn["task_native_target"] = {"task_id": TASK, "mission_id": AGENT}
    message = {"id": MESSAGE, "conversation_id": CHAT, "sequence": 1, "role": "user",
               "content": "Review the inventory evidence.", "created_at": STAMP}
    editable = mode != "denied"
    if path == "/action-readiness":
        query = parse_qs(url.query)
        now = datetime.now(timezone.utc)
        route.fulfill(json={"schema_version": 1, "action": query["action"][0], "checks": [],
                            "scope": {"workspace_id": WORKSPACE, **{k: v[0] for k, v in query.items() if k != "action"}},
                            "supported": True, "authorization": "allowed" if editable else "denied",
                            "readiness": "ready" if editable else "blocked", "observed_at": now.isoformat(),
                            "stale_after": (now + timedelta(seconds=30)).isoformat(), "preflight_kind": None})
        return
    if path.endswith("/readiness"):
        route.fulfill(json={"ready": True, "history_state": "available", "context_sha256": "a" * 64,
                            "capacity_revision": 1, "price_revision": 2, "max_reservation_microcredits": 1000,
                            "reservation_currency": "codex_credit"})
        return
    data = {
        "/api/auth/session": {"mode": "local", "authenticated": True, "platform_admin": editable, "identity_id": "review-fixture"},
        "/api/workspaces": [workspace], "/api/blueprints": [], "/missions": [],
        "/capabilities": {"mode": "local", "role": "operator" if editable else "viewer",
                          "edit": editable, "manage": editable, "review": editable,
                          "operations": [{"method": "POST", "route": root + p} for p in ("/assistant/requests", "/artifacts")] if editable else []},
        "/assistant/settings": {"agent_id": None, "version": 0},
        "/organization/teams": [], "/organization/relations": [],
        "/organization/agents": [{"id": AGENT, "name": "Inventory agent", "enabled": True}],
        "/conversations": {"items": [conversation], "next_cursor": None},
        f"/conversations/{CHAT}": conversation,
        f"/conversations/{CHAT}/messages": {"items": [message], "next_cursor": None},
        f"/conversations/{CHAT}/turns": {"items": [turn], "next_cursor": None},
        f"/assistant/conversations/{CHAT}/activity": {"events": [], "repairs": [], "history_limited": False, "latest_request": None},
    }
    route.fulfill(json=data.get(path, {"items": [], "total": 0, "next_cursor": None}))


GEOMETRY = """() => {
    const panel=document.querySelector('.conversation-content'), transcript=document.querySelector('.conversation-transcript');
    const active=document.activeElement, rect=active.getBoundingClientRect();
    const target=document.elementFromPoint(rect.x+rect.width/2, rect.y+rect.height/2);
    return {width:innerWidth,height:innerHeight,documentWidth:document.documentElement.scrollWidth,
        viewportHeight:visualViewport.height,windowTop:scrollY,panelHeight:panel.clientHeight,
        panelScroll:panel.scrollHeight,panelTop:panel.scrollTop,transcriptHeight:transcript.clientHeight,
        active:active.id||active.tagName,activeHit:active.contains(target),hit:target?.tagName,
        hitClass:target?.className,activeBox:rect.toJSON(),resizeEvents:window.fixtureResizes};
}"""


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("mode", ["edit", "archived", "denied", "task"])
def test_compact_conversation(mode, theme, record_property):
    writes, errors = [], []
    base = os.environ.get("COMPACT_PREVIEW", "http://127.0.0.1:46143")
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": 390, "height": 844}, color_scheme=theme)
        page.add_init_script("window.fixtureResizes=0;visualViewport.addEventListener('resize',()=>window.fixtureResizes++);")
        page.route("**/api/**", lambda route: supply(route, mode, writes))
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.goto(f"{base}/workspaces/{WORKSPACE}/assistant/{CHAT}", wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name=TITLE, exact=True)).to_be_visible()
        transcript = page.locator('.conversation-transcript')
        expect(transcript).to_contain_text("Review the inventory evidence.")
        field = page.get_by_label("Message the Assistant")
        send = page.get_by_role("button", name="Save request", exact=True)
        snapshots, misses = [], []
        if mode == "edit":
            field.fill(DRAFT)
            page.locator(".assistant-composer input[type=file]").set_input_files(
                [{"name": name, "mimeType": "image/png", "buffer": PNG} for name in FILES])
            expect(page.get_by_role("button", name="Remove " + FILES[-1], exact=True)).to_be_visible()
            field.focus()
        for height in (844, 440, 300, 844):
            page.set_viewport_size({"width": 390, "height": height})
            page.evaluate("() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            result = page.evaluate(GEOMETRY)
            snapshots.append(result)
            record_property("geometry", json.dumps(result))
            assert result["documentWidth"] <= result["width"], result
            assert 0 < result["transcriptHeight"] and result["panelHeight"] <= result["height"], result
            if mode == "edit":
                expect(field).to_be_focused()
                expect(field).to_have_value(DRAFT)
                for name in FILES:
                    expect(page.get_by_role("button", name="Remove " + name, exact=True)).to_have_count(1)
                if height == 300:
                    for control in [field, *(page.get_by_role("button", name="Remove " + n, exact=True) for n in FILES), send]:
                        control.focus()
                        control.scroll_into_view_if_needed()
                        metrics = page.evaluate(GEOMETRY)
                        record_property("focus_hit", json.dumps(metrics))
                        if not metrics["activeHit"]:
                            misses.append(metrics)
                            if os.getenv("COMPACT_SCREENSHOTS"):
                                directory = Path(os.environ["COMPACT_SCREENSHOTS"])
                                directory.mkdir(exist_ok=True, parents=True)
                                page.screenshot(path=str(directory / f"{mode}-{theme}-300-miss-{len(misses)}.png"))
                    field.focus()
            elif mode == "task":
                expect(send).to_have_count(0)
                expect(page.get_by_role("link", name="Task detail", exact=True)).to_have_attribute("href", f"/workspaces/{WORKSPACE}/missions/{AGENT}/tasks/{TASK}")
            elif mode == "denied":
                expect(field).to_be_disabled()
                expect(send).to_have_count(0)
            else:
                expect(send).to_be_disabled()
            if height == 440 and os.getenv("COMPACT_SCREENSHOTS"):
                directory = Path(os.environ["COMPACT_SCREENSHOTS"])
                directory.mkdir(exist_ok=True, parents=True)
                page.screenshot(path=str(directory / f"{mode}-{theme}-390x440.png"))
        assert snapshots[-1]["resizeEvents"] >= 3, snapshots
        if mode == "edit":
            # Use two quiet samples after the layout settles to catch continuing adjustments.
            page.wait_for_timeout(200)
            before = page.evaluate(GEOMETRY)
            page.wait_for_timeout(300)
            assert page.evaluate(GEOMETRY) == before
            expect(page.locator(".assistant-request-status")).to_contain_text("Review the model quote")
        assert not errors and not writes, (errors, writes)
        assert not misses, json.dumps(misses)
        browser.close()
