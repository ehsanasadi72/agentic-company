"""Check that scoped lists hide prior records when a later read fails."""

import argparse
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

from smoke_workspace_recovery_browser import WORKSPACE, preview_origin
from ux1_responsive_fixtures import install, records_for


def run(base_url: str, workspace_id: str, chrome: str, output: Path | None = None) -> None:
    scenarios = (
        ("projects", "projects?*", {"items": [{"id": "p-fixture", "name": "Private project fixture", "description": "Fixture", "status": "active"}], "next_cursor": None}, "Private project fixture", "Refresh", None),
        ("goals", "goals?*", {"items": [{"id": "g-fixture", "title": "Private goal fixture", "metric_name": "Rate", "baseline_value": "2.50", "target_value": "1.25", "metric_unit": "%", "status": "active", "horizon_on": "2027-01-01"}], "next_cursor": None}, "Private goal fixture", "Refresh", None),
        ("knowledge", "knowledge/sources", {"items": [{"id": "k-fixture", "title": "Private source fixture", "current_revision": 1, "visibility": "private"}], "next_cursor": None}, "Private source fixture", "Refresh", None),
        ("knowledge", "memory", {"items": [{"id": "m-fixture", "kind": "fact", "current_revision": 1, "expired": False, "visibility": "private"}], "next_cursor": None}, "fact · v1 · private", "Refresh", "Memory"),
    )
    screenshots = []
    if output is not None:
        expected_origin = preview_origin(base_url)
        if workspace_id != WORKSPACE:
            raise ValueError("A synthetic Workspace is required when retaining screenshots.")
        output.mkdir(parents=True, mode=0o700, exist_ok=False)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            for tab, path, payload, label, refresh_label, section in scenarios:
                page = browser.new_page(viewport={"width": 390, "height": 844}, service_workers="block")
                writes, errors, calls = [], [], [0]
                unavailable = [False]
                page.on("request", lambda request: writes.append(request.url) if request.method != "GET" else None)
                page.on("pageerror", lambda error: errors.append(str(error)))

                def list_response(route):
                    calls[0] += 1
                    if not unavailable[0]:
                        route.fulfill(status=200, content_type="application/json", body=json.dumps(payload))
                    else:
                        route.fulfill(status=503, content_type="application/json", body='{"detail":"Unavailable"}')

                unexpected = []
                if output is not None:
                    records = records_for(workspace_id)
                    records["memory"] = {"items": [], "next_cursor": None}
                    records["routines"] = {"items": [], "next_before": None}
                    unexpected = install(page, workspace_id, records=records, workspace_name="Scoped list fixture",
                                         operating_model="team")
                page.route(f"**/api/workspaces/{workspace_id}/{path}", list_response)
                pending_details = []
                delay_detail = [False]
                if section == "Memory":
                    detail_path = f"**/api/workspaces/{workspace_id}/memory/m-fixture"
                    memory = {**payload["items"][0], "revision": 1, "version": 1, "expires_at": None,
                              "content": "Synthetic saved memory detail", "confidence_basis": "self_reported"}

                    def memory_response(route):
                        if delay_detail[0]:
                            pending_details.append(route)
                        else:
                            route.fulfill(json=memory)

                    page.route(detail_path, memory_response)
                if output is not None:
                    def only_fixture_reads(route):
                        parsed = urlparse(route.request.url)
                        origin = (parsed.scheme, parsed.hostname,
                                  parsed.port or (443 if parsed.scheme == "https" else 80))
                        asset = re.fullmatch(r"/assets/[A-Za-z0-9_.-]+\.(?:js|css|woff2|svg|png|webp|ico)", parsed.path)
                        allowed_path = (parsed.path.startswith("/api/") or asset or
                                        parsed.path in (f"/workspaces/{workspace_id}/{tab}",
                                                        "/agentic-company.svg", "/favicon.ico"))
                        if (route.request.method != "GET" or origin != expected_origin or
                                parsed.username is not None or not allowed_path):
                            unexpected.append(f"{route.request.method} {parsed.path}")
                            route.abort("blockedbyclient")
                            return
                        route.fallback()

                    page.route("**/*", only_fixture_reads)
                page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/{tab}", wait_until="networkidle")
                if section:
                    page.get_by_role("button", name=section, exact=True).click()
                page.get_by_text(label, exact=False).first.wait_for()
                scope = page.locator(".memory-panel" if section else ".knowledge-panel" if tab == "knowledge" else ".projects-panel" if tab == "projects" else ".goals-panel")
                if section == "Memory":
                    note = scope.get_by_role("button", name=re.compile(re.escape(label)))
                    note.click()
                    scope.get_by_text(memory["content"], exact=True).wait_for()
                unavailable[0] = True
                scope.get_by_role("button", name=refresh_label, exact=True).first.click()
                scope.get_by_role("alert").first.wait_for()
                assert scope.get_by_text(label, exact=False).count() == 0, (tab, section)
                if section == "Memory":
                    scope.get_by_text("Memories could not be loaded. Refresh to try again.", exact=True).wait_for()
                    assert scope.get_by_text("No memories saved yet", exact=True).count() == 0
                    assert scope.get_by_text(memory["content"], exact=True).count() == 0
                assert calls[0] >= 2 and not writes and not errors and not unexpected, unexpected
                assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
                if output is not None:
                    file = output / f"{section.lower() if section else tab}-unavailable.png"
                    content = scope.screenshot(animations="disabled")
                    file.touch(mode=0o600, exist_ok=False)
                    file.write_bytes(content)
                    screenshots.append({"file": file.name, "sha256": hashlib.sha256(content).hexdigest()})
                    assert not unexpected, unexpected
                if section == "Memory":
                    unavailable[0] = False
                    scope.get_by_role("button", name=refresh_label, exact=True).first.click()
                    note.click()
                    scope.get_by_text(memory["content"], exact=True).wait_for()
                    delay_detail[0] = True
                    with page.expect_request(detail_path):
                        note.click()
                    payload["items"] = []
                    scope.get_by_role("button", name=refresh_label, exact=True).first.click()
                    scope.get_by_text("No memories saved yet", exact=True).wait_for()
                    assert len(pending_details) == 1
                    with page.expect_event("requestfinished", predicate=lambda request:
                                           urlparse(request.url).path.endswith("/memory/m-fixture")):
                        pending_details.pop().fulfill(json={**memory, "content": "Delayed synthetic memory detail"})
                    page.evaluate("new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
                    assert scope.get_by_text(memory["content"], exact=True).count() == 0
                    assert scope.get_by_text("Delayed synthetic memory detail", exact=True).count() == 0
                    assert scope.get_by_role("alert").count() == 0 and not writes and not errors and not unexpected
                page.close()
            result = {"scoped_list_error_states": 4, "memory_empty_after_success_only": True,
                      "stale_memory_details_visible_after_refresh": 0,
                      "stale_records_visible": 0, "writes": 0, "pageerrors": 0}
            if output is not None:
                report = {**result, "browser_version": browser.version, "viewport": {"width": 390, "height": 844},
                          "fixture": "read-only-synthetic", "screenshots": screenshots}
                report_file = output / "report.json"
                report_file.touch(mode=0o600, exist_ok=False)
                report_file.write_text(json.dumps(report, indent=2) + "\n")
            print(json.dumps(result))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    parser.add_argument("--output", type=Path, help="Record the synthetic failure states in a new directory")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome, args.output)
