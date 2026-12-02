"""Validate bounded text-only chat responses before durable completion."""
from dataclasses import dataclass, field
import json
import re

from pydantic import ValidationError

from agentic_company.model_prices import MAX_TOKENS
from agentic_company.tool_registry import KNOWLEDGE_SEARCH, READ_TOOL_INPUTS, function_name

class ProviderResultError(Exception):
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class TextResult:
    model_id: str
    reported_model_id: str
    input_tokens: int
    output_tokens: int
    content: str = field(repr=False)


@dataclass(frozen=True)
class ReadToolProposal:
    model_id: str
    reported_model_id: str
    input_tokens: int
    output_tokens: int
    call_id: str
    tool_key: str
    arguments: dict = field(repr=False)


def parse_read_tool_proposal(payload: dict, expected_model_id: str,
                             *, response_model_id: str | None = None,
                             tool_key: str = KNOWLEDGE_SEARCH.key,
                             allowed_tool_keys: tuple[str, ...] | None = None) -> ReadToolProposal:
    """Validate one provider-proposed read call; parsing never grants or invokes it.

    The caller must still bind the call to a claimed Run, check a current grant,
    reserve every possible provider step, and persist a result before continuing.
    """
    if not isinstance(payload, dict):
        raise ProviderResultError("MODEL_MISMATCH")
    reported = payload.get("model")
    if not isinstance(reported, str) or reported not in (expected_model_id, response_model_id):
        raise ProviderResultError("MODEL_MISMATCH")
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ProviderResultError("CHOICES_INVALID")
    choice = choices[0]
    message = choice.get("message")
    if (choice.get("finish_reason") != "tool_calls" or not isinstance(message, dict) or
            message.get("role") != "assistant" or message.get("content") not in (None, "") or
            message.get("function_call") or message.get("refusal")):
        raise ProviderResultError("TOOL_PROPOSAL_INVALID")
    calls = message.get("tool_calls")
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        raise ProviderResultError("TOOL_PROPOSAL_INVALID")
    call = calls[0]
    function = call.get("function")
    call_id = call.get("id")
    if allowed_tool_keys is not None:
        if (not isinstance(allowed_tool_keys, tuple) or not 1 <= len(allowed_tool_keys) <= 3 or
                len(set(allowed_tool_keys)) != len(allowed_tool_keys) or
                any(key not in READ_TOOL_INPUTS for key in allowed_tool_keys) or not isinstance(function, dict)):
            raise ProviderResultError("TOOL_PROPOSAL_INVALID")
        tool_key = next((key for key in allowed_tool_keys if function_name(key) == function.get("name")), "")
    if (call.get("type") != "function" or not isinstance(call_id, str) or
            not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", call_id) or
            not isinstance(function, dict) or tool_key not in READ_TOOL_INPUTS or
            function.get("name") != function_name(tool_key)):
        raise ProviderResultError("TOOL_PROPOSAL_INVALID")
    raw = function.get("arguments")
    try:
        raw_size = len(raw.encode("utf-8")) if isinstance(raw, str) else 0
    except UnicodeError:
        raise ProviderResultError("TOOL_ARGUMENTS_INVALID") from None
    if not 2 <= raw_size <= 1024:
        raise ProviderResultError("TOOL_ARGUMENTS_INVALID")
    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate argument key")
            result[key] = value
        return result
    try:
        arguments = READ_TOOL_INPUTS[tool_key].model_validate(json.loads(
            raw, object_pairs_hook=unique_keys)).model_dump(mode="json")
    except (ValueError, ValidationError, TypeError):
        raise ProviderResultError("TOOL_ARGUMENTS_INVALID") from None
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        raise ProviderResultError("USAGE_MISSING")
    input_tokens = usage.get("prompt_tokens")
    output_tokens = usage.get("completion_tokens")
    total = usage.get("total_tokens")
    if (type(input_tokens) is not int or type(output_tokens) is not int or
            not 0 <= input_tokens <= MAX_TOKENS or not 0 <= output_tokens <= MAX_TOKENS or
            (total is not None and (type(total) is not int or total != input_tokens + output_tokens))):
        raise ProviderResultError("USAGE_INVALID")
    return ReadToolProposal(expected_model_id, reported, input_tokens, output_tokens,
                            call_id, tool_key, arguments)


def parse_text_result(payload: dict, expected_model_id: str, *, response_model_id: str | None = None) -> TextResult:
    """Accept one complete assistant answer with explicit provider usage only.

    Rejections must remain outcome-unknown after a request has been sent; a bad
    response is not permission to replay the request or release its reservation.
    """
    if not isinstance(payload, dict):
        raise ProviderResultError("MODEL_MISMATCH")
    reported_model_id = payload.get("model")
    if not isinstance(reported_model_id, str) or reported_model_id not in (expected_model_id, response_model_id):
        raise ProviderResultError("MODEL_MISMATCH")
    choices = payload.get("choices")
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise ProviderResultError("CHOICES_INVALID")
    choice = choices[0]
    message = choice.get("message")
    if choice.get("finish_reason") != "stop" or not isinstance(message, dict) or message.get("role") != "assistant":
        raise ProviderResultError("RESPONSE_INCOMPLETE")
    if message.get("tool_calls") or message.get("function_call"):
        raise ProviderResultError("TOOLS_UNSUPPORTED")
    content = message.get("content")
    if not isinstance(content, str) or not 1 <= len(content) <= 12000 or "\x00" in content:
        raise ProviderResultError("CONTENT_INVALID")
    try:
        content.encode("utf-8")
    except UnicodeError:
        raise ProviderResultError("CONTENT_INVALID") from None
    usage = payload.get("usage")
    if not isinstance(usage, dict):
        raise ProviderResultError("USAGE_MISSING")
    input_tokens = usage.get("prompt_tokens")
    output_tokens = usage.get("completion_tokens")
    if (type(input_tokens) is not int or type(output_tokens) is not int or
            not 0 <= input_tokens <= MAX_TOKENS or not 0 <= output_tokens <= MAX_TOKENS):
        raise ProviderResultError("USAGE_INVALID")
    total = usage.get("total_tokens")
    if total is not None and (type(total) is not int or total != input_tokens + output_tokens):
        raise ProviderResultError("USAGE_INVALID")
    return TextResult(model_id=expected_model_id, reported_model_id=reported_model_id,
                      input_tokens=input_tokens,
                      output_tokens=output_tokens, content=content)
