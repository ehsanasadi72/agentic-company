"""Loopback built React fixture for explicit Task source and return decisions."""

from functools import partial
from hashlib import sha256
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import argparse
import json
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlparse
from uuid import UUID

from playwright.sync_api import expect, sync_playwright

from smoke_workspace_recovery_browser import WORKSPACE, recovery_records
from ux1_responsive_fixtures import MISSION, STAMP, TASK, SPECIALIST, install

CHILD = "402f39b5-31cb-4c64-9992-f97a9d57d183"
TURN = "820706d0-5983-46cf-86e4-209e0ae06000"
DOC = "16d4e5e3-7d83-4485-a1da-9c9ae2f094a0"
COLLAB = "5ba9ca86-ebdc-4276-b9dc-b4d3bbfc37a3"
CONTENT = "The selected fixture has one confirmed evidence item."
DIGEST = sha256(CONTENT.encode()).hexdigest()
SIZE = len(CONTENT.encode())
PREFIX = f"/api/workspaces/{WORKSPACE}/"
MISSION_KEY = f"missions/{MISSION}"
DOCS = MISSION_KEY + "/documents"
INTERACTIONS = f"{MISSION_KEY}/tasks/{TASK}/interactions"
RETURNS = INTERACTIONS + f"/{COLLAB}/document-return"
PARENT_ROUTE = f"/workspaces/{WORKSPACE}/{MISSION_KEY}/tasks/{TASK}"
CHILD_ROUTE = f"/workspaces/{WORKSPACE}/{MISSION_KEY}/tasks/{CHILD}"


class Preview(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/workspaces/"):
            self.path = "/index.html"
        super().do_GET()

    def log_message(self, *_args):
        return


def run(browser, url, width, height, theme, output):
    page = browser.new_page(viewport={"width": width, "height": height}, color_scheme=theme)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    records = recovery_records()
    records["capabilities"]["operations"] = [
        {"method": "POST", "route": "/api/workspaces/{workspace_id}/missions/{mission_id}/documents"},
        {"method": "POST", "route": "/api/workspaces/{wid}/missions/{mid}/tasks/{tid}/interactions/{collaboration_id}/document-return"},
    ]
    records[f"work-inbox/{CHILD}/tags"] = {"tags": []}
    parent = records[f"{MISSION_KEY}/tasks"][0]
    parent.update(title="Parent investigation", state="active", readiness="active", version=4,
                  consultation_id=None, consultation_state=None, waiting_for_delegated_child_ids=[CHILD])
    child = dict(parent, id=CHILD, title="Child investigation", version=3, owner_agent_id=SPECIALIST,
                 waiting_for_delegated_child_ids=[])
    records[f"{MISSION_KEY}/tasks"] = [parent, child]
    empty = {"items": [], "partial": False, "next_cursor": None}
    records[DOCS] = empty
    records[f"{MISSION_KEY}/tasks/{CHILD}/functional-qa"] = None
    records[f"{MISSION_KEY}/tasks/{CHILD}/develop"] = None
    for task in (parent, child):
        records[f"{MISSION_KEY}/tasks/{task['id']}/native-run"] = None
    unexpected = install(page, WORKSPACE, records=records)
    receipt = {"evidence_kind": "reviewed_document", "child_task_id": CHILD, "evidence_ref_id": DOC,
               "evidence_sha256": DIGEST, "document_revision": 1, "review_version": 1,
               "receipt_sha256": "1" * 64, "generation": 1, "release_ready": False}
    document = {"id": DOC, "workspace_id": WORKSPACE, "mission_id": MISSION, "task_id": CHILD,
                "title": "Synthetic findings", "filename": "findings.md", "revision": 1, "review_version": 1,
                "content_sha256": DIGEST, "size_bytes": SIZE, "created_at": STAMP, "visibility": "workspace",
                "media_type": "text/markdown", "availability": "available", "content_url": None,
                "latest_review": {"decision": "accepted", "review_version": 1, "feedback": ""}}
    source = {"turn_id": TURN, "response_sha256": DIGEST, "size_bytes": SIZE, "preview": CONTENT,
              "created_at": STAMP, "task_delivery": True, "task_version": 3, "task_attempt": 1}
    link = {"kind": "delegate", "task_id": TASK, "child_task_id": CHILD, "collaboration_id": COLLAB,
            "to_agent_id": SPECIALIST, "request_state": "accepted", "state": "child_created"}
    recorded = {"attach": [], "return": []}
    phases = {"bad_preview": True}

    def respond(route):
        parsed = urlparse(route.request.url)
        path, method, params = parsed.path.removeprefix(PREFIX), route.request.method, parse_qs(parsed.query)
        if path == DOCS and method == "POST":
            body = route.request.post_data_json
            assert body["task_id"] == CHILD and body["turn_id"] == TURN and body["expected_task_version"] == 3
            assert body["confirm_task_delivery"] and body["confirm_workspace_visibility"]
            assert body["expected_response_sha256"] == DIGEST
            UUID(body["request_id"])
            recorded["attach"].append(body)
            route.fulfill(status=201, json=document)
        elif path == DOCS and method == "GET":
            will_show = recorded["attach"] and params.get("task_id") == [CHILD]
            route.fulfill(json={**empty, "items": [document] if will_show else []})
        elif path == DOCS + "/sources" and method == "GET":
            assert params["task_id"] == [CHILD]
            route.fulfill(json={**empty, "items": [source]})
        elif path == DOCS + "/sources/" + TURN and method == "GET":
            assert params["task_id"] == [CHILD] and params["expected_task_version"] == ["3"]
            assert params["sha256"] == [DIGEST]
            content = CONTENT + "?" if phases["bad_preview"] else CONTENT
            route.fulfill(json={**source, "content": content})
        elif path == DOCS + "/" + DOC and method == "GET":
            route.fulfill(json=document)
        elif path == DOCS + "/" + DOC + "/preview" and method == "GET":
            route.fulfill(json={"output_id": DOC, "revision": 1, "sha256": DIGEST,
                                "size_bytes": SIZE, "content": CONTENT})
        elif path == INTERACTIONS and method == "GET":
            current = (dict(link, state="returned", return_status="verified", child_return=receipt)
                       if recorded["return"] else link)
            route.fulfill(json=[current])
        elif path == RETURNS and method == "POST":
            body = route.request.post_data_json
            UUID(body["request_id"])
            assert {key: value for key, value in body.items() if key != "request_id"} == {
                "parent_version": 4, "child_version": 3, "output_id": DOC,
                "expected_revision": 1, "expected_review_version": 1, "expected_sha256": DIGEST, "confirm": True}
            recorded["return"].append(body)
            route.fulfill(status=201, json=receipt)
        else:
            route.fallback()

    page.route("**/api/**", respond)
    page.goto(url + CHILD_ROUTE)
    source_details = page.get_by_text("Create a document from a settled native response", exact=True)
    source_details.focus()
    source_details.press("Enter")
    page.get_by_role("button", name="Find eligible responses").click()
    page.get_by_label("Source response").select_option(TURN)
    page.get_by_label("Document title").fill("Synthetic findings")
    page.get_by_label("Visibility", exact=False).select_option("workspace")
    save = page.get_by_role("button", name="Save exact document revision")
    inspect = page.get_by_role("button", name="Inspect full response")
    expect(save).to_be_disabled()
    inspect.click()
    expect(page.get_by_text("Response does not match the recorded bytes.")).to_be_visible()
    expect(save).to_be_disabled()
    phases["bad_preview"] = False
    inspect.click()
    page.get_by_label("Attach this exact response to Task attempt", exact=False).check()
    page.get_by_label("I reviewed the exact response", exact=False).check()
    save.click()
    expect(page.get_by_role("button", name="Synthetic findings", exact=False)).to_be_visible()
    assert len(recorded["attach"]) == 1
    page.screenshot(path=output / f"{width}-{theme}-attachment.png", full_page=True)

    page.goto(url + PARENT_ROUTE)
    page.get_by_role("button", name="Relations", exact=True).click()
    page.get_by_role("button", name="Show delegation returns").click()
    page.get_by_text("Return a reviewed child document", exact=True).click()
    page.get_by_role("button", name="Find reviewed documents").click()
    page.get_by_label("Exact reviewed document").select_option(DOC)
    done = page.get_by_role("button", name="Record document return")
    expect(done).to_be_disabled()
    page.get_by_role("button", name="Inspect exact document").click()
    page.get_by_label("Return this exact document", exact=False).check()
    done.click()
    expect(page.get_by_role("button", name="Show delegation returns")).to_be_visible()
    page.get_by_role("button", name="Show delegation returns").click()
    exact = page.get_by_role("link", name="Open returned document revision 1")
    expect(exact).to_have_attribute("href", CHILD_ROUTE + "?document=" + DOC)
    assert page.get_by_role("button", name="Use this return for parent consultation").count() == 0
    assert len(recorded["return"]) == 1 and not errors and not unexpected, (errors, unexpected)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=output / f"{width}-{theme}-return.png", full_page=True)
    page.close()
    return {"width": width, "height": height, "theme": theme, "attach_post": 1, "return_post": 1,
            "invalid_preview_rejected": True, "exact_deep_link": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, required=True)
    parser.add_argument("--chrome", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not (args.dist / "index.html").is_file() or not args.chrome.is_file():
        parser.error("Provide the production Web build and installed Chromium executable")
    args.output.mkdir(parents=True, exist_ok=True)
    handler = partial(Preview, directory=str(args.dist.resolve()))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base_url = f"http://127.0.0.1:{server.server_port}"
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(executable_path=args.chrome, headless=True,
                                                       args=["--no-sandbox"])
                results = [run(browser, base_url, width, height, theme, args.output)
                           for width, height in ((1366, 768), (390, 844)) for theme in ("light", "dark")]
                report = {"browser": browser.version, "cases": results}
                (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()
