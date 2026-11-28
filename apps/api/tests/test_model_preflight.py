import json
import pytest

from agentic_company.model_preflight import PREFIXES, probe


@pytest.mark.parametrize("kind", PREFIXES)
def test_missing_or_placeholder_model_never_requests_provider(kind, monkeypatch):
    prefix = PREFIXES[kind]
    monkeypatch.delenv(prefix + "_API_KEY_FILE", raising=False)
    monkeypatch.setenv(prefix + "_API_KEY", "NOT_CONFIGURED")
    monkeypatch.setenv(prefix + "_MODEL", "test-model")
    import langchain_openai
    def forbidden(**kwargs): raise AssertionError("Unconfigured model must not be called")
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", forbidden)
    result = probe(kind)
    assert result["status"] == "BLOCKED" and result["error_code"] == "MODEL_NOT_CONFIGURED"
    assert result["workspace_data_sent"] is False and result["release_ready"] is False


@pytest.mark.parametrize("outcome", ["pass", "invalid", "transport"])
def test_probe_is_bounded_and_redacts_transport_errors(monkeypatch, outcome):
    monkeypatch.delenv("AGENTIC_COMPANY_PLANNER_API_KEY_FILE", raising=False)
    monkeypatch.setenv("AGENTIC_COMPANY_PLANNER_MODEL", "test-model")
    monkeypatch.setenv("AGENTIC_COMPANY_PLANNER_API_KEY", "private-test-key")
    monkeypatch.setenv("AGENTIC_COMPANY_PLANNER_BASE_URL", "https://test-provider.internal/v1")
    import langchain_openai
    captured = []
    class Model:
        def __init__(self, **kwargs):
            assert kwargs["timeout"] == 20 and kwargs["max_retries"] == 0 and kwargs["max_tokens"] == 128
        def with_structured_output(self, schema, method):
            assert method == "json_schema"
            return self
        def invoke(self, messages):
            captured.extend(messages)
            if outcome == "transport": raise RuntimeError("private-test-key URL and response must not leak")
            return {"marker": "agentic-company-probe" if outcome == "pass" else "invalid"}
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", Model)
    result = probe("planner")
    assert len(captured) == 2
    assert "private-test-key" not in json.dumps(result)
    assert "test-provider" not in json.dumps(result)
    assert result["status"] == ("PROBE_PASS" if outcome == "pass" else "BLOCKED")
    assert result["full_model_uat"] is False and result["release_ready"] is False
