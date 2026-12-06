"""Normal Work detail through the production frontend and a disposable Local API."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
from uuid import uuid4

from smoke_workspace_journeys_browser import LocalAPI, isolated_environment, loopback_sockets, preview_server
from smoke_workspace_recovery_browser import source_provenance
from unittest.mock import patch
from urllib.parse import urlparse
import os

def run(args):
    from playwright.sync_api import expect, sync_playwright

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    report = {"source": source_provenance(), "fixture": "disposable-local-discussion-v1"}
    with tempfile.TemporaryDirectory(prefix="discussion-browser-") as tmp:
        root = Path(tmp)
        violations = []
        with patch.dict(os.environ, isolated_environment(root), clear=True), loopback_sockets(violations):
            server = LocalAPI(root)
            server.start()
            try:
                workspace = server.request("POST", "/api/workspaces", {"name": "Sample inventory studio", "blueprint_id": "blank"})
                wid = workspace["id"]
                resource = f"/api/workspaces/{wid}"
                task = server.request("POST", resource + "/manual-tasks", {
                    "request_id": str(uuid4()), "title": "Check sample inventory", "expected_result": "Count the sample items."})
                tid = task["id"]
                discussion = resource + f"/tasks/{tid}/discussion"
                with preview_server(server, out, args.port) as origin, sync_playwright() as runtime:
                    browser = runtime.chromium.launch(executable_path=args.chrome)
                    report["chromium"] = browser.version
                    report["checks"] = []
                    for width, height in [(1366, 768), (390, 900)]:
                        page = browser.new_page(viewport={"width": width, "height": height}, service_workers="block")
                        page.on("pageerror", lambda error: violations.append(str(error)))
                        page.route("**/*", lambda route: route.continue_() if route.request.url.startswith(origin + "/")
                                   else (violations.append("External request blocked"), route.abort()))
                        page.goto(origin + f"/workspaces/{wid}/tasks/{tid}", wait_until="networkidle")
                        panel = page.get_by_role("region", name="Human task discussion")
                        body = panel.get_by_label("Add a human comment")
                        note = f"Sample fixture comment at {width} pixels"
                        body.fill(note)
                        attachment = panel.get_by_label("Shared artifact ID (optional)")
                        attachment.fill(str(uuid4()))
                        submit = panel.get_by_role("button", name="Post comment", exact=True)
                        with page.expect_response(lambda item: urlparse(item.url).path == discussion and
                                                  item.request.method == "POST") as failure:
                            submit.click()
                        assert failure.value.status == 404
                        expect(panel.get_by_text("Artifact not found", exact=False)).to_be_visible()
                        expect(body).to_have_value(note)
                        expect(submit).to_be_enabled()
                        attachment.fill("")
                        with page.expect_response(lambda item: urlparse(item.url).path == discussion and
                                                  item.request.method == "POST") as success:
                            submit.click()
                        assert success.value.status == 201
                        expect(panel.get_by_text(note, exact=True)).to_be_visible()
                        expect(body).to_have_value("")
                        assert any(comment["body"] == note for comment in server.read(discussion)["items"])
                        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")
                        screenshot = page.screenshot(full_page=True, path=out / f"task-discussion-{width}.png")
                        report["checks"].append({"viewport": [width, height], "initial_mutation": 404,
                            "corrected_mutation": 201, "persisted": True, "draft_preserved": True,
                            "screenshot_sha256": hashlib.sha256(screenshot).hexdigest()})
                        page.close()
                    browser.close()
            finally:
                server.stop()
    assert not violations, violations
    (out / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--port", type=int, default=5259)
    parser.add_argument("--chrome")
    run(parser.parse_args())
