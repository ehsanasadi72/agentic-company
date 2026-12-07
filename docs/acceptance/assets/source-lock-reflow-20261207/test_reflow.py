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
        close = dialog.get_by_role("button", name="Close", exact=True)
        page.keyboard.press("Tab")
        expect(close).to_be_focused()
        page.keyboard.press("Shift+Tab")
        expect(close).to_be_focused()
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
        label = page.locator("label[for=ux-sheet-search]")
        for sample in ("Describe the inventory reconciliation request for this workspace",
                       "\u0634\u0645\u0627\u0631\u0647 \u062f\u0631\u062e\u0648\u0627\u0633\u062a " * 5):
            label.evaluate("(label, text) => { label.textContent = text; label.dir = 'auto'; }", sample)
            expect(page.get_by_label(sample.strip(), exact=True)).to_be_editable()
            assert label.evaluate("""label => {
                const range = document.createRange();
                range.selectNodeContents(label);
                const box = label.closest('.ux-sheet-field').getBoundingClientRect();
                return Array.from(range.getClientRects()).every(r => r.left >= box.left - 1 && r.right <= box.right + 1);
            }"""), (theme, width, zoom, "field label escapes its container")
        for selector in (".ux-sheet-swatches > div", ".ux-sheet-icons > div", ".ux-sheet-actions button"):
            entries = page.locator(selector)
            assert entries.count() > 0, selector
            overflow = entries.evaluate_all("""items => items.filter(e => e.scrollWidth > e.clientWidth + 1)
                .map(e => e.textContent.trim())""")
            assert not overflow, (theme, width, zoom, selector, overflow)
        output = os.getenv("REFLOW_SCREENSHOTS")
        if output:
            folder = Path(output)
            folder.mkdir(parents=True, exist_ok=True)
            page.locator(".ux-page-header").screenshot(path=folder / f"{width}-{theme}-{zoom}-header.png")
            page.screenshot(path=folder / f"{width}-{theme}-{zoom}.png")
        scroll, viewport = page.evaluate("[document.documentElement.scrollWidth, document.documentElement.clientWidth]")
        record_property("document_widths", f"{scroll}/{viewport}")
        assert scroll <= viewport, (theme, width, scroll, viewport)
        title = page.locator(".ux-page-header h1")
        split_words = title.evaluate(r"""element => {
            const node = element.firstChild;
            return [...node.textContent.matchAll(/\b(?:clear|page|title)\b/g)].filter(match => {
                const range = document.createRange();
                range.setStart(node, match.index);
                range.setEnd(node, match.index + match[0].length);
                return range.getClientRects().length > 1;
            }).map(match => match[0]);
        }""")
        assert not split_words, (theme, width, zoom, "short heading words split across lines", split_words)
        browser.close()
