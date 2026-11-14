"""Offline runner checks; production adapters are covered by test_integration.py."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path

import httpx
import httpx2
import pytest

from backend import assessment
from backend.llm_client import LLMConfigurationError, LLMError
from backend.main import app, get_llm_client, get_review_stages
from shared.contracts import JudgeReview, PreparedContext, Proposal, Recommendation, Report
from shared.prompts import ANALYST_PROMPTS
from shared.contracts import CostEstimate

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for name in ("ASSESS_CONTEXT_PATH", "ASSESS_SAVED_REPORT_PATH"):
        monkeypatch.delenv(name, raising=False)
    # Mock replies cite the synthetic fixture, independently of the live pack.
    monkeypatch.setenv("ASSESS_CONTEXT_PATH", str(EXAMPLES / "context.json"))

    def forbid_network(*args, **kwargs):
        raise AssertionError("Real HTTP is forbidden in assessment tests")

    async def forbid_async_network(*args, **kwargs):
        forbid_network()

    for transport in (httpx, httpx2):
        monkeypatch.setattr(transport.HTTPTransport, "handle_request", forbid_network)
        monkeypatch.setattr(transport.AsyncHTTPTransport, "handle_async_request", forbid_async_network)
    async def fixed_estimate(proposal, context, **kwargs):
        cost = sample_cost[0]
        return CostEstimate(estimated_cost=cost, low=cost, high=cost, currency=proposal.currency,
            basis="Offline injected estimate", breakdown=[] if cost is None else [
                {"label": "Construction", "quantity": 1, "unit": "project", "unit_cost": cost, "total": cost}],
            assumptions=[], missing_data=["Scope"] if cost is None else [], source_ids=[])
    sample_cost = [120000]
    monkeypatch.setattr(assessment, "estimate_cost", fixed_estimate)
    app.dependency_overrides.clear()
    yield sample_cost
    app.dependency_overrides.clear()


@pytest.fixture
def sample():
    return json.loads((EXAMPLES / "report.json").read_text(encoding="utf-8"))


@pytest.fixture
def stages(sample):
    """Stage injection isolates runner behavior from review-output constraints."""
    sample["judge_review"]["project_outcome"] = "INSUFFICIENT_EVIDENCE"
    calls = []
    completed = set()
    started = set()
    all_started = None
    state = {"overlap": False, "analyst_errors": {}, "judge_error": None, "recommendation_error": None}

    async def llm(prompt, payload):
        nonlocal all_started
        calls.append((prompt, deepcopy(payload)))
        role = next((role for role, text in ANALYST_PROMPTS.items() if prompt == text), None)
        if role:
            started.add(role)
            if state["overlap"]:
                if all_started is None:
                    all_started = asyncio.Event()
                if len(started) == 4:
                    all_started.set()
                # Serial execution fails this barrier instead of relying on timing.
                await asyncio.wait_for(all_started.wait(), timeout=2)
            completed.add(role)
            error = state["analyst_errors"].get(role)
            if isinstance(error, Exception):
                raise error
            if error is not None:
                return error
            return json.dumps(next(result for result in sample["results"] if result["role"] == role))
        if prompt == "TEST_ONLY_JUDGE":
            assert completed == set(ANALYST_PROMPTS)
            if state["judge_error"]:
                raise state["judge_error"]
            return json.dumps(sample["judge_review"])
        assert prompt == "TEST_ONLY_RECOMMENDATION"
        assert state["judge_completed"] is True
        if state["recommendation_error"]:
            raise state["recommendation_error"]
        return json.dumps(sample["recommendation"])

    async def judge(payload):
        result = JudgeReview.model_validate_json(await llm("TEST_ONLY_JUDGE", payload))
        state["judge_completed"] = True
        return result

    async def recommend(payload):
        return Recommendation.model_validate_json(await llm("TEST_ONLY_RECOMMENDATION", payload))

    state.update(llm=llm, reviews=(judge, recommend), calls=calls, sample=sample)
    app.dependency_overrides[get_llm_client] = lambda: llm
    app.dependency_overrides[get_review_stages] = lambda: state["reviews"]
    return state


def request(body, url="/assess", *, raw=False):
    async def perform():
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app), base_url="http://testserver",
            ) as client:
                if raw:
                    return await client.post(url, content=body, headers={"Content-Type": "application/json"})
                return await client.post(url, json=body)

    return asyncio.run(perform())


def test_full_mocked_flow_concurrent_then_judge_then_recommendation(sample, stages):
    stages["overlap"] = True
    response = request(sample["proposal"])
    assert response.status_code == 200, response.text
    report = Report.model_validate(response.json())
    assert report.mode == "live"
    assert report.analysis_rounds == 1
    assert report.proposal.model_dump(mode="json") == {**sample["proposal"], "estimated_cost": None}
    assert report.context.model_dump(mode="json") == sample["context"]
    assert len(stages["calls"]) == 6
    assert [prompt for prompt, _ in stages["calls"]][-2:] == ["TEST_ONLY_JUDGE", "TEST_ONLY_RECOMMENDATION"]
    assert {result.role for result in report.results} == set(ANALYST_PROMPTS)
    assert report.budget_figures.budget_gap == 30000
    payloads = [payload for _, payload in stages["calls"]]
    for payload in payloads:
        for key in ("proposal", "context", "budget_figures"):
            assert payload[key] == ({**sample[key], "estimated_cost": None} if key == "proposal" else sample[key])
    assert all(payload["judge_feedback"] is None for payload in payloads[:4])
    assert payloads[4]["results"] == payloads[5]["results"] == sample["results"]
    assert payloads[5]["judge_review"] == sample["judge_review"]


@pytest.mark.parametrize("outcome", ["MODIFY", "REJECT", "SUPPORT", "INSUFFICIENT_EVIDENCE"])
def test_project_outcome_controls_bounded_repeats(sample, stages, outcome):
    stages["sample"]["judge_review"]["project_outcome"] = outcome
    assert request(sample["proposal"]).status_code == 200
    rounds = 3 if outcome in {"MODIFY", "REJECT"} else 1
    assert len(stages["calls"]) == rounds * 5 + 1
    assert request(sample["proposal"]).json()["analysis_rounds"] == rounds


@pytest.mark.parametrize("cost,budget,gap", [
    (0.3, 0.1, 0.2), (90, 120, 0), (0, 0, 0),
    (None, 100, None), (100, None, None), (None, None, None),
])
def test_decimal_budget_and_unknowns(sample, stages, isolated, cost, budget, gap):
    isolated[0] = cost
    proposal = {**sample["proposal"], "estimated_cost": cost, "available_budget": budget, "currency": "USD"}
    response = request(proposal)
    assert response.status_code == 200, response.text
    report = Report.model_validate(response.json())
    assert report.budget_figures.budget_gap == gap
    assert report.budget_figures.currency == "USD"
    assert report.proposal.model_dump(mode="json") == {**proposal, "estimated_cost": None}
    for _, payload in stages["calls"]:
        assert payload["budget_figures"] == report.budget_figures.model_dump(mode="json")


@pytest.mark.parametrize("failure", [
    TimeoutError("private-secret"), LLMError("private-secret"), "not JSON", "{}",
    json.dumps({"role": "demand", "source_ids": ["invented"]}),
])
def test_one_analyst_failure_preserves_siblings(sample, stages, failure):
    stages["analyst_errors"]["demand"] = failure
    response = request(sample["proposal"])
    assert response.status_code == 200
    report = Report.model_validate(response.json())
    unavailable = next(result for result in report.results if result.role == "demand")
    assert unavailable.availability == "unavailable"
    assert unavailable.verdict == "unknown"
    assert unavailable.error
    assert unavailable.source_ids == []
    assert "private-secret" not in response.text
    for result in report.results[1:]:
        assert result.model_dump(mode="json") == next(r for r in sample["results"] if r["role"] == result.role)
    assert len(stages["calls"]) == 7
    assert stages["calls"][5][1]["results"][0]["availability"] == "unavailable"


@pytest.mark.parametrize("change", ["role", "sources", "unavailable"])
def test_invalid_analyst_fields_and_unknown_source_ids(sample, stages, change):
    result = deepcopy(sample["results"][0])
    if change == "role":
        result["role"] = "budget"
    elif change == "sources":
        result["source_ids"] = ["invented"]
    else:
        result.update(availability="unavailable", error="Model must not choose this", verdict="unknown", key_points=[], assumptions=[], source_ids=[])
    stages["analyst_errors"]["demand"] = json.dumps(result)
    response = request(sample["proposal"])
    assert response.status_code == 200
    assert response.json()["results"][0]["availability"] == "unavailable"
    assert len(stages["calls"]) == 7


@pytest.mark.parametrize("failure", [TimeoutError("private-secret"), ValueError("private-secret")])
def test_judge_failure_never_recommends_or_passes(sample, stages, failure):
    stages["judge_error"] = failure
    response = request(sample["proposal"])
    assert response.status_code == 200
    report = Report.model_validate(response.json())
    assert report.judge_review.availability == "unavailable"
    assert report.judge_review.status == "INSUFFICIENT_EVIDENCE"
    assert report.judge_review.project_outcome == "INSUFFICIENT_EVIDENCE"
    assert report.recommendation.outcome == "INSUFFICIENT_EVIDENCE"
    assert len(stages["calls"]) == 5
    assert "private-secret" not in response.text


def test_explicit_unavailable_judge_skips_recommendation(sample, stages):
    unavailable = json.loads((EXAMPLES / "report-unavailable.json").read_text(encoding="utf-8"))
    sample["judge_review"] = unavailable["judge_review"]
    response = request(sample["proposal"])
    assert response.status_code == 200
    assert response.json()["recommendation"]["outcome"] == "INSUFFICIENT_EVIDENCE"
    assert len(stages["calls"]) == 5


def test_recommendation_failure_is_readable_http_error(sample, stages):
    stages["recommendation_error"] = LLMError("private-secret")
    response = request(sample["proposal"])
    assert response.status_code == 502
    assert "odporúčanie" in response.json()["detail"]
    assert "private-secret" not in response.text
    assert len(stages["calls"]) == 6


def test_configuration_errors_are_not_retried(sample, stages):
    stages["analyst_errors"]["demand"] = LLMConfigurationError("private-secret")
    response = request(sample["proposal"])
    assert response.status_code == 503
    assert len(stages["calls"]) == 4
    assert "private-secret" not in response.text


def test_invalid_judge_schema_becomes_unavailable(sample, stages):
    sample["judge_review"] = {"status": "PASS"}
    response = request(sample["proposal"])
    assert response.status_code == 200
    assert response.json()["judge_review"]["status"] == "INSUFFICIENT_EVIDENCE"
    assert response.json()["recommendation"]["outcome"] == "INSUFFICIENT_EVIDENCE"
    assert len(stages["calls"]) == 5


def test_invalid_recommendation_schema_is_http_error(sample, stages):
    sample["recommendation"] = {"outcome": "INVALID"}
    response = request(sample["proposal"])
    assert response.status_code == 502
    assert len(stages["calls"]) == 6


def test_review_payload_mutation_cannot_change_originals(sample, stages):
    original_judge = stages["reviews"][0]

    async def mutating_judge(payload):
        result = await original_judge(payload)
        payload["proposal"]["available_budget"] = 0
        payload["budget_figures"]["budget_gap"] = 0
        payload["context"]["sources"].clear()
        return result

    stages["reviews"] = (mutating_judge, stages["reviews"][1])
    response = request(sample["proposal"])
    assert response.status_code == 200
    for key in ("proposal", "context", "budget_figures"):
        assert response.json()[key] == ({**sample[key], "estimated_cost": None} if key == "proposal" else sample[key])
        assert stages["calls"][-1][1][key] == ({**sample[key], "estimated_cost": None} if key == "proposal" else sample[key])


def test_unrepresentable_gap_is_clear_error_before_model_calls(sample, stages, isolated):
    isolated[0] = 1.0
    response = request({**sample["proposal"], "estimated_cost": 1.0, "available_budget": 1e-20})
    assert response.status_code == 422
    assert stages["calls"] == []


def test_live_configuration_error_uses_real_adapters(sample, monkeypatch):
    async def forbid_llm(*args, **kwargs):
        raise LLMConfigurationError("missing API key")

    app.dependency_overrides[get_llm_client] = lambda: forbid_llm
    response = request(sample["proposal"])
    assert response.status_code == 503
    assert "Konfigurácia" in response.json()["detail"]


@pytest.mark.parametrize("body", ["{", "null", "[]", "{}", '{"description": "x"}'])
def test_invalid_request_json_and_missing_fields(body, stages):
    assert request(body, raw=True).status_code == 422
    assert stages["calls"] == []


@pytest.mark.parametrize("field,value", [
    ("estimated_cost", -1), ("available_budget", "100"), ("currency", "eur"),
    ("description", " "), ("location", None), ("unexpected", True),
])
def test_invalid_request_fields(sample, stages, field, value):
    assert request({**sample["proposal"], field: value}).status_code == 422
    assert stages["calls"] == []


@pytest.mark.parametrize("contents", [None, "{", "{}", "invalid UTF-8"])
def test_missing_invalid_context_before_model_calls(sample, stages, monkeypatch, tmp_path, contents):
    path = tmp_path / "context.json"
    if contents == "invalid UTF-8":
        path.write_bytes(b"\xff")
    elif contents is not None:
        path.write_text(contents, encoding="utf-8")
    monkeypatch.setenv("ASSESS_CONTEXT_PATH", str(path))
    response = request(sample["proposal"])
    assert response.status_code == 503
    assert stages["calls"] == []


def test_context_rejects_unknown_source_ids(sample, stages, monkeypatch, tmp_path):
    context = deepcopy(sample["context"])
    context["region_summary"]["source_ids"] = ["invented"]
    path = tmp_path / "context.json"
    path.write_text(json.dumps(context), encoding="utf-8")
    monkeypatch.setenv("ASSESS_CONTEXT_PATH", str(path))
    assert request(sample["proposal"]).status_code == 503
    assert stages["calls"] == []


def test_saved_demo_without_live_integration_or_calls(sample):
    async def forbid_llm(*args, **kwargs):
        raise AssertionError("Saved demo must not call any model")

    app.dependency_overrides[get_llm_client] = lambda: forbid_llm
    response = request(sample["proposal"], "/assess?mode=saved_demo")
    assert response.status_code == 200
    report = Report.model_validate(response.json())
    assert report.mode == "saved_demo"
    assert report.model_dump(mode="json") == sample


def test_saved_demo_rejects_different_inputs(sample, stages):
    response = request({**sample["proposal"], "available_budget": 1}, "/assess?mode=saved_demo")
    assert response.status_code == 409
    assert stages["calls"] == []


def test_saved_snapshot_always_has_saved_label(sample, monkeypatch, tmp_path):
    sample["mode"] = "live"
    path = tmp_path / "captured.json"
    path.write_text(json.dumps(sample), encoding="utf-8")
    monkeypatch.setenv("ASSESS_SAVED_REPORT_PATH", str(path))
    response = request(sample["proposal"], "/assess?mode=saved_demo")
    assert response.status_code == 200
    assert response.json()["mode"] == "saved_demo"


@pytest.mark.parametrize("file", ["report-missing-data.json", "report-unavailable.json"])
def test_saved_scenarios_preserve_originals(monkeypatch, file):
    path = EXAMPLES / file
    sample = json.loads(path.read_text(encoding="utf-8"))
    monkeypatch.setenv("ASSESS_SAVED_REPORT_PATH", str(path))
    response = request(sample["proposal"], "/assess?mode=saved_demo")
    assert response.status_code == 200
    assert response.json() == sample


@pytest.mark.parametrize("text", [None, "{", "{}"])
def test_missing_invalid_saved_report(sample, monkeypatch, tmp_path, text):
    path = tmp_path / "saved.json"
    if text is not None:
        path.write_text(text, encoding="utf-8")
    monkeypatch.setenv("ASSESS_SAVED_REPORT_PATH", str(path))
    assert request(sample["proposal"], "/assess?mode=saved_demo").status_code == 503


def test_invalid_mode_cannot_silently_select_saved_demo(sample, stages):
    assert request(sample["proposal"], "/assess?mode=automatic").status_code == 422
    assert stages["calls"] == []


def test_cancellation_propagates_without_turning_into_unavailability(sample):
    async def cancelled(*args, **kwargs):
        raise asyncio.CancelledError()

    async def run():
        with pytest.raises(asyncio.CancelledError):
            await assessment.run_analysts(
                Proposal.model_validate(sample["proposal"]),
                PreparedContext.model_validate(sample["context"]),
                assessment.calculate_budget(Proposal.model_validate(sample["proposal"])),
                call_llm=cancelled,
            )

    asyncio.run(run())


def test_default_live_context_validates_and_saved_fixture_stays_synthetic(monkeypatch):
    monkeypatch.delenv("ASSESS_CONTEXT_PATH", raising=False)
    context = assessment.load_context()
    assert context.region_summary.kind == "observed"
    assert {"geo-poi-kocr", "psk-counter-2024"} <= {
        source.id for source in context.sources
    }
    assert len(context.similar_projects) == 3
    assert all(project.kind == "observed" for project in context.similar_projects)
    saved = json.loads((EXAMPLES / "report.json").read_text(encoding="utf-8"))
    assert saved["mode"] == "saved_demo"
    assert saved["context"]["region_summary"]["kind"] == "synthetic"
