import importlib

import pytest

from agentic_company.model_endpoint import endpoint_options


@pytest.mark.parametrize("url", ["https://llm.internal/v1/", "http://litellm:4000/v1", "http://[::1]:4000/v1"])
def test_explicit_operator_endpoint(url, monkeypatch):
    monkeypatch.setenv("AGENTIC_COMPANY_PLANNER_BASE_URL", url)
    assert endpoint_options("AGENTIC_COMPANY_PLANNER") == {"base_url": url.rstrip("/")}


@pytest.mark.parametrize("url", ["https://user:private@llm.internal/v1", "https://llm/v1?key=private",
    "https://llm/v1#private", "file:///private", "https://llm:invalid/v1", "https://llm:0/v1",
    "https://llm/\nprivate", "https://llm/with space", "https://llm\\other/v1"])
def test_bad_endpoint_is_redacted(url, monkeypatch):
    monkeypatch.setenv("AGENTIC_COMPANY_PATCH_BASE_URL", url)
    with pytest.raises(RuntimeError) as error:
        endpoint_options("AGENTIC_COMPANY_PATCH")
    assert str(error.value) == "MODEL_ENDPOINT_INVALID"


@pytest.mark.parametrize("module,function,prefix", [("mission_graph", "openai_planner", "PLANNER"),
    ("collaboration_graph", "runtime_adviser", "COLLAB"), ("patch_model_worker", "model_suggestor", "PATCH")])
def test_each_model_worker_gets_only_its_own_explicit_endpoint(module, function, prefix, monkeypatch):
    import langchain_openai
    captured = []
    class Model:
        def __init__(self, **kwargs): captured.append(kwargs)
        def with_structured_output(self, *args, **kwargs): return self
        def invoke(self, *args, **kwargs): raise AssertionError("No paid provider request in unit tests")
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", Model)
    for name in ("PLANNER", "COLLAB", "PATCH"):
        monkeypatch.delenv(f"AGENTIC_COMPANY_{name}_API_KEY_FILE", raising=False)
        monkeypatch.setenv(f"AGENTIC_COMPANY_{name}_API_KEY", "test-only-private")
        monkeypatch.setenv(f"AGENTIC_COMPANY_{name}_MODEL", "test-model")
        monkeypatch.setenv(f"AGENTIC_COMPANY_{name}_BASE_URL", f"https://{name.lower()}.internal/v1")
    getattr(importlib.import_module("agentic_company." + module), function)()
    assert captured[-1]["base_url"] == f"https://{prefix.lower()}.internal/v1"
    assert captured[-1]["max_retries"] == 0
    monkeypatch.delenv(f"AGENTIC_COMPANY_{prefix}_BASE_URL")
    getattr(importlib.import_module("agentic_company." + module), function)()
    assert "base_url" not in captured[-1]
