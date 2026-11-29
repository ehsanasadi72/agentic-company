"""Task review conflict preserves feedback and refreshes version; inbox filters survive detail."""

import argparse
import json
from datetime import datetime, timezone

from playwright.sync_api import sync_playwright


MISSION = "00000000-0000-4000-8000-000000000796"
TASK = "00000000-0000-4000-8000-000000000797"
AGENT = "00000000-0000-4000-8000-000000000798"


def reply(route, body, status=200):
    route.fulfill(status=status, content_type="application/json", body=json.dumps(body))


def run(base_url: str, workspace_id: str, chrome: str, width: int, scenario: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        try:
            page = browser.new_page(viewport={"width": width, "height": 844})
            if scenario == 'qa-poll':
                page.clock.install(time=datetime(2026, 11, 17, 12, tzinfo=timezone.utc))
            posts, errors, inbox_reads, task_reads = [], [], [], []
            qa_reads = []
            conflicted = [False]
            page.on("request", lambda request: posts.append(request.url) if request.method != "GET" else None)
            page.on("pageerror", lambda error: errors.append(str(error)))
            root = f"**/api/workspaces/{workspace_id}"
            page.route(root + "/capabilities", lambda route: reply(route, {"mode": "local", "role": "operator", "edit": True, "review": True, "manage": True,
                "operations": [{"method": "POST", "route": "/api/workspaces/{workspace_id}/missions/{mission_id}/tasks/{task_id}/review"}]}))
            page.route(root + "/work-inbox*", lambda route: (inbox_reads.append(route.request.url), reply(route, {"items": [{
                "id": TASK, "kind": "mission", "mission_id": MISSION, "title": "Review catalog Task — Stock review SKU-EXTREMELY-LONG-UNBROKEN-12345678901234567890",
                "expected_result": "Catalog result must be reviewed", "state": "review_ready", "owner_agent_id": AGENT,
                "owner_type": "agent", "owner_is_current_user": False, "priority": "normal", "due_on": None,
                "created_at": "2026-01-01T00:00:00Z"}], "next_cursor": None})))
            mission = {"id": MISSION, "workspace_id": workspace_id, "objective": "Review catalog",
                       "state": "approved", "attempts": 1, "error_code": None, "proposal": None}
            page.route(root + "/missions", lambda route: reply(route, [mission]))
            profile = {"id": AGENT, "workspace_id": workspace_id, "name": "Catalog Agent", "role": "Manager",
                       "enabled": True, "capabilities": ["catalog"], "skills": [], "model_profile": None, "version": 1}
            page.route(root + "/organization/agents", lambda route: reply(route, [profile]))
            page.route(root + "/organization/collaborations", lambda route: reply(route, [] if scenario == 'missing-evidence' else [
                {"id": "consultation-1", "mission_id": MISSION, "parent_id": None,
                 "from_agent_id": AGENT, "to_agent_id": "specialist-1", "kind": "consult",
                 "purpose": "Inspect catalog", "expected_result": "Grounded source advice",
                 "state": "completed", "response": "Recorded evidence for SKU-123: reconcile the stock count.", "hops": 1},
                {"id": "unrelated-consultation", "mission_id": MISSION, "parent_id": None,
                 "from_agent_id": AGENT, "to_agent_id": "specialist-1", "kind": "consult",
                 "purpose": "Other work", "expected_result": "Other advice", "state": "completed",
                 "response": "Unrelated evidence must not be selected", "hops": 1}]))
            task = {"id": TASK, "workspace_id": workspace_id, "mission_id": MISSION, "plan_sha256": "a" * 64,
                    "task_key": "catalog-1", "title": "Review catalog Task — Stock review SKU-EXTREMELY-LONG-UNBROKEN-12345678901234567890", "expected_result": "Catalog result must be reviewed https://example.invalid/products/long-unbroken-reference-12345678901234567890",
                    "required_capabilities": ["catalog"], "owner_agent_id": AGENT, "state": "reviewed" if scenario == 'reviewed' else "review_ready",
                    "readiness": "review_ready", "attempts": 1, "attempt_limit": 3,
                    "prerequisite_ids": [], "waiting_for_ids": [], "waiting_for_delegated_child_ids": [],
                    "evidence_kind": "consultation", "evidence_ref_id": "consultation-1", "evidence_sha256": "b" * 64,
                    "review_note": None, "review_level": "advisory_only", "consultation_id": None,
                    "consultation_state": None, "created_at": "2026-01-01T00:00:00Z"}

            def tasks(route):
                task_reads.append(route.request.url)
                if conflicted[0] and scenario == 'forbidden':
                    reply(route, {"detail": "Task access forbidden"}, 403)
                    return
                if conflicted[0] and scenario == 'changes':
                    reply(route, [{**task, "version": 2, "state": "needs_changes", "review_note": "Please check source evidence before accepting."}])
                    return
                reply(route, [{**task, "version": 2 if conflicted[0] else 1}])

            page.route(root + f"/missions/{MISSION}/tasks", tasks)
            page.route(root + f"/missions/{MISSION}/tasks/{TASK}/develop", lambda route: (qa_reads.append(route.request.url), reply(route, {
                'task_id': 'another-task' if scenario == 'qa-mismatch' else TASK, 'state': 'execution_interrupted', 'patch_id': 'fixture-patch-1',
                'patch_state': 'accepted', 'execution_id': 'fixture-execution-1', 'execution_state': 'interrupted',
                'static_qa_state': None, 'functional_tests': 'not_run', 'functional_qa': None,
                'release_ready': False, 'error_code': 'EXECUTION_OUTCOME_UNKNOWN'} if scenario in ('unknown-execution','qa-mismatch') else {
                    'task_id': TASK, 'state': 'patch_pending', 'execution_id': None,
                    'static_qa_state': None, 'functional_tests': 'not_run', 'functional_qa': None,
                    'release_ready': False} if scenario == 'qa-poll' else None)))
            page.route(root + f"/missions/{MISSION}/tasks/{TASK}/functional-qa", lambda route: reply(route, None))
            def review(route):
                assert route.request.post_data_json['expected_version'] == 1
                assert route.request.post_data_json['decision'] == ('changes_required' if scenario == 'changes' else 'accepted')
                conflicted[0] = True
                reply(route, {"detail": "Task version changed" if scenario == 'conflict' else "Task access forbidden"},
                      409 if scenario == 'conflict' else 403 if scenario == 'forbidden' else 200)

            page.route(root + f"/missions/{MISSION}/tasks/{TASK}/review", review)
            page.goto(f"{base_url.rstrip('/')}/workspaces/{workspace_id}/tasks", wait_until="networkidle")
            filters = page.get_by_role("button", name="Filters", exact=True)
            if filters.is_visible() and filters.get_attribute("aria-expanded") == "false":
                filters.click()
            page.get_by_label("Task type").select_option("mission")
            page.locator(".work-inbox-filters select").nth(1).select_option("agent")
            page.get_by_role("button", name="Apply", exact=True).click()
            page.get_by_role("link", name="Review catalog Task").first.click()
            page.get_by_role("button", name="Evidence", exact=True).click()
            assert page.get_by_text("Pinned revision").count() == 1
            assert page.get_by_text("Recorded evidence for SKU-123:", exact=False).count() == (0 if scenario == 'missing-evidence' else 1)
            assert page.get_by_text("Unrelated evidence must not be selected").count() == 0
            if scenario == 'qa-mismatch':
                page.get_by_text('Task QA status unavailable.', exact=False).wait_for()
                assert page.get_by_text('fixture-patch-1', exact=True).count() == 0
                assert page.get_by_text('Recorded code references', exact=True).count() == 0
                assert not posts and not errors
                print(json.dumps({'scenario': scenario, 'foreign_evidence_hidden': True, 'review_posts': 0}))
                return
            if scenario == 'reviewed':
                page.get_by_text('Advice reviewed; no release authorization', exact=True).wait_for()
                page.get_by_text('Functional tests: not run.', exact=False).wait_for()
                assert page.get_by_label('Decision for this exact evidence').count() == 0
                assert not posts and not errors
                print(json.dumps({'scenario': scenario, 'review_is_not_qa_or_release': 'pass', 'review_posts': 0}))
                return
            if scenario == 'qa-poll':
                page.get_by_text('Last checked', exact=False).wait_for()
                initial_reads = len(qa_reads)
                assert initial_reads in (1, 2), qa_reads  # React development StrictMode can remount once.
                for _ in range(29):
                    with page.expect_response(lambda response: response.url.endswith('/develop')):
                        page.clock.run_for(6000)
                page.clock.run_for(6000)
                page.get_by_text('Automatic refresh paused.', exact=False).wait_for()
                assert len(qa_reads) == initial_reads + 29, len(qa_reads)
                page.clock.run_for(60000)
                assert len(qa_reads) == initial_reads + 29
                with page.expect_response(lambda response: response.url.endswith('/develop')):
                    page.get_by_role('button', name='Refresh QA evidence').click()
                assert len(qa_reads) == initial_reads + 30 and not posts and not errors
                print(json.dumps({'scenario': scenario, 'initial_reads': initial_reads, 'active_effect_read_limit': 30, 'manual_refresh': 'pass', 'review_posts': 0}))
                return
            if scenario == 'unknown-execution':
                page.get_by_text('The execution outcome needs reconciliation.', exact=False).wait_for()
                assert page.get_by_text('Functional tests: not run.', exact=False).count() == 1
                assert page.get_by_role('button', name='Request trusted Functional QA').count() == 0
                page.get_by_text('Recorded code references', exact=True).click()
                assert page.get_by_text('fixture-patch-1', exact=True).count() == 1
                page.route(root + f"/missions/{MISSION}/tasks/{TASK}/develop", lambda route: reply(route, {'detail': 'Fixture unavailable'}, 503))
                page.get_by_role('button', name='Refresh QA evidence').click()
                page.get_by_text('Task QA status unavailable.', exact=False).wait_for()
                assert page.get_by_text('fixture-patch-1', exact=True).count() == 0
                assert page.get_by_text('The execution outcome needs reconciliation.', exact=False).count() == 0
                assert not posts and not errors
                print(json.dumps({'scenario': scenario, 'unknown_distinct_from_qa': 'pass', 'review_posts': 0}))
                return
            if scenario == 'missing-evidence':
                page.get_by_label("Decision for this exact evidence").select_option("accepted")
                page.get_by_label("Review note").fill("Cannot inspect the referenced advisory evidence.")
                assert page.get_by_role("button", name="Accept this advisory evidence").is_disabled()
                assert not posts and not errors
                print(json.dumps({"width": width, "scenario": scenario, "no_review_without_evidence": "pass", "review_posts": 0}))
                return
            page.get_by_role("button", name="Relations", exact=True).click()
            page.get_by_role("button", name="Activity", exact=True).click()
            page.get_by_label("Decision for this exact evidence").select_option("changes_required" if scenario == 'changes' else "accepted")
            page.get_by_label("Review note").fill("Please check source evidence before accepting.")
            page.get_by_label("Review note").press('Tab')
            action = page.get_by_role("button", name="Request changes to this advice" if scenario == 'changes' else "Accept this advisory evidence")
            assert action.evaluate('(node) => node === document.activeElement'), 'Review action is not next in keyboard order'
            task_reads_before_submit = len(task_reads)
            page.keyboard.press('Enter')
            if scenario == 'conflict':
                page.get_by_text("Task version changed", exact=False).first.wait_for()
                assert page.get_by_label("Review note").input_value() == "Please check source evidence before accepting."
                assert page.get_by_label("Decision for this exact evidence").input_value() == ""
                assert page.get_by_text("Reviewing Task version 2", exact=False).count() == 1
            elif scenario == 'forbidden':
                page.get_by_text("Permission denied.", exact=False).first.wait_for()
                assert page.locator('.mission-task-card').count() == 0
                assert page.get_by_label("Review note").count() == 0
            else:
                page.get_by_text('Recorded review feedback', exact=True).wait_for()
                assert page.get_by_text('Please check source evidence before accepting.', exact=True).count() == 1
                assert page.get_by_label("Decision for this exact evidence").count() == 0
            assert len(posts) == 1 and posts[0].endswith("/review"), posts
            assert len(task_reads) > task_reads_before_submit, task_reads
            page.get_by_role("link", name="Back to Work inbox").click()
            assert page.get_by_label("Task type").input_value() == "mission"
            assert page.locator(".work-inbox-filters select").nth(1).input_value() == "agent"
            assert any("kind=mission" in url and "owner=agent" in url for url in inbox_reads)
            assert not errors and not page.evaluate("document.documentElement.scrollWidth > innerWidth"), errors
            print(json.dumps({"width": width, "scenario": scenario, "task_review": "pass", "keyboard_submit": True,
                              "filtered_back_navigation": "pass", "review_posts": 1, "pageerrors": 0}))
        finally:
            browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:5175")
    parser.add_argument("--workspace-id", required=True)
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    parser.add_argument("--width", type=int, default=390)
    parser.add_argument("--scenario", choices=['conflict', 'forbidden', 'changes', 'missing-evidence', 'unknown-execution', 'qa-poll', 'reviewed', 'qa-mismatch'], default='conflict')
    args = parser.parse_args()
    run(args.base_url, args.workspace_id, args.chrome, args.width, args.scenario)
