"""Offline #11 behavior checks; fakes never validate a live model's reasoning."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import AsyncMock

from investadvisor.review import (
    JudgeResponseError,
    RecommendationResponseError,
    make_recommendation,
    review_analyses,
    unavailable_judge_review,
)
from shared.contracts import (
    AnalystResult, BudgetFigures, JudgeReview, PreparedContext, Proposal, Report,
)
from shared.review_prompts import JUDGE_PROMPT, RECOMMENDATION_PROMPT


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def fixture(name="report-judge-warning.json"):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.report = fixture()
        self.proposal = Proposal.model_validate(self.report["proposal"])
        self.context = PreparedContext.model_validate(self.report["context"])
        self.figures = BudgetFigures.model_validate(self.report["budget_figures"])
        self.results = [AnalystResult.model_validate(item) for item in self.report["results"]]
        self.judge = JudgeReview.model_validate(self.report["judge_review"])

    def inputs(self):
        return self.proposal, self.context, self.figures, self.results

    async def test_one_judge_then_one_recommendation_with_identical_complete_inputs(self):
        client = AsyncMock(side_effect=[
            json.dumps(self.report["judge_review"]),
            json.dumps(self.report["recommendation"]),
        ])
        judge = await review_analyses(*self.inputs(), call_llm=client)
        recommendation = await make_recommendation(*self.inputs(), judge, call_llm=client)
        self.assertEqual(client.await_count, 2)
        first, second = client.await_args_list
        self.assertEqual(first.args[0], JUDGE_PROMPT)
        self.assertEqual(second.args[0], RECOMMENDATION_PROMPT)
        expected = {key: self.report[key] for key in (
            "proposal", "context", "budget_figures", "results",
        )}
        self.assertEqual(first.args[1], expected)
        self.assertEqual(second.args[1], {**expected, "judge_review": self.report["judge_review"], "scoring": self.report["scoring"]})
        # A valid source ID can still accompany unsupported prose. The prepared
        # Judge response flags it, and the prepared recommendation addresses it.
        self.assertEqual(judge.issues[0].role, "demand")
        self.assertEqual(judge.issues[0].severity, "error")
        self.assertTrue(recommendation.rationale)
        self.assertEqual(recommendation.outcome, "REJECT")
        assembled = Report.model_validate({
            **self.report, "judge_review": judge.model_dump(),
            "recommendation": recommendation.model_dump(),
        })
        self.assertEqual(assembled.proposal, self.proposal)

    async def test_support_requires_threshold_no_blockers_and_sufficient_evidence(self):
        ready = Report.model_validate(fixture("report-cottage-accepted.json"))
        for status, issues, blockers, score, allowed in [
            ("PASS", [], [], 7, True),
            ("WARN", [{"role":"all", "severity":"warning", "message":"Menšia výhrada."}], [], 7, True),
            ("WARN", [{"role":"all", "severity":"error", "message":"Nepodložené tvrdenie."}], [], 8, False),
            ("PASS", [], ["Doložená kritická prekážka."], 8, False),
            ("PASS", [], [], 6, False),
            ("INSUFFICIENT_EVIDENCE", [], [], 8, False),
        ]:
            with self.subTest(status=status, score=score, blockers=blockers):
                data=ready.judge_review.model_dump()
                data.update(status=status, issues=issues, blockers=blockers)
                for entry in data["scores"]: entry["score"] = score
                review=JudgeReview.model_validate(data)
                client=AsyncMock(return_value=json.dumps({**ready.recommendation.model_dump(), "outcome":"SUPPORT"}))
                args=ready.proposal,ready.context,ready.budget_figures,ready.results,review
                if allowed:
                    self.assertEqual((await make_recommendation(*args,call_llm=client)).outcome,"SUPPORT")
                else:
                    with self.assertRaises(RecommendationResponseError):
                        await make_recommendation(*args,call_llm=client)
                self.assertEqual(client.await_count,1)

    async def test_known_rejection_can_remain_negative_with_other_unknowns(self):
        baseline = Report.model_validate(fixture("report.json"))
        review_data = {
            **baseline.judge_review.model_dump(), "status": "PASS", "project_outcome": "REJECT",
            "issues": [], "summary": "Analýza verne opisuje nefinancovateľný návrh a neznámy dopyt.",
        }
        recommendation_data = {
            **baseline.recommendation.model_dump(), "outcome": "REJECT",
            "rationale": [
                "Chýbajúce financovanie 30 000 EUR nie je potvrdené.",
                "Dopyt zostáva neznámy; tento záver nedopĺňa chýbajúce pozorovania.",
            ],
        }
        client = AsyncMock(side_effect=[json.dumps(review_data), json.dumps(recommendation_data)])
        args = baseline.proposal, baseline.context, baseline.budget_figures, baseline.results
        judge = await review_analyses(*args, call_llm=client)
        result = await make_recommendation(*args, judge, call_llm=client)
        self.assertEqual(judge.status, "PASS")
        self.assertEqual(result.outcome, "REJECT")
        self.assertEqual(client.await_count, 2)

    async def test_unavailable_judge_returns_insufficient_without_any_model_call(self):
        client = AsyncMock(side_effect=AssertionError("Must not call the model"))
        review = unavailable_judge_review()
        self.assertEqual(review.availability, "unavailable")
        self.assertEqual(review.status, "INSUFFICIENT_EVIDENCE")
        result = await make_recommendation(*self.inputs(), review, call_llm=client)
        self.assertEqual(result.outcome, "INSUFFICIENT_EVIDENCE")
        self.assertEqual(len(result.rationale), 2)
        self.assertTrue(result.limitations)
        client.assert_not_awaited()

    async def test_missing_budget_and_failed_analyst_are_preserved_in_both_payloads(self):
        for name in ("report-missing-data.json", "report-unavailable.json"):
            with self.subTest(name=name):
                data = fixture(name)
                proposal = Proposal.model_validate(data["proposal"])
                context = PreparedContext.model_validate(data["context"])
                figures = BudgetFigures.model_validate(data["budget_figures"])
                results = [AnalystResult.model_validate(item) for item in data["results"]]
                # An available Judge can review a partial analyst result. The
                # separate unavailable-review path is covered above.
                review = {**data["judge_review"], "availability": "ok", "error": None}
                if not review["scores"]:
                    review["scores"] = deepcopy(self.report["judge_review"]["scores"])
                recommendation = deepcopy(data["recommendation"])
                recommendation["rationale"] = ["Chýbajú dôležité podklady.", "Neznáme údaje nemožno nahradiť predpokladanými faktmi."]
                client = AsyncMock(side_effect=[json.dumps(review), json.dumps(recommendation)])
                judge = await review_analyses(proposal, context, figures, results, call_llm=client)
                await make_recommendation(proposal, context, figures, results, judge, call_llm=client)
                for call in client.await_args_list:
                    self.assertEqual(call.args[1]["results"], data["results"])
                    self.assertEqual(call.args[1]["budget_figures"], data["budget_figures"])

    async def test_bad_judge_json_schema_or_model_unavailable_is_rejected_once(self):
        valid = json.dumps(self.report["judge_review"])
        responses = ["not JSON", "{}", "[]", valid + " trailing", "```json\n" + valid + "\n```",
                     json.dumps(unavailable_judge_review().model_dump()),
                     json.dumps({**self.report["judge_review"], "status": "PASS"}),
                     json.dumps({**self.report["judge_review"], "tools": []})]
        for response in responses:
            with self.subTest(response=response):
                client = AsyncMock(return_value=response)
                with self.assertRaises(JudgeResponseError):
                    await review_analyses(*self.inputs(), call_llm=client)
                self.assertEqual(client.await_count, 1)

    async def test_invalid_or_overlong_recommendations_are_not_repaired_or_retried(self):
        base = self.report["recommendation"]
        responses = ["not JSON", "{}", "[]", json.dumps({**base, "tools": []})]
        for field, value in [
            ("rationale", ["Jeden dôvod."]), ("rationale", ["Dôvod."] * 5),
            ("changes_or_next_steps", ["Krok."] * 4), ("limitations", []),
        ]:
            responses.append(json.dumps({**base, field: value}))
        for response in responses:
            with self.subTest(response=response):
                client = AsyncMock(return_value=response)
                with self.assertRaises(RecommendationResponseError):
                    await make_recommendation(*self.inputs(), self.judge, call_llm=client)
                self.assertEqual(client.await_count, 1)

    async def test_application_input_errors_do_not_spend_calls(self):
        inputs = [
            (self.proposal, self.context, self.figures, self.results[:3]),
            (self.proposal, self.context, self.figures, [self.results[0]] * 4),
            (Proposal.model_validate({**self.report["proposal"], "currency": "USD"}),
             self.context, self.figures, self.results),
        ]
        for args in inputs:
            with self.subTest(args=args):
                client = AsyncMock()
                with self.assertRaises(ValueError) as caught:
                    await review_analyses(*args, call_llm=client)
                self.assertNotIsInstance(caught.exception, JudgeResponseError)
                with self.assertRaises(ValueError):
                    await make_recommendation(*args, self.judge, call_llm=client)
                client.assert_not_awaited()

    async def test_provider_errors_and_cancellation_propagate_without_retry(self):
        for error in (TimeoutError("timeout"), RuntimeError("provider failed"),
                      ValueError("bad configuration"), asyncio.CancelledError()):
            for function in (review_analyses, make_recommendation):
                with self.subTest(error=type(error).__name__, function=function.__name__):
                    client = AsyncMock(side_effect=error)
                    args = self.inputs() + ((self.judge,) if function is make_recommendation else ())
                    with self.assertRaises(type(error)) as caught:
                        await function(*args, call_llm=client)
                    self.assertIs(caught.exception, error)
                    self.assertEqual(client.await_count, 1)

    async def test_client_mutations_cannot_edit_inputs_or_bypass_support_gate(self):
        before = deepcopy(self.report)

        async def client(prompt, payload):
            payload["proposal"]["goals"].clear()
            payload["context"]["sources"].clear()
            payload["budget_figures"]["budget_gap"] = 0
            payload["results"][0]["summary"] = "Zmenené."
            if prompt == JUDGE_PROMPT:
                return json.dumps(self.report["judge_review"])
            payload["judge_review"]["project_outcome"] = "SUPPORT"
            payload["judge_review"]["issues"].clear()
            return json.dumps({**self.report["recommendation"], "outcome": "SUPPORT"})

        judge = await review_analyses(*self.inputs(), call_llm=client)
        with self.assertRaises(RecommendationResponseError):
            await make_recommendation(*self.inputs(), judge, call_llm=client)
        self.assertEqual(self.proposal.model_dump(mode="json"), before["proposal"])
        self.assertEqual(self.context.model_dump(mode="json"), before["context"])
        self.assertEqual(self.figures.model_dump(mode="json"), before["budget_figures"])
        self.assertEqual([result.model_dump(mode="json") for result in self.results], before["results"])
        self.assertEqual(judge.model_dump(mode="json"), before["judge_review"])


class ReviewPromptTests(unittest.TestCase):
    def test_plain_prompt_schemas_match_wire_fields_and_agreed_output_bounds(self):
        for prompt, contract in ((JUDGE_PROMPT, JudgeReview), (RECOMMENDATION_PROMPT, None)):
            schema = json.loads(prompt.split("JSON schema:\n", 1)[1])
            self.assertEqual(schema["type"], "object")
            self.assertFalse(schema["additionalProperties"])
            if contract:
                self.assertEqual(schema, contract.model_json_schema())
            else:
                self.assertEqual(schema["properties"]["rationale"]["minItems"], 2)
                self.assertEqual(schema["properties"]["rationale"]["maxItems"], 4)
                self.assertEqual(schema["properties"]["changes_or_next_steps"]["maxItems"], 3)


if __name__ == "__main__":
    unittest.main()
