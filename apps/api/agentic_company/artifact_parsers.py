"""Convert bounded uploaded files to source text without executing their content."""
import csv
from html.parser import HTMLParser
from io import StringIO
import os
from pathlib import Path
import subprocess
import sys

from agentic_company.conversations import valid_text

MAX_SOURCE_CHARS = 60_000
MAX_SOURCE_BYTES = 60_000
PDF_VERSION = "pypdf-7.1.0-plain-v1"


class ArtifactParseError(ValueError):
    pass


def _bounded(text: str) -> str:
    try:
        valid_text(text)
        if not text.strip() or len(text) > MAX_SOURCE_CHARS or len(text.encode("utf-8")) > MAX_SOURCE_BYTES:
            raise ValueError("empty or too large")
    except (ValueError, UnicodeError):
        raise ArtifactParseError("Extracted text is empty, invalid, or exceeds 60,000 bytes") from None
    return text


class _VisibleHtml(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden_tags: list[str] = []
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden_tags.append(tag)
        elif not self.hidden_tags and tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if self.hidden_tags and tag == self.hidden_tags[-1]:
            self.hidden_tags.pop()
        elif not self.hidden_tags and tag in {"p", "div", "li", "h1", "h2", "h3", "h4", "tr"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden_tags:
            self.parts.append(data)


def _html_text(text: str) -> str:
    parser = _VisibleHtml()
    parser.feed(text)
    parser.close()
    return _bounded("\n".join(line.strip() for line in "".join(parser.parts).splitlines() if line.strip()))


def _csv_text(text: str) -> str:
    rows = []
    try:
        for index, row in enumerate(csv.reader(StringIO(text, newline=""), strict=True)):
            if index >= 1_000 or len(row) > 32 or any(len(cell) > 2_000 for cell in row):
                raise ArtifactParseError("CSV row, column, or field limit exceeded")
            rows.append(" | ".join(cell.replace("\r", " ").replace("\n", " ") for cell in row))
    except csv.Error:
        raise ArtifactParseError("Malformed CSV") from None
    return _bounded("\n".join(rows))


def _pdf_text(content: bytes) -> str:
    # The child sets OS memory and CPU limits before pypdf sees untrusted bytes.
    package_root = str(Path(__file__).resolve().parents[1])
    environment = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"),
                   "PYTHONPATH": package_root, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        result = subprocess.run([sys.executable, "-m", "agentic_company.pdf_text_child"],
            input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=8, check=False, env=environment, close_fds=True)
    except (OSError, subprocess.TimeoutExpired):
        raise ArtifactParseError("PDF extraction timed out or failed") from None
    if result.returncode != 0 or len(result.stdout) > MAX_SOURCE_BYTES:
        raise ArtifactParseError("PDF has no bounded extractable text")
    try:
        return _bounded(result.stdout.decode("utf-8"))
    except UnicodeError:
        raise ArtifactParseError("PDF extraction returned invalid text") from None


def extract_artifact(content: bytes, media_type: str) -> tuple[str, str]:
    if media_type == "application/pdf":
        if len(content) > 256 * 1024 or not content.startswith(b"%PDF-"):
            raise ArtifactParseError("Invalid or oversized PDF")
        return _pdf_text(content), PDF_VERSION
    try:
        text = valid_text(content.decode("utf-8"))
    except (ValueError, UnicodeError):
        raise ArtifactParseError("Expected valid UTF-8 text without NUL") from None
    if media_type in {"text/plain", "text/markdown"}:
        return _bounded(text), "utf8-v1"
    if media_type == "text/html":
        return _html_text(text), "html-visible-v1"
    if media_type == "text/csv":
        return _csv_text(text), "csv-rows-v1"
    raise ArtifactParseError("Unsupported artifact media type")
