"""Fixed commands executed inside the offline Workbench container."""
from __future__ import annotations

import argparse
import hashlib
from html import escape
from html.parser import HTMLParser
import json
from pathlib import Path
import io
import re
import textwrap
import zipfile
from xml.sax.saxutils import escape
import re
import subprocess
from tempfile import TemporaryDirectory

INPUT = Path("/input/source")
RESULT = Path("/output/result")
MAX_INPUT_BYTES = 256 * 1024
MAX_OUTPUT_BYTES = 8 * 1024 * 1024
VIEWPORT = (1280, 900)
PROFILE_LABEL = "org.agentic_company.sandbox.profile"
PROFILES = {"terminal.inspect": "workbench-terminal-v1", "browser.screenshot": "workbench-browser-v1", "document.outline": "workbench-outline-v1", "document.pdf": "workbench-export-v1", "document.docx": "workbench-export-v1"}
TERMINAL_COMMAND = "inspect_text_v1"

CSP = (
    "default-src 'none'; script-src 'none'; style-src 'unsafe-inline'; "
    "img-src data:; base-uri 'none'; form-action 'none'; object-src 'none'"
)
CONTAINERS = frozenset({
    "article", "aside", "b", "blockquote", "caption", "code", "dd", "div", "dl", "dt", "em",
    "figcaption", "figure", "footer", "h1", "h2", "h3", "h4", "h5", "h6", "header", "i", "li",
    "main", "mark", "nav", "ol", "p", "pre", "section", "small", "span", "strong", "style",
    "sub", "sup", "table", "tbody", "td", "tfoot", "th", "thead", "tr", "ul",
})
VOID_TAGS = frozenset({"br", "hr", "img", "wbr"})
SKIP_CONTENT = frozenset({"iframe", "noscript", "object", "script", "svg", "template", "title"})
PRESENTATION_ATTRIBUTES = frozenset({"class", "dir", "id", "lang", "style", "title", "height", "width",
                                     "alt", "colspan", "rowspan"})
IMAGE_DATA = re.compile(r"data:image/(?:png|jpeg|webp);base64,[A-Za-z0-9+/]+={0,2}")


class StaticDocument(HTMLParser):
    """Render layout, text, inline styling and embedded raster images."""
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.suppressed: list[str] = []
        self.in_style = False

    def handle_starttag(self, tag, attrs):
        if self.suppressed or tag in SKIP_CONTENT:
            if tag in SKIP_CONTENT:
                self.suppressed.append(tag)
            return
        if tag not in CONTAINERS and tag not in VOID_TAGS:
            return
        attributes = []
        for name, value in attrs:
            if value is None:
                continue
            if (name in PRESENTATION_ATTRIBUTES or
                    (tag == "img" and name == "src" and IMAGE_DATA.fullmatch(value))):
                attributes.append(f' {name}="{escape(value, quote=True)}"')
        self.parts.append(f"<{tag}{''.join(attributes)}>")
        if tag == "style":
            self.in_style = True

    def handle_endtag(self, tag):
        if self.suppressed:
            if self.suppressed[-1] == tag:
                self.suppressed.pop()
            return
        if tag in CONTAINERS:
            self.parts.append(f"</{tag}>")
        if tag == "style":
            self.in_style = False

    def handle_data(self, data):
        if not self.suppressed:
            self.parts.append(data.replace("<", r"\3c ") if self.in_style else escape(data, quote=False))


def static_html(data: bytes) -> str:
    parser = StaticDocument()
    parser.feed(data.decode("utf-8-sig"))
    parser.close()
    return (f'<!doctype html><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" '
            f'content="{CSP}">' + "".join(parser.parts))


def inspect_text(data: bytes) -> dict:
    text = data.decode("utf-8")
    return {
        "command": TERMINAL_COMMAND,
        "source_sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "lines": text.count("\n") + int(bool(text and not text.endswith("\n"))),
    }


def screenshot(data: bytes) -> bytes:
    with TemporaryDirectory(prefix="workbench-", dir="/tmp") as base:
        root = Path(base)
        document = root / "index.html"
        document.write_text(static_html(data), encoding="utf-8")
        image = root / "screenshot.png"
        width, height = VIEWPORT
        completed = subprocess.run([
            "/usr/bin/chromium", "--headless", "--disable-gpu", "--disable-dev-shm-usage",
            "--disable-background-networking", "--disable-extensions", "--disable-crash-reporter",
            "--no-first-run", "--no-proxy-server", "--force-device-scale-factor=1",
            "--timeout=5000", f"--user-data-dir={root / 'profile'}",
            f"--window-size={width},{height}", f"--screenshot={image}", document.as_uri(),
        ], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=16, check=False)
        if completed.returncode != 0:
            raise RuntimeError("BROWSER_FAILED")
        with image.open("rb") as handle:
            artifact = handle.read(MAX_OUTPUT_BYTES + 1)
        if not 1 <= len(artifact) <= MAX_OUTPUT_BYTES:
            raise RuntimeError("BROWSER_OUTPUT_SIZE")
        return artifact



def document_lines(data: bytes) -> list[str]:
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("DOCUMENT_TOO_LARGE")
    text = data.decode("utf-8", errors="strict")
    if any(ord(c) < 32 and c not in "\t\r\n" for c in text):
        raise ValueError("DOCUMENT_CONTROL_CHARACTER")
    return text.replace("\r\n", "\n").replace("\r", "\n").split("\n")


def document_outline(data: bytes) -> dict:
    headings = []
    fenced = False
    for number, line in enumerate(document_lines(data), 1):
        if line.lstrip().startswith(chr(96) * 3):
            fenced = not fenced
            continue
        match = re.fullmatch(r"(#{1,6})[ \t]+(.+?)\s*", line)
        if not fenced and match:
            headings.append({"line": number, "level": len(match[1]), "title": match[2][:256]})
            if len(headings) > 512:
                raise ValueError("DOCUMENT_OUTLINE_LIMIT")
    return {"source_sha256": hashlib.sha256(data).hexdigest(), "headings": headings}


def document_pdf(data: bytes) -> bytes:
    lines = document_lines(data)
    if any(not line.isascii() for line in lines):
        raise ValueError("PDF_PROFILE_ASCII_ONLY")
    wrapped = [part for line in lines for part in (textwrap.wrap(line.expandtabs(4), 88, replace_whitespace=False, drop_whitespace=False) or [""])]
    if len(wrapped) > 4000:
        raise ValueError("DOCUMENT_PAGE_LIMIT")
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>"]
    kids = []
    for start in range(0, len(wrapped), 52):
        page = len(objects) + 1
        kids.append(f"{page} 0 R")
        commands = ["BT /F1 9 Tf 11 TL 40 790 Td"]
        for line in wrapped[start:start + 52]:
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            commands.append(f"({escaped}) Tj T*")
        stream = ("\n".join(commands) + "\nET\n").encode("ascii")
        objects.extend([f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R >> >> /Contents {page+1} 0 R >>".encode(), f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"endstream"])
    objects[1] = f"<< /Type /Pages /Count {len(kids)} /Kids [{' '.join(kids)}] >>".encode()
    output = io.BytesIO()
    output.write(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(output.tell())
        output.write(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = output.tell()
    output.write(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets:
        output.write(f"{offset:010d} 00000 n \n".encode())
    output.write(f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return output.getvalue()


def document_docx(data: bytes) -> bytes:
    lines = document_lines(data)
    if len(lines) > 4000:
        raise ValueError("DOCUMENT_PARAGRAPH_LIMIT")
    paragraphs = []
    for line in lines:
        match = re.fullmatch(r"(#{1,6})[ \t]+(.+)", line)
        text = match[2] if match else line
        formatting = "<w:rPr><w:b/></w:rPr>" if match else ""
        paragraphs.append(f'<w:p><w:r>{formatting}<w:t xml:space="preserve">{escape(text.expandtabs(4))}</w:t></w:r></w:p>')
    members = {
        "[Content_Types].xml": '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>',
        "_rels/.rels": '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>',
        "word/document.xml": '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>' + "".join(paragraphs) + "</w:body></w:document>",
    }
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, value in sorted(members.items()):
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            archive.writestr(entry, value.encode("utf-8"), compress_type=zipfile.ZIP_DEFLATED)
    return output.getvalue()


def deterministic_result(capability: str, data: bytes) -> bytes:
    if capability == "document.outline":
        result = json.dumps(document_outline(data), sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    elif capability == "document.pdf":
        result = document_pdf(data)
    elif capability == "document.docx":
        result = document_docx(data)
    else:
        raise ValueError("UNSUPPORTED_DOCUMENT_CAPABILITY")
    if len(result) > MAX_OUTPUT_BYTES:
        raise ValueError("DOCUMENT_OUTPUT_LIMIT")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capability", choices=PROFILES)
    args = parser.parse_args()
    try:
        with INPUT.open("rb") as handle:
            data = handle.read(MAX_INPUT_BYTES + 1)
        if not 1 <= len(data) <= MAX_INPUT_BYTES or b"\x00" in data:
            return 2
        if args.capability == "terminal.inspect":
            output = json.dumps(inspect_text(data), sort_keys=True).encode("utf-8")
        elif args.capability == "browser.screenshot":
            output = screenshot(data)
        else:
            output = deterministic_result(args.capability, data)
        RESULT.write_bytes(output)
    except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
