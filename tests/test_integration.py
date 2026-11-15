"""Issue #16 rehearsal: real endpoint, stages and SDK; only provider HTTP is mocked."""

import asyncio
from collections import Counter
from copy import deepcopy
import json
from pathlib import Path

import httpx
import httpx2
import pytest
from anthropic import AsyncAnthropic

from backend import llm_client
from backend.main import app
from shared.contracts import Report
from shared.prompts import ANALYST_PROMPTS
from backend.cost_estimation import COST_PROMPT
from shared.review_prompts import JUDGE_PROMPT, RECOMMENDATION_PROMPT

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("case,expected_calls,rounds", [
    ("normal", 6, 1), ("real_context", 6, 1), ("lower_budget", 6, 1), ("missing_budget", 6, 1),
    ("warning", 6, 1), ("reject", 6, 1), ("modify_then_stop", 6, 1),
    ("retry", 7, 1), ("unavailable_analyst", 7, 1), ("unavailable_judge", 5, 1),
])
def test_endpoint_to_plain_sdk_messages(monkeypatch, case, expected_calls, rounds):
    for name in (
        "LLM_PROVIDER", "LLM_FAKE", "LLM_TIMEOUT", "ANTHROPIC_API_KEY",
        "INVESTADVISOR_MODEL", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_WORKSPACE_ID",
        "ASSESS_CONTEXT_PATH", "ASSESS_SAVED_REPORT_PATH",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "unused-test-key")
    monkeypatch.setenv("INVESTADVISOR_MODEL", "test-model")

    def forbid_network(*args, **kwargs):
        raise AssertionError("Rehearsal must never send real provider HTTP")

    async def forbid_async_network(*args, **kwargs):
        forbid_network()

    for transport in (httpx, httpx2):
        monkeypatch.setattr(transport.HTTPTransport, "handle_request", forbid_network)
        monkeypatch.setattr(transport.AsyncHTTPTransport, "handle_async_request", forbid_async_network)

    sample = json.loads((EXAMPLES / (
        "report-judge-warning.json" if case == "warning" else "report.json"
    )).read_text(encoding="utf-8"))
    context = (json.loads((EXAMPLES.parent / "data" / "poloniny-context.json").read_text(encoding="utf-8"))
               if case == "real_context" else sample["context"])
    context.setdefault("statistics", [])
    monkeypatch.setenv("ASSESS_CONTEXT_PATH", str(EXAMPLES / "context.json") if case != "real_context"
                       else str(EXAMPLES.parent / "data" / "poloniny-context.json"))
    proposal = deepcopy(sample["proposal"])
    if case == "lower_budget":
        proposal["available_budget"] = 30000
    if case == "missing_budget":
        proposal["available_budget"] = None
    proposal["estimated_cost"] = None
    expected_calls += 1
    requests, options, counts = [], [], Counter()
    started, completed = set(), set()
    all_started = None

    async def respond(request):
        nonlocal all_started
        body = json.loads(request.content)
        assert set(body) == {"model", "system", "messages", "max_tokens"}
        assert len(body["messages"]) == 1
        assert body["messages"][0]["role"] == "user"
        payload = json.loads(body["messages"][0]["content"])
        requests.append((body["system"], payload))
        if body["system"] == COST_PROMPT:
            assert "available_budget" not in payload["proposal"]
            result = {"estimated_cost": 120000, "low": 100000, "high": 150000, "currency": "EUR",
                "basis": "Offline injected cost estimate", "breakdown": [{"label": "Construction",
                "quantity": 30, "unit": "spaces", "unit_cost": 4000, "total": 120000}],
                "assumptions": ["Indicative rate"], "missing_data": [], "source_ids": []}
            return httpx2.Response(200, json={"id": "offline-cost", "type": "message", "role": "assistant",
                "model": "test-model", "content": [{"type": "text", "text": json.dumps(result)}],
                "stop_reason": "end_turn", "usage": {"input_tokens": 1, "output_tokens": 1}})
        assert payload["proposal"] == proposal
        assert payload["context"] == context
        expected_gap = {"lower_budget": 90000, "missing_budget": None}.get(case, 30000)
        assert payload["budget_figures"]["budget_gap"] == expected_gap
        role = next((r for r, prompt in ANALYST_PROMPTS.items() if prompt == body["system"]), None)
        if role:
            # A barrier proves the four SDK calls overlap, without timing assertions.
            if all_started is None:
                all_started = asyncio.Event()
            started.add(role)
            if len(started) == 4:
                all_started.set()
            await asyncio.wait_for(all_started.wait(), 2)
            counts[role] += 1
            if case in {"retry", "unavailable_analyst"} and role == "demand":
                if counts[role] == 1 or case == "unavailable_analyst":
                    completed.add(role)
                    return httpx2.Response(503, json={"error": {"message": "private-body"}})
            if counts["judge"]:
                assert payload["judge_feedback"] == judge
            else:
                assert payload["judge_feedback"] is None
            completed.add(role)
            result = deepcopy(next(r for r in sample["results"] if r["role"] == role))
            if case == "real_context":
                result["source_ids"] = []  # Replies are test stand-ins, never real evidence.
        elif body["system"] == JUDGE_PROMPT:
            assert completed == set(ANALYST_PROMPTS)
            counts["judge"] += 1
            if case == "unavailable_judge":
                return httpx2.Response(503, json={"error": {"message": "private-body"}})
            if case == "unavailable_analyst":
                assert payload["results"][0]["availability"] == "unavailable"
            if case in {"warning", "reject"}:
                outcome = "MODIFY" if case == "warning" else "REJECT"
            elif case == "modify_then_stop" and counts["judge"] == 1:
                outcome = "MODIFY"
            else:
                outcome = "INSUFFICIENT_EVIDENCE"
            judge.clear()
            judge.update({**sample["judge_review"], "project_outcome": outcome})
            result = judge
            started.clear()
            completed.clear()
            all_started = None
        else:
            assert body["system"] == RECOMMENDATION_PROMPT
            assert counts["judge"] == rounds
            assert payload["judge_review"]["scores"] == judge["scores"]
            result = {**sample["recommendation"], "outcome": payload["judge_review"]["project_outcome"]}
            assert len(result["rationale"]) >= 2
        return httpx2.Response(200, json={
            "id": "offline-rehearsal", "type": "message", "role": "assistant",
            "model": "test-model", "content": [{"type": "text", "text": json.dumps(result)}],
            "stop_reason": "end_turn", "stop_sequence": None,
            "usage": {"input_tokens": 1, "output_tokens": 1},
        })

    judge = {}

    def client(**kwargs):
        options.append(kwargs)
        return AsyncAnthropic(**kwargs, http_client=httpx2.AsyncClient(
            transport=httpx2.MockTransport(respond),
        ))

    monkeypatch.setattr(llm_client, "AsyncAnthropic", client)
    app.dependency_overrides.clear()

    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app), base_url="http://test") as api:
            return await api.post("/assess", json=proposal)

    response = asyncio.run(run())
    assert response.status_code == 200, response.text
    report = Report.model_validate(response.json())
    assert report.mode == "live"  # Real API path; responses above are test-only stand-ins.
    assert report.analysis_rounds == rounds
    assert report.proposal.model_dump(mode="json") == proposal
    assert len(requests) == expected_calls
    assert all(option["max_retries"] == 0 for option in options)
    if case == "warning":
        assert report.judge_review.issues == Report.model_validate(sample).judge_review.issues
        assert report.recommendation.rationale == sample["recommendation"]["rationale"]
    if case == "unavailable_judge":
        assert report.judge_review.availability == "unavailable"
        assert report.recommendation.outcome == "INSUFFICIENT_EVIDENCE"
        assert all(prompt != RECOMMENDATION_PROMPT for prompt, _ in requests)
    if case == "reject":
        assert report.recommendation.outcome == "REJECT"
    assert "private-body" not in response.text
