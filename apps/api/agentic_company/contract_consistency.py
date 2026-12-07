"""Deterministic checks for explicit, comparable output cardinality constraints.

Do not infer semantic equivalence, translate arbitrary language, or treat a
model's interpretation as proof. Unsupported free-text requirements remain
subject to human clarification and review.
"""
from __future__ import annotations

import re
import unicodedata

from fastapi import HTTPException


# Only an explicitly identified final delivery is compared across statements.
# "Same", "single", and the article describe that same final output, not a
# separate document. Deliberately exclude conditional, alternative, quoted,
# and per-file constraints rather than guessing their scope.
_CARDINALITY = re.compile(
    r"(?:the\s+)?(?:same\s+)?(?:single\s+)?final\s+"
    r"(?:delivery|output|deliverable)\s+must\s+(?:contain|include|have)\s+"
    r"(?P<operator>exactly|at least|at most)\s+"
    r"(?P<count>zero|one|two|three|four|five|six|seven|eight|nine|ten|[0-9]{1,6})\s+"
    r"(?P<item>attachments?|documents?|files?)\s*[.!]?"
)
_NUMBERS = {name: index for index, name in enumerate(
    ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
)}


def _constraint(statement: str):
    normalized = " ".join(unicodedata.normalize("NFKC", statement).casefold().split())
    matched = _CARDINALITY.fullmatch(normalized)
    if matched is None:
        return None
    operator, count, item = matched.group("operator", "count", "item")
    value = int(count) if count.isascii() and count.isdigit() else _NUMBERS[count]
    return (item.rstrip("s"), None if operator == "at most" else value,
            None if operator == "at least" else value)


def require_consistent_output_cardinality(contract) -> None:
    """Refuse an empty intersection; leave the draft and prior pins unchanged."""
    entries = [
        *[(item.id, item.statement) for item in contract.requirements if item.mandatory],
        *[(item.id, item.description) for item in contract.criteria if item.mandatory],
        *[(item.id, item.statement) for item in contract.decisions if item.mandatory],
    ]
    bounds = {}
    for identity, statement in entries:
        constraint = _constraint(statement)
        if constraint is None:
            continue
        item, minimum, maximum = constraint
        low, high, low_id, high_id = bounds.get(item, (0, None, None, None))
        if minimum is not None and minimum > low:
            low, low_id = minimum, identity
        if maximum is not None and (high is None or maximum < high):
            high, high_id = maximum, identity
        if high is not None and low > high:
            raise HTTPException(
                409,
                f"Conflicting mandatory final-delivery {item} counts "
                f"({low_id}, {high_id}). Clarify the requested output and submit a revised contract.",
            )
        bounds[item] = (low, high, low_id, high_id)
