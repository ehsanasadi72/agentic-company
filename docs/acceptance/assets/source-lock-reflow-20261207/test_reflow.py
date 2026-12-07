"""Measure built component contrast, keyboard dialog return and zoom reflow."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright
import pytest


def luminance(rgb):
    channels = [v / 255 for v in rgb]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(v * weight for v, weight in zip(linear, (.2126, .7152, .0722)))


@pytest.mark.parametrize("theme", ["light", "dark"])
@pytest.mark.parametrize("width", [320, 390, 1366])
@pytest.mark.parametrize("zoom", [1, 2])
def test_built_component_keyboard_reflow_and_contrast(theme, width, zoom, record_property):
    dist = Path("apps/web/dist").resolve(strict=True)
    origin = "http://component.test"
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
        page = browser.new_page(viewport={"width": width, "height": 844}, color_scheme=theme)
        def local_asset(route):
            url = urlsplit(route.request.url)
            if url.netloc != "component.test":
                return route.abort()
            asset = dist / url.path.lstrip("/")
            assert asset.resolve().is_relative_to(dist)
            if asset.is_file():
                return route.fulfill(path=asset)
            if route.request.is_navigation_request():
                return route.fulfill(path=dist / "index.html")
            return route.fulfill(status=404, body="")
        page.route("**/*", local_asset)
        page.goto(origin + "/__design/components")
        opener = page.get_by_role("button", name="Open dialog", exact=True)
        expect(opener).to_be_visible()
        page.evaluate("z => document.documentElement.style.zoom = String(z)", zoom)
        for _ in range(50):
            page.keyboard.press("Tab")
            if opener.evaluate("e => e === document.activeElement"):
                break
        expect(opener).to_be_focused()
        assert opener.evaluate("e => getComputedStyle(e).outlineStyle !== 'none'")
        page.keyboard.press("Enter")
        expect(page.get_by_role("dialog")).to_be_visible()
        dialog = page.get_by_role("dialog")
        box = dialog.bounding_box()
        assert box and box["x"] >= -1 and box["x"] + box["width"] <= width + 1, box
        page.keyboard.press("Escape")
        expect(opener).to_be_focused()
        button = page.get_by_role("button", name="Continue", exact=True)
        colors = button.evaluate("""e => [getComputedStyle(e).color, getComputedStyle(e).backgroundColor]
            .map(color => color.match(/[0-9.]+/g).slice(0,3).map(Number))""")
        dark, light = sorted(map(luminance, colors))
        assert (light + .05) / (dark + .05) >= 4.5, (theme, colors)
        assert page.locator("bdi[dir=rtl]").first.is_visible()
        field = page.locator(".ux-sheet-field input").first
        field.fill("Inventory identifier " * 8 + "\u067e\u0631\u0648\u0698\u0647" * 10)
        expect(field).to_be_editable()
        output = os.getenv("REFLOW_SCREENSHOTS")
        if output:
            folder = Path(output)
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=folder / f"{width}-{theme}-{zoom}.png")
        scroll, viewport = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        record_property("document_widths", f"{scroll}/{viewport}")
        assert scroll <= viewport, (theme, width, scroll, viewport)
        browser.close()
