"""Resource-limited subprocess for extracting text from one small PDF."""
from io import BytesIO
import resource
import sys


def main() -> int:
    resource.setrlimit(resource.RLIMIT_AS, (384 * 1024 * 1024, 384 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
    content = sys.stdin.buffer.read(256 * 1024 + 1)
    if len(content) > 256 * 1024 or not content.startswith(b"%PDF-"):
        return 2
    try:
        from pypdf import PdfReader
        reader = PdfReader(BytesIO(content), strict=True)
        if reader.is_encrypted or not 1 <= len(reader.pages) <= 20:
            return 2
        pages = []
        for page in reader.pages:
            text = page.extract_text(extraction_mode="plain") or ""
            if not isinstance(text, str) or len(text.encode("utf-8")) > 60_000:
                return 2
            pages.append(text.strip())
        result = "\n\n".join(page for page in pages if page)
        encoded = result.encode("utf-8")
        if not result.strip() or len(encoded) > 60_000 or b"\x00" in encoded:
            return 2
        sys.stdout.buffer.write(encoded)
        return 0
    except (Exception, MemoryError):
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
