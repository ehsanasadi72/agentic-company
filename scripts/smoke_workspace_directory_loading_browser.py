"""Check workspace bundle loading with a disposable Local sample workspace."""

import os
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    web = os.environ["AGENTIC_COMPANY_WEB_URL"].rstrip("/")
    if urlsplit(web).hostname not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Use a disposable Local preview")
    title = "Agentic Company sample studio"
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True, executable_path=os.getenv("AGENTIC_COMPANY_CHROMIUM_PATH", "/usr/bin/google-chrome")
        )
        page = browser.new_page(viewport={"width": 390, "height": 844})
        page.goto(web + "/", wait_until="networkidle")
        workspace = page.get_by_role("link", name=title, exact=False)
        expect(workspace).to_be_visible()
        workspace_assets = "performance.getEntriesByType('resource').filter(x => /\\/WorkspaceView-.*\\.js$/.test(x.name))"
        assert page.evaluate(workspace_assets + ".length") == 0
        workspace.click()
        expect(page.get_by_role("heading", name=title, exact=True)).to_be_visible()
        assert page.evaluate(workspace_assets + ".length") >= 1

        failure = browser.new_page()
        pattern = "**/assets/WorkspaceView-*.js"
        failure.route(pattern, lambda route: route.abort())
        failure.goto(web + "/", wait_until="networkidle")
        failure.get_by_role("link", name=title, exact=False).click()
        reload = failure.get_by_role("button", name="Reload workspace")
        expect(reload).to_be_visible()
        failure.unroute(pattern)
        reload.click()
        expect(failure.get_by_role("heading", name=title, exact=True)).to_be_visible()
        browser.close()
    print("Workspace bundle is deferred on the directory, and a failed load can be retried.")


if __name__ == "__main__":
    main()
