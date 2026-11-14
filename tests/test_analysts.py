"""Offline checks of the live analyst boundary; never contact Claude in tests."""

import asyncio
from copy import deepcopy
import json
from pathlib import Path
import unittest
from unittest.mock import AsyncMock

from investadvisor.analysts import ANALYSTS, AnalystResponseError, analyze_budget
from shared.contracts import (
    AnalystResult, BudgetFigures, JudgeReview, PreparedContext, Proposal,
)
from shared.prompts import ANALYST_PROMPTS

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def fixture(name="report.json"):
    return json.loads((EXAMPLES / name).read_text(encoding="utf-8"))


class AnalystTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.report = fixture()
        self.proposal = Proposal.model_validate(self.report["proposal"])
        self.context = PreparedContext.model_validate(self.report["context"])
        self.figures = BudgetFigures.model_validate(self.report["budget_figures"])
        # One fake response per role, reused from the existing synthetic saved demo.
        self.responses = {r["role"]: r for r in self.report["results"]}

    async def invoke(self, role, client, **kwargs):
        return await ANALYSTS[role](
            self.proposal, self.context, self.figures, call_llm=client, **kwargs,
        )

    async def test_four_roles_make_one_call_each_with_identical_complete_inputs(self):
        self.assertEqual(tuple(ANALYSTS), ("demand", "location", "economics", "budget"))
        expected_payload = {
            "proposal": self.report["proposal"],
            "context": self.report["context"],
            "budget_figures": self.report["budget_figures"],
            "judge_feedback": None,
        }
        for role in ANALYSTS:
            with self.subTest(role=role):
                client = AsyncMock(return_value=json.dumps(self.responses[role]))
                result = await self.invoke(role, client)
                self.assertIsInstance(result, AnalystResult)
                self.assertEqual(result.model_dump(mode="json"), self.responses[role])
                # Only a system string and plain JSON payload; no tool arguments.
                client.assert_awaited_once_with(ANALYST_PROMPTS[role], expected_payload)

    async def test_all_calls_can_wait_for_each_other_without_serial_dependencies(self):
        started = set()
        all_started = asyncio.Event()

        async def client(prompt, payload):
            role = next(r for r in ANALYSTS if prompt == ANALYST_PROMPTS[r])
            started.add(role)
            if len(started) == 4:
                all_started.set()
            await all_started.wait()
            return json.dumps(self.responses[role])

        results = await asyncio.wait_for(asyncio.gather(*(
            self.invoke(role, client) for role in ANALYSTS
        )), timeout=2)
        self.assertEqual([r.role for r in results], list(ANALYSTS))

    async def test_judge_feedback_keeps_original_inputs_and_negative_result(self):
        review = JudgeReview.model_validate(self.report["judge_review"])
        for role in ANALYSTS:
            with self.subTest(role=role):
                client = AsyncMock(return_value=json.dumps(self.responses[role]))
                result = await self.invoke(role, client, judge_feedback=review)
                payload = client.await_args.args[1]
                self.assertEqual(payload["judge_feedback"], self.report["judge_review"])
                for key in ("proposal", "context", "budget_figures"):
                    self.assertEqual(payload[key], self.report[key])
                self.assertEqual(result.verdict, self.responses[role]["verdict"])
        self.assertEqual(result.verdict, "negative")

    async def test_missing_budget_stays_null_and_unknown(self):
        report = fixture("report-missing-data.json")
        response = next(r for r in report["results"] if r["role"] == "budget")
        client = AsyncMock(return_value=json.dumps(response))
        result = await analyze_budget(
            Proposal.model_validate(report["proposal"]),
            PreparedContext.model_validate(report["context"]),
            BudgetFigures.model_validate(report["budget_figures"]),
            call_llm=client,
        )
        self.assertEqual(result.verdict, "unknown")
        self.assertTrue(result.missing_data)
        payload = client.await_args.args[1]
        self.assertIsNone(payload["budget_figures"]["available_budget"])
        self.assertIsNone(payload["budget_figures"]["budget_gap"])

    async def test_invalid_json_or_schema_is_rejected_without_repair_or_retry(self):
        valid = json.dumps(self.responses["demand"])
        for response in ("", "not JSON", "{}", "[]", valid + " extra text",
                         "```json\n" + valid + "\n```",
                         json.dumps({**self.responses["demand"], "tools": []})):
            with self.subTest(response=response):
                client = AsyncMock(return_value=response)
                with self.assertRaises(AnalystResponseError):
                    await self.invoke("demand", client)
                self.assertEqual(client.await_count, 1)

    async def test_wrong_role_unknown_sources_and_model_unavailable_are_rejected(self):
        unavailable = next(r for r in fixture("report-unavailable.json")["results"]
                           if r["availability"] == "unavailable")
        invalid = [
            {**self.responses["demand"], "role": "budget"},
            {**self.responses["demand"], "source_ids": ["invented-source"]},
            unavailable,
        ]
        for response in invalid:
            with self.subTest(response=response):
                client = AsyncMock(return_value=json.dumps(response))
                with self.assertRaises(AnalystResponseError):
                    await self.invoke("demand", client)
                self.assertEqual(client.await_count, 1)

    async def test_provider_errors_and_cancellation_propagate_without_retry_or_fallback(self):
        for error in (TimeoutError("timeout"), RuntimeError("provider error"),
                      ValueError("missing API configuration"), asyncio.CancelledError()):
            with self.subTest(error=type(error).__name__):
                client = AsyncMock(side_effect=error)
                with self.assertRaises(type(error)) as caught:
                    await self.invoke("demand", client)
                self.assertIs(caught.exception, error)
                self.assertEqual(client.await_count, 1)

    async def test_mismatched_budget_inputs_fail_before_spending_a_model_call(self):
        proposals = [
            {**self.report["proposal"], "estimated_cost": 130000},
            {**self.report["proposal"], "available_budget": 100000},
            {**self.report["proposal"], "currency": "USD"},
        ]
        for proposal in proposals:
            with self.subTest(proposal=proposal):
                client = AsyncMock()
                with self.assertRaises(ValueError) as caught:
                    await analyze_budget(
                        Proposal.model_validate(proposal), self.context, self.figures,
                        call_llm=client,
                    )
                self.assertNotIsInstance(caught.exception, AnalystResponseError)
                client.assert_not_awaited()

    async def test_payload_mutations_cannot_change_originals_or_sibling_payloads(self):
        received = []
        review = JudgeReview.model_validate(self.report["judge_review"])

        async def client(prompt, payload):
            role = next(r for r in ANALYSTS if prompt == ANALYST_PROMPTS[r])
            received.append(deepcopy(payload))
            payload["proposal"]["goals"].clear()
            payload["context"]["sources"].clear()
            payload["budget_figures"]["budget_gap"] = 0
            payload["judge_feedback"]["project_outcome"] = "SUPPORT"
            return json.dumps(self.responses[role])

        for role in ANALYSTS:
            await self.invoke(role, client, judge_feedback=review)
        self.assertTrue(all(payload == received[0] for payload in received))
        self.assertEqual(self.proposal.model_dump(mode="json"), self.report["proposal"])
        self.assertEqual(self.context.model_dump(mode="json"), self.report["context"])
        self.assertEqual(self.figures.model_dump(mode="json"), self.report["budget_figures"])
        self.assertEqual(review.model_dump(mode="json"), self.report["judge_review"])


if __name__ == "__main__":
    unittest.main()
