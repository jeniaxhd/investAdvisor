import asyncio
import importlib
import json
from pathlib import Path
import traceback

import httpx
import httpx2
import pytest
from anthropic import AsyncAnthropic

from backend import llm_client


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch):
    for name in (
        "LLM_PROVIDER", "LLM_FAKE", "LLM_TIMEOUT", "ANTHROPIC_API_KEY", "INVESTADVISOR_MODEL",
        "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_WORKSPACE_ID",
    ):
        monkeypatch.delenv(name, raising=False)

    def forbid_network(*args, **kwargs):
        raise AssertionError("Tests must never make a real network/API request")

    async def forbid_async_network(*args, **kwargs):
        forbid_network()

    # Block real HTTP transports, leaving asyncio's local Windows socketpair alone.
    for transport in (httpx, httpx2):
        monkeypatch.setattr(transport.HTTPTransport, "handle_request", forbid_network)
        monkeypatch.setattr(transport.AsyncHTTPTransport, "handle_async_request", forbid_async_network)


@pytest.fixture
def provider(monkeypatch):
    """Exercise the real SDK's serialization/errors with an in-memory HTTP transport."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-never-sent-over-network")
    monkeypatch.setenv("INVESTADVISOR_MODEL", "test-model")
    state = {
        "requests": [],
        "client_options": [],
        "clients": [],
        "status": 200,
        "error": None,
        "body": {
            "id": "test-message",
            "type": "message",
            "role": "assistant",
            "model": "test-model",
            "content": [{"type": "text", "text": "Plain response"}],
            "stop_reason": "end_turn",
            "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        },
    }

    def respond(request):
        state["requests"].append(request)
        if state["error"]:
            raise state["error"]("private-provider-detail", request=request)
        return httpx2.Response(state["status"], json=state["body"])

    def make_client(**kwargs):
        state["client_options"].append(kwargs)
        client = AsyncAnthropic(
            **kwargs,
            http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(respond)),
        )
        state["clients"].append(client)
        return client

    monkeypatch.setattr(llm_client, "AsyncAnthropic", make_client)
    return state


def test_startup_and_health_without_credentials(monkeypatch):
    def forbid_provider(*args, **kwargs):
        raise AssertionError("Health must not initialize a provider")

    monkeypatch.setattr(llm_client, "AsyncAnthropic", forbid_provider)
    app = importlib.import_module("backend.main").app

    async def check():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=app), base_url="http://testserver",
            ) as client:
                response = await client.get("/health")
                assert response.status_code == 200
                assert response.json() == {"status": "ok"}
                assert (await client.post("/assess", json={})).status_code == 422
                assert set((await client.get("/openapi.json")).json()["paths"]) == {"/health", "/assess", "/recommend", "/reports/{candidate_id}.pdf"}

    asyncio.run(check())


@pytest.mark.parametrize("payload", ["Ordinary context", {"location": "Пряшів"}])
def test_fake_is_deterministic_without_key_model_or_provider_access(monkeypatch, payload):
    monkeypatch.setenv("LLM_FAKE", "1")

    def forbid_provider(*args, **kwargs):
        raise AssertionError("Fake mode must not construct an API client")

    monkeypatch.setattr(llm_client, "AsyncAnthropic", forbid_provider)
    first = asyncio.run(llm_client.call_llm("Return JSON", payload))
    second = asyncio.run(llm_client.call_llm("Different prompt", {}))
    assert first == second
    result = json.loads(first)
    assert isinstance(result, dict)
    assert result["synthetic"] is True
    assert llm_client.parse_llm_json(first) == result


@pytest.mark.parametrize("name,value,error", [
    ("LLM_PROVIDER", "other-provider", "LLM_PROVIDER"),
    ("LLM_PROVIDER", "", "LLM_PROVIDER"),
    ("LLM_FAKE", "yes", "LLM_FAKE"),
    ("LLM_FAKE", "", "LLM_FAKE"),
    ("LLM_TIMEOUT", "invalid", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "0", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "-1", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "nan", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "inf", "LLM_TIMEOUT"),
    ("LLM_TIMEOUT", "-inf", "LLM_TIMEOUT"),
    ("ANTHROPIC_API_KEY", "", "ANTHROPIC_API_KEY"),
    ("ANTHROPIC_API_KEY", "   ", "ANTHROPIC_API_KEY"),
    ("ANTHROPIC_API_KEY", "your_api_key_here", "ANTHROPIC_API_KEY"),
    ("ANTHROPIC_API_KEY", "sk-ant-...", "ANTHROPIC_API_KEY"),
    ("INVESTADVISOR_MODEL", "", "INVESTADVISOR_MODEL"),
    ("INVESTADVISOR_MODEL", "  ", "INVESTADVISOR_MODEL"),
    ("INVESTADVISOR_MODEL", "your_model_here", "INVESTADVISOR_MODEL"),
])
def test_invalid_configuration_before_request(monkeypatch, provider, name, value, error):
    monkeypatch.setenv(name, value)
    with pytest.raises(llm_client.LLMConfigurationError, match=error):
        asyncio.run(llm_client.call_llm("System", "Context"))
    assert provider["client_options"] == []
    assert provider["requests"] == []


def test_missing_credentials_are_readable():
    with pytest.raises(llm_client.LLMConfigurationError, match="Set ANTHROPIC_API_KEY"):
        asyncio.run(llm_client.call_llm("System", {}))


def test_missing_model_is_readable(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused-test-key")
    with pytest.raises(llm_client.LLMConfigurationError, match="Set INVESTADVISOR_MODEL"):
        asyncio.run(llm_client.call_llm("System", {}))


@pytest.mark.parametrize("system,payload,error", [
    (None, {}, "system_prompt must be a string"),
    ("System", [], "payload must be a string or dictionary"),
    ("System", None, "payload must be a string or dictionary"),
    ("System", {"bad": object()}, "JSON-serializable dictionary"),
])
def test_invalid_inputs_do_not_reach_provider(provider, system, payload, error):
    with pytest.raises(llm_client.LLMError, match=error):
        asyncio.run(llm_client.call_llm(system, payload))
    assert provider["requests"] == []


def test_circular_dictionary_is_readable(provider):
    payload = {}
    payload["self"] = payload
    with pytest.raises(llm_client.LLMError, match="JSON-serializable dictionary"):
        asyncio.run(llm_client.call_llm("System", payload))
    assert provider["requests"] == []


@pytest.mark.parametrize("payload", [
    "Plain text context",
    {"location": "Пряшів / Prešov", "facts": {"budget": 42}, "notes": ["ліс"]},
])
def test_plain_request_serialization_default_timeout_and_no_tools(provider, payload):
    assert asyncio.run(llm_client.call_llm("Use supplied context only", payload)) == "Plain response"
    assert len(provider["requests"]) == 1
    request = provider["requests"][0]
    assert request.method == "POST"
    assert request.url.path == "/v1/messages"
    body = json.loads(request.content)
    # An exact allowlist catches tools/functions/tool_choice/search/agent configuration.
    assert set(body) == {"model", "system", "messages", "max_tokens"}
    assert body["model"] == "test-model"
    assert body["system"] == "Use supplied context only"
    assert body["max_tokens"] == 12000
    expected = json.dumps(payload, ensure_ascii=False) if isinstance(payload, dict) else payload
    assert body["messages"] == [
        {"role": "user", "content": expected},
    ]
    if isinstance(payload, dict):
        assert "Пряшів" in body["messages"][0]["content"]
    assert set(request.extensions["timeout"].values()) == {30.0}
    assert provider["client_options"][0]["max_retries"] == 0
    assert provider["client_options"][0]["timeout"] == 30.0
    assert provider["clients"][0].is_closed()


def test_configuration_is_read_dynamically(monkeypatch, provider):
    for timeout, model in [("0.125", "first-model"), ("2.5", "second-model")]:
        monkeypatch.setenv("LLM_TIMEOUT", timeout)
        monkeypatch.setenv("INVESTADVISOR_MODEL", model)
        asyncio.run(llm_client.call_llm("System", {}))
    assert [options["timeout"] for options in provider["client_options"]] == [0.125, 2.5]
    assert [json.loads(request.content)["model"] for request in provider["requests"]] == [
        "first-model", "second-model",
    ]
    for request, timeout in zip(provider["requests"], [0.125, 2.5]):
        assert set(request.extensions["timeout"].values()) == {timeout}


@pytest.mark.parametrize("status", [400, 401, 403, 404, 429, 500, 503])
def test_provider_failures_are_sanitized_and_never_retried(provider, status):
    provider["status"] = status
    provider["body"] = {"error": {"message": "private-provider-detail"}}
    with pytest.raises(llm_client.LLMError, match=f"HTTP {status}") as error:
        asyncio.run(llm_client.call_llm("System", {}))
    rendered = "".join(traceback.format_exception(error.value))
    assert "private-provider-detail" not in rendered
    assert "test-key-never-sent-over-network" not in rendered
    assert len(provider["requests"]) == 1
    assert provider["clients"][0].is_closed()


@pytest.mark.parametrize("exception,error", [
    (httpx2.ReadTimeout, "timed out"),
    (httpx2.ConnectTimeout, "timed out"),
    (httpx2.ConnectError, "Could not connect"),
])
def test_timeout_and_connection_errors_are_sanitized_and_not_retried(provider, exception, error):
    provider["error"] = exception
    with pytest.raises(llm_client.LLMError, match=error) as caught:
        asyncio.run(llm_client.call_llm("System", {}))
    assert "private-provider-detail" not in "".join(traceback.format_exception(caught.value))
    assert len(provider["requests"]) == 1


@pytest.mark.parametrize("content", [None, "", "  \n\t"])
def test_empty_provider_text(provider, content):
    provider["body"]["content"][0]["text"] = content
    with pytest.raises(llm_client.LLMError, match="empty text response"):
        asyncio.run(llm_client.call_llm("System", {}))


def test_empty_provider_content(provider):
    provider["body"]["content"] = []
    with pytest.raises(llm_client.LLMError, match="empty text response"):
        asyncio.run(llm_client.call_llm("System", {}))


def test_provider_text_blocks_are_joined(provider):
    provider["body"]["content"] = [
        {"type": "text", "text": "First "},
        {"type": "text", "text": "second"},
    ]
    assert asyncio.run(llm_client.call_llm("System", {})) == "First second"


def test_json_model_response_remains_text(provider):
    text = '  {"location": "Пряшів"}\n'
    provider["body"]["content"][0]["text"] = text
    result = asyncio.run(llm_client.call_llm("Return JSON", {}))
    assert isinstance(result, str)
    assert result == text
    assert llm_client.parse_llm_json(result) == {"location": "Пряшів"}


def test_wrapper_accepts_shared_prompt_and_prepared_context(provider):
    from shared.contracts import AnalystResult, PreparedContext, validate_source_ids
    from shared.prompts import ANALYST_PROMPTS

    example = Path(__file__).resolve().parents[1] / "examples" / "report.json"
    report = json.loads(example.read_text(encoding="utf-8"))
    payload = {
        "proposal": report["proposal"],
        "context": report["context"],
        "budget_figures": report["budget_figures"],
        "judge_feedback": None,
    }
    sample = next(result for result in report["results"] if result["role"] == "demand")
    provider["body"]["content"][0]["text"] = json.dumps(sample, ensure_ascii=False)

    text = asyncio.run(llm_client.call_llm(ANALYST_PROMPTS["demand"], payload))
    result = AnalystResult.model_validate(llm_client.parse_llm_json(text))
    validate_source_ids(result, PreparedContext.model_validate(payload["context"]))

    request = json.loads(provider["requests"][0].content)
    assert set(request) == {"model", "system", "messages", "max_tokens"}
    assert request["system"] == ANALYST_PROMPTS["demand"]
    assert json.loads(request["messages"][0]["content"]) == payload
    assert result.role == "demand"
    assert len(provider["requests"]) == 1


@pytest.mark.parametrize("text,expected", [
    ('{"ok": true}', {"ok": True}),
    (' \n{"location": "Пряшів", "nested": {"n": 1}}\n ', {"location": "Пряшів", "nested": {"n": 1}}),
    ('```json\n{"ok": true}\n```', {"ok": True}),
    (' \n```json\r\n{"ok": true}\r\n```\n ', {"ok": True}),
    ('```\n{}\n```', {}),
    ('```JSON\n{}\n```', {}),
])
def test_parse_json_objects_and_fences(text, expected):
    assert llm_client.parse_llm_json(text) == expected


@pytest.mark.parametrize("text", [
    "", "not JSON", '{"broken": }', '```json\n{}',
    'Explanation\n{"ok": true}', '```python\n{}\n```',
    '```json\n{}\n```\nextra',
])
def test_parse_rejects_malformed_json(text):
    with pytest.raises(ValueError, match="not valid JSON"):
        llm_client.parse_llm_json(text)


@pytest.mark.parametrize("text", ["[]", "null", "true", "42", '"text"', "```json\n[]\n```"])
def test_parse_rejects_non_objects(text):
    with pytest.raises(ValueError, match="JSON object"):
        llm_client.parse_llm_json(text)


def test_parse_rejects_non_text():
    with pytest.raises(ValueError, match="must be JSON text"):
        llm_client.parse_llm_json(None)


@pytest.mark.parametrize('workspace', ['', 'wrkspc_test_workspace'])
def test_optional_workspace_header(provider, monkeypatch, workspace):
    monkeypatch.setenv('ANTHROPIC_WORKSPACE_ID', workspace)
    asyncio.run(llm_client.call_llm('System', {'synthetic': True}))
    assert provider['requests'][0].headers.get('anthropic-workspace-id', '') == workspace
    assert set(json.loads(provider['requests'][0].content)) == {'model', 'system', 'messages', 'max_tokens'}


def test_missing_workspace_is_configuration_error(provider):
    provider['status'] = 400
    provider['body'] = {'error': {'type': 'invalid_request_error', 'message':
        'This API key is not scoped to a workspace; include anthropic-workspace-id. private-body'}}
    with pytest.raises(llm_client.LLMConfigurationError, match='ANTHROPIC_WORKSPACE_ID') as error:
        asyncio.run(llm_client.call_llm('System', {}))
    assert 'private-body' not in str(error.value)
    assert len(provider['requests']) == 1
