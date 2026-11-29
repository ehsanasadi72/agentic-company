import pytest

from agentic_company.provider_results import ProviderResultError, parse_read_tool_proposal, parse_text_result


def response():
    return {"model": "cx/example", "choices": [{"finish_reason": "stop",
        "message": {"role": "assistant", "content": "Response"}}],
        "usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 8}}


def test_complete_text_and_usage_are_preserved_without_logging_content():
    result = parse_text_result(response(), "cx/example")
    assert (result.content, result.input_tokens, result.output_tokens) == ("Response", 5, 3)
    assert "Response" not in repr(result)


def test_configured_alias_retains_reported_identity():
    payload = response()
    payload["model"] = "example-reported"
    with pytest.raises(ProviderResultError, match="MODEL_MISMATCH"):
        parse_text_result(payload, "cx/example")
    result = parse_text_result(payload, "cx/example", response_model_id="example-reported")
    assert result.model_id == "cx/example"
    assert result.reported_model_id == "example-reported"
    tool = {**tool_response(), "model": "example-reported"}
    with pytest.raises(ProviderResultError, match="MODEL_MISMATCH"):
        parse_read_tool_proposal(tool, "cx/example")
    assert parse_read_tool_proposal(tool, "cx/example",
                                    response_model_id="example-reported").reported_model_id == "example-reported"


@pytest.mark.parametrize("change,code", [
    ({"model": "cx/other"}, "MODEL_MISMATCH"),
    ({"model": None}, "MODEL_MISMATCH"),
    ({"choices": []}, "CHOICES_INVALID"),
    ({"choices": [{"finish_reason": "length", "message": {"role": "assistant", "content": "short"}}]}, "RESPONSE_INCOMPLETE"),
    ({"choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "ok", "tool_calls": [{"id": "x"}]}}]}, "TOOLS_UNSUPPORTED"),
    ({"usage": None}, "USAGE_MISSING"),
    ({"usage": {"prompt_tokens": True, "completion_tokens": 3}}, "USAGE_INVALID"),
    ({"usage": {"prompt_tokens": 5, "completion_tokens": 3, "total_tokens": 9}}, "USAGE_INVALID"),
])
def test_rejects_ambiguous_or_unpriced_responses(change, code):
    payload = response()
    payload.update(change)
    with pytest.raises(ProviderResultError, match=code):
        parse_text_result(payload, "cx/example")


def tool_response():
    return {"model": "cx/example", "choices": [{"finish_reason": "tool_calls",
        "message": {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call_123", "type": "function", "function": {
                "name": "knowledge_search", "arguments": '{"query":"private catalog", "limit":3}'}}]}}],
        "usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 16}}


def test_read_tool_proposal_is_only_a_bounded_untrusted_proposal():
    proposal = parse_read_tool_proposal(tool_response(), "cx/example")
    assert (proposal.tool_key, proposal.call_id, proposal.arguments) == (
        "knowledge.search", "call_123", {"query": "private catalog", "limit": 3})
    assert (proposal.input_tokens, proposal.output_tokens) == (12, 4)
    assert "private catalog" not in repr(proposal)
    with pytest.raises(ProviderResultError, match="RESPONSE_INCOMPLETE"):
        parse_text_result(tool_response(), "cx/example")


@pytest.mark.parametrize("change,code", [
    ({"model": "cx/other"}, "MODEL_MISMATCH"),
    ({"choices": []}, "CHOICES_INVALID"),
    ({"usage": None}, "USAGE_MISSING"),
    ({"usage": {"prompt_tokens": 12, "completion_tokens": 4, "total_tokens": 17}}, "USAGE_INVALID"),
])
def test_read_tool_proposal_rejects_identity_and_usage_errors(change, code):
    payload = tool_response()
    payload.update(change)
    with pytest.raises(ProviderResultError, match=code):
        parse_read_tool_proposal(payload, "cx/example")


@pytest.mark.parametrize("mutate", [
    lambda p: p["choices"][0].update(finish_reason="stop"),
    lambda p: p["choices"][0]["message"].update(content="Do this instead"),
    lambda p: p["choices"][0]["message"]["tool_calls"].append(
        p["choices"][0]["message"]["tool_calls"][0]),
    lambda p: p["choices"][0]["message"]["tool_calls"][0]["function"].update(name="shell"),
    lambda p: p["choices"][0]["message"]["tool_calls"][0].update(id="bad id"),
])
def test_read_tool_proposal_rejects_unapproved_or_ambiguous_calls(mutate):
    payload = tool_response()
    mutate(payload)
    with pytest.raises(ProviderResultError, match="TOOL_PROPOSAL_INVALID"):
        parse_read_tool_proposal(payload, "cx/example")


@pytest.mark.parametrize("raw", [
    '{"query":"secret","query":"different"}',
    '{"query":"secret","extra":true}',
    '{"query":"\\u0000"}',
    '{"query":"   "}',
    '{"query":"valid", "limit":99}',
])
def test_read_tool_proposal_rejects_unsafe_arguments(raw):
    payload = tool_response()
    payload["choices"][0]["message"]["tool_calls"][0]["function"]["arguments"] = raw
    with pytest.raises(ProviderResultError, match="TOOL_ARGUMENTS_INVALID"):
        parse_read_tool_proposal(payload, "cx/example")
