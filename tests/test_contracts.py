"""Offline integration checks for the handoff fixtures and safety invariants."""

from copy import deepcopy
import json
from pathlib import Path
import unittest

from pydantic import ValidationError

from shared.contracts import BudgetFigures, PreparedContext, Report
from shared.prompts import ANALYST_PROMPTS

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def fixture(name="report.json"):
    return json.loads((EXAMPLES / name).read_text())


class ContractTests(unittest.TestCase):
    def test_all_report_fixtures_validate(self):
        for path in EXAMPLES.glob("report*.json"):
            with self.subTest(path=path.name):
                report = Report.model_validate_json(path.read_text())
                self.assertEqual(report.mode, "saved_demo")
                # JSON consumed by frontend survives full Pydantic round trip.
                self.assertEqual(json.loads(report.model_dump_json()), json.loads(path.read_text()))

    def test_independent_context_and_proposal_match_sample(self):
        sample = fixture()
        self.assertEqual(fixture("context.json"), sample["context"])
        self.assertEqual(fixture("proposal.json"), sample["proposal"])

    def test_gap_handles_decimals_and_budget_surplus(self):
        for cost, budget, gap in [(0.3, 0.1, 0.2), (90, 120, 0), (0, 0, 0)]:
            with self.subTest(cost=cost, budget=budget):
                BudgetFigures(estimated_cost=cost, available_budget=budget,
                              budget_gap=gap, currency="EUR")

    def test_unknown_budget_never_becomes_zero(self):
        report = Report.model_validate(fixture("report-missing-data.json"))
        self.assertIsNone(report.budget_figures.budget_gap)
        wrong = report.budget_figures.model_dump()
        wrong["budget_gap"] = 0
        with self.assertRaises(ValidationError):
            BudgetFigures.model_validate(wrong)

    def test_invalid_money_and_gap_are_rejected(self):
        valid = fixture()["budget_figures"]
        for field, value in [("estimated_cost", -1), ("available_budget", float("inf")),
                             ("budget_gap", 0), ("estimated_cost", True),
                             ("estimated_cost", "120000"), ("currency", "eur")]:
            with self.subTest(field=field):
                with self.assertRaises(ValidationError):
                    BudgetFigures.model_validate({**valid, field: value})

    def test_duplicate_roles_rejected(self):
        data = fixture()
        data["results"][0]["role"] = "budget"
        with self.assertRaises(ValidationError):
            Report.model_validate(data)

    def test_unknown_result_source_rejected(self):
        data = fixture()
        data["results"][0]["source_ids"] = ["fabricated"]
        with self.assertRaises(ValidationError):
            Report.model_validate(data)

    def test_duplicate_and_unknown_context_sources_rejected(self):
        context = fixture("context.json")
        for change in ("duplicate", "unknown", "observed_without_source"):
            data = deepcopy(context)
            if change == "duplicate":
                data["sources"].append(data["sources"][0])
            elif change == "unknown":
                data["region_summary"]["source_ids"] = ["fabricated"]
            else:
                data["region_summary"].update(kind="observed", source_ids=[])
            with self.subTest(change=change), self.assertRaises(ValidationError):
                PreparedContext.model_validate(data)

    def test_non_null_comparable_amount_needs_currency(self):
        data = fixture("context.json")
        data["similar_projects"][0]["currency"] = None
        with self.assertRaises(ValidationError):
            PreparedContext.model_validate(data)

    def test_budget_cannot_differ_from_original_proposal(self):
        data = fixture()
        data["proposal"]["available_budget"] = 80000
        with self.assertRaises(ValidationError):
            Report.model_validate(data)

    def test_unavailable_judge_cannot_pass_or_support(self):
        for field, value in [("status", "PASS"), ("project_outcome", "SUPPORT")]:
            data = fixture("report-unavailable.json")
            data["judge_review"][field] = value
            with self.subTest(field=field), self.assertRaises(ValidationError):
                Report.model_validate(data)
        data = fixture("report-unavailable.json")
        data["recommendation"]["outcome"] = "SUPPORT"
        with self.assertRaises(ValidationError):
            Report.model_validate(data)

    def test_unavailable_analyst_cannot_claim_findings(self):
        data = fixture("report-unavailable.json")
        data["results"][0]["key_points"] = ["Nepodložené tvrdenie."]
        with self.assertRaises(ValidationError):
            Report.model_validate(data)

    def test_round_count_is_bounded(self):
        for rounds in (0, 4):
            data = fixture()
            data["analysis_rounds"] = rounds
            with self.subTest(rounds=rounds), self.assertRaises(ValidationError):
                Report.model_validate(data)

    def test_project_outcome_is_independent_of_quality_status(self):
        data = fixture()
        data["judge_review"].update(status="PASS", project_outcome="REJECT", issues=[])
        Report.model_validate(data)

    def test_four_role_prompts_include_parseable_output_schema(self):
        self.assertEqual(set(ANALYST_PROMPTS), {"demand", "location", "economics", "budget"})
        for role, prompt in ANALYST_PROMPTS.items():
            with self.subTest(role=role):
                schema = json.loads(prompt.split("JSON schema:\n", 1)[1])
                self.assertEqual(schema["title"], "AnalystResult")
                self.assertIn(f"Set role to {role}.", prompt)
                self.assertIn("English", prompt)
                self.assertIn("same proposal", prompt.lower())


if __name__ == "__main__":
    unittest.main()
