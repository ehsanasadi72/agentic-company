"""Frozen plain-text chunk and Persian normalization contract for migration v1."""
import unicodedata

PARSER_VERSION = "plain-v1"
CHUNK_CHARS = 4096
OVERLAP_CHARS = 128


def normalize_with_offsets(value: str) -> tuple[str, list[int]]:
    result: list[str] = []
    offsets: list[int] = []
    for index, character in enumerate(value):
        if character == "\u200c" or character.isspace():
            normalized = " "
        else:
            normalized = unicodedata.normalize("NFKC", character).casefold()
            normalized = normalized.translate({0x064A: 0x06CC, 0x0649: 0x06CC, 0x0643: 0x06A9})
        for current in normalized:
            result.append(current)
            offsets.append(index)
    return "".join(result), offsets


def text_chunks(value: str):
    """Yield overlapped raw locators; any query of <=120 chars fits one chunk."""
    ordinal = 0
    start = 0
    while start < len(value):
        end = min(start + CHUNK_CHARS, len(value))
        normalized, _ = normalize_with_offsets(value[start:end])
        yield ordinal, start, end, normalized
        if end == len(value):
            break
        ordinal += 1
        start = end - OVERLAP_CHARS
