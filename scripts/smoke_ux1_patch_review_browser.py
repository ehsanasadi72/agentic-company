"""An exact patch review is cleared after a conflict and a changed proposal."""

import argparse
import json

from playwright.sync_api import sync_playwright


MISSION = "00000000-0000-4000-8000-000000000981"


def reply(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": 390, "height": 844})
            posts, errors, reads = [], [], []
            current = [0]
            root = f"**/api/workspaces/{workspace_id}"
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: posts.append(request.post_data_json)
                    if request.method == "POST" and request.url.endswith("/patch-draft/accept") else None)
            page.route(root + "/capabilities", lambda route: reply(route, {
                "mode": "local", "role": "operator", "edit": True, "review": True, "manage": True,
                "operations": [{"method": "POST", "route": "/api/workspaces/{workspace_id}/missions/{mission_id}/patch-draft/accept"}]}))
            page.route(root + "/missions", lambda route: reply(route, [{
                "id": MISSION, "workspace_id": workspace_id, "objective": "Review exact code change",
                "state": "approved", "attempts": 1, "error_code": None, "proposal": None}]))
            page.route(root + f"/missions/{MISSION}/execution", lambda route: reply(route, None))
            page.route(root + "/checkouts", lambda route: reply(route, []))
            page.route(root + f"/missions/{MISSION}/tasks", lambda route: reply(route, []))
            page.route(root + "/organization/agents", lambda route: reply(route, []))
            page.route(root + "/organization/collaborations", lambda route: reply(route, []))

            def patch_status(route):
                reads.append(route.request.url)
                version = current[0]
                reply(route, {
                    "id": f"proposal-{version}", "workspace_id": workspace_id,
                    "mission_id": MISSION, "worktree_id": "tree-1", "file_path": "src/example.py",
                    "state": "proposed", "phase": "model", "error_code": None, "attempts": 1,
                    "preimage_sha256": "a" * 64, "proposed_sha256": ("b" if version == 0 else "c") * 64,
                    "original": "value = 1\n", "replacement": f"value = {version + 2}\n",
                    "rationale": "Bounded one-line change", "suggested_tests": ["pytest"]})

            page.route(root + f"/missions/{MISSION}/patch-draft", patch_status)
            page.route(root + f"/missions/{MISSION}/patch-draft/accept", lambda route: (
                current.__setitem__(0, 1), reply(route, {"detail": "Proposal changed"}, 409)))

            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/missions/{MISSION}", wait_until="networkidle")
            page.get_by_text("Proposed SHA:", exact=False).wait_for()
            review = page.get_by_role("checkbox", name="I reviewed the original and proposed code")
            review.check()
            page.get_by_role("button", name="Apply reviewed change", exact=False).click()
            page.get_by_text("Proposal changed", exact=False).wait_for()
            assert not review.is_checked()
            assert page.get_by_role("button", name="Apply reviewed change", exact=False).is_disabled()
            assert len(posts) == 1 and posts[0]["expected_proposal_sha256"] == "b" * 64
            page.get_by_role("button", name="Refresh code options").click()
            page.get_by_text("c" * 64, exact=False).wait_for()
            assert not page.get_by_role("checkbox", name="I reviewed the original and proposed code").is_checked()
            assert len(reads) >= 2 and len(posts) == 1 and not errors, (reads, posts, errors)
            assert not page.evaluate("document.documentElement.scrollWidth > innerWidth")
            print(json.dumps({"exact_patch_409": "pass", "stale_review_cleared": True,
                              "refresh_reads": len(reads), "accept_posts": len(posts), "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome)
