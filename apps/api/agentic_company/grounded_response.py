"""Validate the bounded citation contract for an explicitly sourced chat reply."""
from dataclasses import dataclass
import json


@dataclass(frozen=True)
class GroundedResponse:
    text: str
    state: str
    evidence_json: str


def has_conflict_evidence(evidence: list) -> bool:
    return (all(isinstance(item, dict) and item.get("kind") == "knowledge_quote"
                and isinstance(item.get("source_id"), str) and item["source_id"] for item in evidence)
            and len({item["source_id"] for item in evidence}) >= 2)


def parse_grounded_response(content: str, preview: dict) -> GroundedResponse:
    """Resolve model-selected indexes only against the pre-send authorized list.

    Invalid structure is retained as an unverified paid reply. Provider usage is
    already known, so it must still be settled without retrying the request.
    """
    try:
        body = json.loads(content)
        if not isinstance(body, dict) or set(body) != {"state", "answer", "citations"}:
            raise ValueError()
        state, answer, numbers = body["state"], body["answer"], body["citations"]
        if (state not in {"answered", "conflicting_sources", "no_answer"} or not isinstance(answer, str) or
                not isinstance(numbers, list) or len(numbers) > len(preview["items"]) or
                any(type(number) is not int or number < 1 or number > len(preview["items"])
                    for number in numbers) or len(numbers) != len(set(numbers))):
            raise ValueError()
        if state in {"answered", "conflicting_sources"}:
            if not answer.strip() or len(answer) > 10000 or not numbers or "\x00" in answer:
                raise ValueError()
            answer.encode("utf-8")
        elif answer or numbers:
            raise ValueError()
        evidence = []
        for number in numbers:
            item = preview["items"][number - 1]
            entry = {key: item[key] for key in ("kind", "revision", "content_sha256")}
            if item["kind"] == "knowledge_quote":
                entry.update(source_id=item["source_id"],
                             start=item["start"], end=item["end"])
            else:
                entry.update(record_id=item["record_id"],
                             confidence_basis=item["confidence_basis"])
            evidence.append(entry)
        if state == "conflicting_sources" and not has_conflict_evidence(evidence):
            raise ValueError()
        return GroundedResponse(answer if state != "no_answer" else "The selected references do not answer this question.",
            "cited" if state == "answered" else state,
            json.dumps(evidence, ensure_ascii=False, sort_keys=True, separators=(",", ":")))
    except (TypeError, ValueError, KeyError, UnicodeError):
        return GroundedResponse(content, "unverified", "[]")
