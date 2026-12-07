"""Strict typed result and missing-input contracts for native chat Runs."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from agentic_company.db import ConversationTurnRow, ModelRunRow, NativeDecisionRow


NATIVE_DECISION_PREFIX = "AGENTIC_COMPANY_DECISION_V1"
NATIVE_DECISION_SYSTEM_PROMPT = """Native execution result contract:
- For ordinary conversation, answer in normal text. Plain text is never an action, delivery receipt, or state transition.
- If exactly one essential business input is missing and work cannot safely continue, return only this envelope, with no Markdown fence or surrounding prose:
AGENTIC_COMPANY_DECISION_V1
{"schema_version":1,"kind":"input_required","question":"One clear question","answer_schema":{"type":"object","properties":{"company_website":{"type":"string","title":"Company website","description":"The public website for the company","minLength":1,"maxLength":255}},"required":["company_website"],"additionalProperties":false}}
- The answer_schema must contain exactly one required property, use only string, integer, number, or boolean, and include strict bounds. Do not request secrets, credentials, or unnecessary personal data.
- Use a final envelope only when at least one existing work output can be referenced; include 1–8 verified output references. For ordinary final answers, use normal text.
- If a final answer must reference an existing work output, return only this envelope:
AGENTIC_COMPANY_DECISION_V1
{"schema_version":1,"kind":"final","summary":"User-facing final answer","output_refs":[{"output_ref":"document:00000000-0000-4000-8000-000000000000","content_sha256":"64 lowercase hex characters"}]}
- Only reference output_ref values and content_sha256 values already present in the conversation or explicitly supplied by the user. Never invent IDs, hashes, completed work, tool success, delivery, or deployment receipts. The server independently verifies every output reference in the current conversation scope.
- Do not use the envelope for reference-grounded answers; use the existing grounded-response contract instead.
- Never include chain-of-thought, hidden reasoning, credentials, raw tool arguments, or unrelated fields in an envelope. The schema version is 1."""


MAX_DECISION_BYTES = 16000
MAX_OUTPUT_REFS = 8
MAX_INPUT_REQUESTS_PER_KEY = 2
MAX_INPUT_DECISION_HISTORY = 10
MAX_OUTPUT_SCAN_PAGES = 5
OUTPUT_REF_KINDS = frozenset({
    "task_report", "code_proposal", "applied_edit", "static_qa", "functional_qa", "document",
})
OUTPUT_REF_RE = re.compile(
    r"^(?:task_report|code_proposal|applied_edit|static_qa|functional_qa|document):"
    r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
INPUT_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")


class NativeDecisionError(ValueError):
    def __init__(self, code: str = "NATIVE_DECISION_INVALID") -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class OutputReference:
    output_ref: str
    content_sha256: str


@dataclass(frozen=True)
class NativeDecision:
    kind: str
    display_text: str
    provider_payload: dict
    output_refs: tuple[OutputReference, ...] = ()
    input_key: str | None = None
    origin: dict | None = None


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(_value):
    raise ValueError("non-finite JSON number")


def _load_json(value: str) -> dict:
    try:
        payload = json.loads(value, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except (TypeError, ValueError, UnicodeError):
        raise NativeDecisionError() from None
    if not isinstance(payload, dict):
        raise NativeDecisionError()
    return payload


def _canonical_json(payload: dict) -> str:
    try:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, UnicodeError):
        raise NativeDecisionError() from None


def _text(value, *, minimum: int, maximum: int) -> str:
    if not isinstance(value, str):
        raise NativeDecisionError()
    result = value.strip()
    if not minimum <= len(result) <= maximum or "\x00" in result:
        raise NativeDecisionError()
    try:
        result.encode("utf-8")
    except UnicodeError:
        raise NativeDecisionError() from None
    return result


def _strict_int(value, *, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        raise NativeDecisionError()
    return value


def _strict_number(value) -> int | float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise NativeDecisionError()
    return value


def _parse_output_reference(value) -> OutputReference:
    if not isinstance(value, dict) or set(value) != {"output_ref", "content_sha256"}:
        raise NativeDecisionError()
    output_ref = value.get("output_ref")
    digest = value.get("content_sha256")
    if not isinstance(output_ref, str) or not OUTPUT_REF_RE.fullmatch(output_ref):
        raise NativeDecisionError()
    if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
        raise NativeDecisionError()
    kind, raw_id = output_ref.split(":", 1)
    if kind not in OUTPUT_REF_KINDS or str(UUID(raw_id)) != raw_id:
        raise NativeDecisionError()
    return OutputReference(output_ref, digest)


def _parse_answer_schema(value) -> tuple[dict, str]:
    if (not isinstance(value, dict) or set(value) !=
            {"type", "properties", "required", "additionalProperties"} or
            value.get("type") != "object" or value.get("additionalProperties") is not False):
        raise NativeDecisionError()
    properties = value.get("properties")
    required = value.get("required")
    if not isinstance(properties, dict) or len(properties) != 1 or not isinstance(required, list):
        raise NativeDecisionError()
    key, field = next(iter(properties.items()))
    if (not isinstance(key, str) or not INPUT_KEY_RE.fullmatch(key) or required != [key] or
            not isinstance(field, dict)):
        raise NativeDecisionError()
    allowed = {"type", "title", "description", "minLength", "maxLength", "minimum", "maximum", "enum"}
    if set(field) - allowed:
        raise NativeDecisionError()
    field_type = field.get("type")
    if field_type not in {"string", "integer", "number", "boolean"}:
        raise NativeDecisionError()
    title = _text(field.get("title"), minimum=1, maximum=80)
    description = _text(field.get("description", ""), minimum=0, maximum=240)
    sensitive_terms = ("password", "passwd", "secret", "token", "api_key", "apikey",
                       "credential", "private_key", "access_key")
    searchable = f"{key} {title} {description}".casefold().replace("-", "_")
    if any(term in searchable for term in sensitive_terms):
        raise NativeDecisionError()
    normalized = {"type": field_type, "title": title, "description": description}
    if field_type == "string":
        minimum = _strict_int(field.get("minLength", 1), minimum=0, maximum=2000)
        maximum = _strict_int(field.get("maxLength"), minimum=1, maximum=2000)
        if minimum > maximum or "minimum" in field or "maximum" in field:
            raise NativeDecisionError()
        normalized["minLength"], normalized["maxLength"] = minimum, maximum
        if "enum" in field:
            choices = field["enum"]
            if (not isinstance(choices, list) or not 2 <= len(choices) <= 20 or
                    any(not isinstance(item, str) or not 1 <= len(item.strip()) <= 200 for item in choices) or
                    len({item.strip() for item in choices}) != len(choices)):
                raise NativeDecisionError()
            normalized["enum"] = [item.strip() for item in choices]
    elif field_type in {"integer", "number"}:
        if any(name in field for name in ("minLength", "maxLength", "enum")):
            raise NativeDecisionError()
        if "minimum" not in field or "maximum" not in field:
            raise NativeDecisionError()
        normalized["minimum"] = _strict_number(field["minimum"])
        normalized["maximum"] = _strict_number(field["maximum"])
        if (field_type == "integer" and
                (type(normalized["minimum"]) is not int or type(normalized["maximum"]) is not int)):
            raise NativeDecisionError()
        if normalized["minimum"] > normalized["maximum"]:
            raise NativeDecisionError()
    elif any(name in field for name in ("minLength", "maxLength", "minimum", "maximum", "enum")):
        raise NativeDecisionError()
    return {
        "type": "object",
        "properties": {key: normalized},
        "required": [key],
        "additionalProperties": False,
    }, key


def _parse_payload(payload: dict) -> NativeDecision:
    kind = payload.get("kind")
    if type(payload.get("schema_version")) is not int or payload["schema_version"] != 1:
        raise NativeDecisionError()
    if kind == "final":
        if set(payload) != {"schema_version", "kind", "summary", "output_refs"}:
            raise NativeDecisionError()
        summary = _text(payload.get("summary"), minimum=1, maximum=10000)
        raw_refs = payload.get("output_refs")
        if not isinstance(raw_refs, list) or not 1 <= len(raw_refs) <= MAX_OUTPUT_REFS:
            raise NativeDecisionError()
        refs = tuple(_parse_output_reference(item) for item in raw_refs)
        if len({item.output_ref for item in refs}) != len(refs):
            raise NativeDecisionError()
        normalized = {
            "schema_version": 1,
            "kind": "final",
            "summary": summary,
            "output_refs": [{"output_ref": item.output_ref, "content_sha256": item.content_sha256} for item in refs],
        }
        return NativeDecision("final", summary, normalized, refs)
    if kind == "input_required":
        if set(payload) != {"schema_version", "kind", "question", "answer_schema"}:
            raise NativeDecisionError()
        question = _text(payload.get("question"), minimum=1, maximum=1000)
        if any(term in question.casefold().replace("-", "_") for term in
               ("password", "passwd", "secret", "token", "api_key", "apikey", "credential", "private_key", "access_key")):
            raise NativeDecisionError()
        answer_schema, input_key = _parse_answer_schema(payload.get("answer_schema"))
        normalized = {
            "schema_version": 1,
            "kind": "input_required",
            "question": question,
            "answer_schema": answer_schema,
        }
        return NativeDecision("input_required", question, normalized, (), input_key)
    raise NativeDecisionError()


def parse_native_decision(content: str) -> NativeDecision | None:
    """Parse only the reserved envelope; ordinary text remains ordinary text."""
    if not isinstance(content, str) or not content.startswith(NATIVE_DECISION_PREFIX):
        return None
    if not content.startswith(NATIVE_DECISION_PREFIX + "\n"):
        raise NativeDecisionError()
    raw = content[len(NATIVE_DECISION_PREFIX) + 1:]
    if not raw or len(raw.encode("utf-8")) > MAX_DECISION_BYTES:
        raise NativeDecisionError()
    return _parse_payload(_load_json(raw))


def task_decision_binding(session, run, turn):
    """Resolve the server-owned immutable Task origin, never model-provided IDs."""
    if session is None:
        return None
    from agentic_company.task_native_admission import task_native_root_for_run, _current_run_id
    from agentic_company.model_runs import ModelRunError

    try:
        row = task_native_root_for_run(session, run)
    except ModelRunError:
        raise NativeDecisionError() from None
    if row is None:
        return None
    if (row.workspace_id != run.workspace_id or row.workspace_id != turn.workspace_id or
            row.turn_id != turn.id or row.conversation_id != turn.conversation_id or
            turn.run_id != run.id or _current_run_id(session, row) != run.id or
            row.agent_id != run.agent_id or row.task_version < 1):
        raise NativeDecisionError()
    return row


def validate_input_answer(decision: NativeDecision, answer: dict) -> dict:
    """Check the exact persisted, single-field schema without type coercion."""
    if decision.kind != "input_required" or not decision.input_key:
        raise NativeDecisionError("NATIVE_INPUT_INVALID")
    schema, key = _parse_answer_schema(decision.provider_payload["answer_schema"])
    if not isinstance(answer, dict) or set(answer) != {key}:
        raise NativeDecisionError("NATIVE_INPUT_INVALID")
    value = answer[key]
    field = schema["properties"][key]
    kind = field["type"]
    try:
        if kind == "string":
            if (not isinstance(value, str) or not field["minLength"] <= len(value) <= field["maxLength"] or
                    "\x00" in value or (field["minLength"] > 0 and not value.strip()) or
                    ("enum" in field and value not in field["enum"])):
                raise ValueError()
            value.encode("utf-8")
        elif kind == "boolean":
            if type(value) is not bool:
                raise ValueError()
        elif (kind == "integer" and type(value) is not int) or type(value) not in {int, float} or (
                not math.isfinite(value) or not field["minimum"] <= value <= field["maximum"]):
            raise ValueError()
    except (TypeError, ValueError, UnicodeError, OverflowError):
        raise NativeDecisionError("NATIVE_INPUT_INVALID") from None
    return {key: value}


def persist_native_decision(decision: NativeDecision, run, turn, *, session=None) -> tuple[str, str]:
    """Bind the model decision to the exact completed Run and source context."""
    if decision.kind not in {"final", "input_required"} or run.context_sha256 is None:
        raise NativeDecisionError()
    task = task_decision_binding(session, run, turn)
    origin = {
        "workspace_id": run.workspace_id,
        "conversation_id": turn.conversation_id,
        "turn_id": turn.id,
        "message_id": turn.message_id,
        "run_id": run.id,
        "run_version": run.version + 1,
        "context_sha256": run.context_sha256,
        "task_id": task.task_id if task else None,
        "task_version": task.task_version if task else None,
    }
    payload = dict(decision.provider_payload)
    payload["origin"] = origin
    encoded = _canonical_json(payload)
    if len(encoded.encode("utf-8")) > MAX_DECISION_BYTES:
        raise NativeDecisionError()
    return encoded, hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def parse_persisted_decision(row: NativeDecisionRow, run: ModelRunRow, turn: ConversationTurnRow,
                             *, session=None) -> NativeDecision:
    """Verify the immutable decision receipt and its exact Run/turn binding."""
    if (row.workspace_id != turn.workspace_id or row.workspace_id != run.workspace_id or
            row.turn_id != turn.id or row.run_id != run.id or row.kind not in {"final", "input_required"} or
            row.schema_version != 1 or not isinstance(row.decision_json, str) or
            not isinstance(row.decision_sha256, str) or
            hashlib.sha256(row.decision_json.encode("utf-8")).hexdigest() != row.decision_sha256):
        raise NativeDecisionError()
    payload = _load_json(row.decision_json)
    if _canonical_json(payload) != row.decision_json:
        raise NativeDecisionError()
    origin = payload.pop("origin", None)
    if (not isinstance(origin, dict) or set(origin) != {
            "workspace_id", "conversation_id", "turn_id", "message_id", "run_id",
            "run_version", "context_sha256", "task_id", "task_version"} or
            origin.get("workspace_id") != row.workspace_id or
            origin.get("conversation_id") != turn.conversation_id or
            origin.get("turn_id") != turn.id or origin.get("message_id") != turn.message_id or
            origin.get("run_id") != run.id or origin.get("context_sha256") != run.context_sha256 or
            type(origin.get("run_version")) is not int or origin["run_version"] != run.version):
        raise NativeDecisionError()
    binding = task_decision_binding(session, run, turn)
    # Legacy receipts retain their original null origin and digest. A newer
    # Task origin is valid only against its exact immutable admission.
    if origin["task_id"] is not None or origin["task_version"] is not None:
        if (binding is None or origin["task_id"] != binding.task_id or
                type(origin["task_version"]) is not int or origin["task_version"] != binding.task_version):
            raise NativeDecisionError()
    decision = _parse_payload(payload)
    if decision.kind != row.kind or decision.display_text != turn.response_text:
        raise NativeDecisionError()
    return NativeDecision(decision.kind, decision.display_text, decision.provider_payload,
                          decision.output_refs, decision.input_key, origin)


def same_native_decision(row: NativeDecisionRow | None, decision: NativeDecision | None,
                         run, turn, *, session=None) -> bool:
    if row is None or decision is None:
        return row is None and decision is None
    try:
        existing = parse_persisted_decision(row, run, turn, session=session)
    except NativeDecisionError:
        return False
    return existing.provider_payload == decision.provider_payload


def repeated_input_request(session: Session, workspace_id: str, conversation_id: str,
                           decision: NativeDecision) -> bool:
    """Bound identical missing-input loops without treating free text as control."""
    if decision.kind != "input_required" or not decision.input_key:
        return False
    rows = session.execute(
        select(NativeDecisionRow)
        .join(ConversationTurnRow, and_(
            ConversationTurnRow.workspace_id == NativeDecisionRow.workspace_id,
            ConversationTurnRow.id == NativeDecisionRow.turn_id,
        ))
        .where(
            NativeDecisionRow.workspace_id == workspace_id,
            NativeDecisionRow.kind == "input_required",
            ConversationTurnRow.conversation_id == conversation_id,
        )
        .order_by(ConversationTurnRow.created_at.desc(), ConversationTurnRow.id.desc())
        .limit(MAX_INPUT_DECISION_HISTORY)
    ).scalars().all()
    repeated = 0
    for row in rows:
        try:
            payload = _load_json(row.decision_json)
            if (row.kind != "input_required" or
                    hashlib.sha256(row.decision_json.encode("utf-8")).hexdigest() != row.decision_sha256):
                continue
            payload.pop("origin", None)
            previous = _parse_payload(payload)
            if previous.input_key == decision.input_key:
                repeated += 1
        except (NativeDecisionError, AttributeError, TypeError):
            continue
    return repeated >= MAX_INPUT_REQUESTS_PER_KEY


def resolve_output_references(session: Session, workspace_id: str, actor: str,
                              conversation_id: str, references: tuple[OutputReference, ...]) -> list[dict]:
    """Resolve only current, authorized, hash-matched work outputs in this conversation."""
    if not references:
        return []
    from agentic_company.work_outputs import OutputScope, collect_work_outputs

    wanted = {item.output_ref: item.content_sha256 for item in references}
    resolved = {}
    cursor = None
    try:
        for _ in range(MAX_OUTPUT_SCAN_PAGES):
            page = collect_work_outputs(
                session,
                OutputScope(workspace_id, actor, None, None, conversation_id),
                limit=100,
                after=cursor,
            )
            for item in page.get("items", []):
                ref = item.get("output_ref")
                if ref not in wanted:
                    continue
                if (item.get("availability") != "available" or
                        item.get("content_sha256") != wanted[ref] or
                        item.get("verification") in (None, "not_verified")):
                    raise NativeDecisionError("NATIVE_OUTPUT_UNAVAILABLE")
                resolved[ref] = {key: item.get(key) for key in (
                    "output_ref", "title", "content_sha256", "media_type", "size_bytes",
                    "availability", "verification", "release_ready", "revision",
                    "detail", "download", "preview", "review", "links",
                ) if key in item}
            if len(resolved) == len(wanted):
                break
            cursor = page.get("next_cursor")
            if not cursor:
                break
    except HTTPException:
        raise NativeDecisionError("NATIVE_OUTPUT_UNAVAILABLE") from None
    if len(resolved) != len(wanted):
        raise NativeDecisionError("NATIVE_OUTPUT_UNAVAILABLE")
    return [resolved[item.output_ref] for item in references]
