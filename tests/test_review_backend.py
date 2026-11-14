"""#11 + #2 integration over an in-memory HTTP transport; no paid API calls."""

import asyncio
import json
from pathlib import Path

import httpx
import httpx2
import pytest
from anthropic import AsyncAnthropic

from backend import llm_client
from investadvisor.review import (
    JudgeResponseError,
    make_recommendation,
    review_analyses,
    unavailable_judge_review,
)
from shared.contracts import Report
from shared.review_prompts import JUDGE_PROMPT, RECOMMENDATION_PROMPT


@pytest.fixture
def review_provider(monkeypatch):
    for name in (
        "LLM_PROVIDER", "LLM_FAKE", "LLM_TIMEOUT", "ANTHROPIC_API_KEY",
        "INVESTADVISOR_MODEL", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_WORKSPACE_ID",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused-test-key")
    monkeypatch.setenv("INVESTADVISOR_MODEL", "test-model")

    def forbid_network(*args, **kwargs):
        raise AssertionError("Review tests must not send real HTTP requests")

    async def forbid_async_network(*args, **kwargs):
        forbid_network()

    for transport in (httpx, httpx2):
        monkeypatch.setattr(transport.HTTPTransport, "handle_request", forbid_network)
        monkeypatch.setattr(transport.AsyncHTTPTransport, "handle_async_request", forbid_async_network)

    path = Path(__file__).resolve().parents[1] / "examples" / "report-judge-warning.json"
    report = Report.model_validate_json(path.read_text(encoding="utf-8"))
    state = {"requests": [], "options": [], "status": 200, "report": report}
    responses = [report.judge_review.model_dump_json(), report.recommendation.model_dump_json()]

    def respond(request):
        index = len(state["requests"])
        state["requests"].append(request)
        if state["status"] != 200:
            return httpx2.Response(state["status"], json={"error": {"message": "private-provider-body"}})
        return httpx2.Response(200, json={
            "id": "test-review", "type": "message", "role": "assistant",
            "model": "test-model", "content": [{"type": "text", "text": responses[index]}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        })

    def client(**kwargs):
        state["options"].append(kwargs)
        return AsyncAnthropic(
            **kwargs, http_client=httpx2.AsyncClient(transport=httpx2.MockTransport(respond)),
        )

    monkeypatch.setattr(llm_client, "AsyncAnthropic", client)
    return state


def test_judge_and_recommendation_use_real_wrapper_as_two_plain_messages(review_provider):
    report = review_provider["report"]

    async def check():
        args = report.proposal, report.context, report.budget_figures, report.results
        review = await review_analyses(*args, call_llm=llm_client.call_llm)
        recommendation = await make_recommendation(*args, review, call_llm=llm_client.call_llm)
        assert review == report.judge_review
        assert recommendation == report.recommendation

    asyncio.run(check())
    assert len(review_provider["requests"]) == 2
    expected = {key: report.model_dump(mode="json")[key] for key in (
        "proposal", "context", "budget_figures", "results",
    )}
    for index, prompt in enumerate((JUDGE_PROMPT, RECOMMENDATION_PROMPT)):
        body = json.loads(review_provider["requests"][index].content)
        # Schemas remain text in system; no tools/functions/search/SDK agents.
        assert set(body) == {"model", "system", "messages", "max_tokens"}
        assert body["system"] == prompt
        assert len(body["messages"]) == 1
        assert body["messages"][0]["role"] == "user"
        payload = json.loads(body["messages"][0]["content"])
        assert payload == (expected if index == 0 else {
            **expected, "judge_review": report.judge_review.model_dump(mode="json"),
            "scoring": report.scoring.model_dump(mode="json"),
        })
        assert review_provider["options"][index]["max_retries"] == 0
        assert set(review_provider["requests"][index].extensions["timeout"].values()) == {30.0}


def test_failed_judge_can_be_labelled_unavailable_without_recommendation_request(review_provider):
    review_provider["status"] = 503
    report = review_provider["report"]

    async def check():
        args = report.proposal, report.context, report.budget_figures, report.results
        with pytest.raises(llm_client.LLMError):
            await review_analyses(*args, call_llm=llm_client.call_llm)
        review = unavailable_judge_review()
        result = await make_recommendation(*args, review, call_llm=llm_client.call_llm)
        assert review.availability == "unavailable"
        assert result.outcome == "INSUFFICIENT_EVIDENCE"

    asyncio.run(check())
    assert len(review_provider["requests"]) == 1


def test_generic_client_fake_is_not_mislabelled_as_a_valid_judge(monkeypatch, review_provider):
    monkeypatch.setenv("LLM_FAKE", "1")
    report = review_provider["report"]
    with pytest.raises(JudgeResponseError):
        asyncio.run(review_analyses(
            report.proposal, report.context, report.budget_figures, report.results,
            call_llm=llm_client.call_llm,
        ))
    assert review_provider["requests"] == []
    assert review_provider["options"] == []
