"""Exercise account sessions in the built Web app with synthetic OIDC responses."""

import argparse
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

CURRENT = {"id": "b958fd85-b8e8-4897-b49d-a9ca0d99ce3c", "created_at": 1795910442, "expires_at": 1795911042}
FIRST = {"id": "3dbcb256-5fe2-4eb3-be5d-df5d900049f1", "created_at": None, "expires_at": 1795911000}
SECOND = {"id": "6bfefc7f-f436-46ea-8cd0-8200f63c6404", "created_at": 1795910430, "expires_at": 1795911030}


def check(base_url, chrome, width):
    revoked = []
    attempts = []
    first_list = True

    def route_api(route):
        nonlocal first_list
        request = route.request
        url = urlsplit(request.url)
        path = url.path
        if path == "/api/auth/sessions":
            assert request.method == "GET"
            if first_list:
                first_list = False
                return route.fulfill(status=503)
            if parse_qs(url.query).get("after") == [FIRST["id"]]:
                return route.fulfill(json={"current": CURRENT, "other_sessions": [SECOND], "next_cursor": None})
            return route.fulfill(json={
                "current": CURRENT, "other_sessions": [] if FIRST["id"] in revoked else [FIRST],
                "next_cursor": FIRST["id"],
            })
        if path.startswith("/api/auth/sessions/"):
            assert request.method == "DELETE"
            assert request.headers.get("x-csrf-token") == "fixture-csrf"
            target = path.rsplit("/", 1)[-1]
            assert target == FIRST["id"]
            attempts.append(target)
            if len(attempts) == 1:
                return route.abort("failed")
            revoked.append(target)
            return route.fulfill(status=204)
        values = {
            "/api/auth/session": {"authenticated": True, "mode": "oidc", "identity_id": "fixture-account",
                                  "display_name": "Sample operator", "csrf_token": "fixture-csrf"},
            "/api/blueprints": [], "/api/workspaces": [], "/api/health": {"ok": True},
        }
        if path not in values:
            return route.fulfill(status=404)
        return route.fulfill(json=values[path])

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True, executable_path=chrome)
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.route("**/api/**", route_api)
        page.goto(base_url)
        account = page.get_by_text("Account", exact=True)
        account.click()
        expect(page.get_by_role("button", name="Sign out · Sample operator")).to_be_visible()
        page.get_by_role("button", name="Manage sessions").click()
        dialog = page.get_by_role("dialog", name="Browser sessions")
        expect(dialog.get_by_role("alert")).to_contain_text("503")
        expect(dialog.get_by_role("button", name="Close")).to_be_focused()
        dialog.get_by_role("button", name="Refresh").click()
        expect(dialog.get_by_text("This browser")).to_be_visible()
        expect(dialog.get_by_text("Start time unavailable")).to_be_visible()
        dialog.get_by_role("button", name="Load more").click()
        rows = dialog.get_by_role("listitem")
        expect(rows).to_have_count(2)
        row = rows.filter(has_text="Start time unavailable")
        row.get_by_role("button", name="Revoke session").click()
        expect(row.get_by_role("button", name="Cancel")).to_be_focused()
        row.get_by_role("button", name="Cancel").click()
        assert not attempts
        row.get_by_role("button", name="Revoke session").click()
        row.get_by_role("button", name="Confirm revoke").click()
        expect(dialog.get_by_role("alert")).to_contain_text("outcome may be unknown")
        expect(row.get_by_role("button", name="Revoke session")).to_be_disabled()
        assert len(attempts) == 1
        dialog.get_by_role("button", name="Refresh").click()
        row.get_by_role("button", name="Revoke session").click()
        row.get_by_role("button", name="Confirm revoke").click()
        expect(dialog.get_by_role("status")).to_have_text("This session has been signed out.")
        expect(rows).to_have_count(0)
        expect(dialog.get_by_text("This browser")).to_be_visible()
        assert len(revoked) == 1
        assert dialog.evaluate("(node) => node.scrollWidth === node.clientWidth")
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        expect(account).to_be_focused()
        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("base_url")
    parser.add_argument("--chrome", default="/usr/bin/google-chrome")
    args = parser.parse_args()
    for viewport in (390, 1280):
        check(args.base_url, args.chrome, viewport)
    print("Account session controls passed at 390 and 1280 px.")
