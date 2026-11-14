import asyncio
from copy import deepcopy
import json
from pathlib import Path
import pytest
from pydantic import ValidationError
from backend.budget_analysis import calculate_budget_analysis
from backend.main import get_review_stages
from shared.contracts import CostEstimate, Improvement, Report
from shared.review_prompts import RECOMMENDATION_PROMPT
from tests.test_cost_scoring import estimate

SAMPLE = json.loads((Path(__file__).resolve().parents[1] / 'examples/report.json').read_text())

def improvement(**changes):
    return dict(title='Build 20 spaces', rationale='Lower initial capital', tradeoff='10 fewer spaces; validate demand before reducing scope', cost_line_index=0, proposed_quantity=20, proposed_unit_cost=5000, cost_basis='Same conditional unit rate; quote required', source_ids=[], **changes)

def test_gap_remaining_coverage_and_cost_range():
    result = calculate_budget_analysis(CostEstimate.model_validate(estimate()), 100000)
    assert result.model_dump() == dict(remaining_budget=0, coverage_percent=66.67, low_cost_gap=20000, high_cost_gap=80000)

def test_remaining_budget():
    assert calculate_budget_analysis(CostEstimate.model_validate(estimate()), 200000).remaining_budget == 50000

def test_unknown_budget_and_zero_cost_do_not_invent_coverage():
    assert calculate_budget_analysis(CostEstimate.model_validate(estimate()), None).coverage_percent is None
    value = estimate(0)
    assert calculate_budget_analysis(CostEstimate.model_validate(value), 100000).coverage_percent is None

def test_unknown_estimate_preserves_unknown_comparisons():
    value = dict(estimate(), estimated_cost=None, low=None, high=None, breakdown=[], missing_data=['Area needed'])
    result = calculate_budget_analysis(CostEstimate.model_validate(value), 100000)
    assert all(item is None for item in result.model_dump().values())

def test_quantified_alternative_requires_cost_inputs():
    value = improvement(); value['proposed_unit_cost'] = None
    with pytest.raises(ValidationError): Improvement.model_validate(value)

def test_unknown_cost_effect_has_no_fabricated_quantity():
    value = improvement(); value['cost_line_index'] = None
    with pytest.raises(ValidationError): Improvement.model_validate(value)

def test_unknown_cost_line_and_source_are_rejected():
    for change in [dict(cost_line_index=9), dict(source_ids=['invented'])]:
        value = deepcopy(SAMPLE); value['cost_estimate'] = estimate(120000)
        entry = improvement(); entry.update(change); value['recommendation']['improvements'] = [entry]
        with pytest.raises(ValidationError): Report.model_validate(value)

def test_recommendation_receives_cost_breakdown_through_real_stage_adapter():
    seen = []
    async def llm(prompt, payload):
        seen.append(payload)
        assert prompt == RECOMMENDATION_PROMPT
        assert payload['cost_estimate']['breakdown'][0]['quantity'] == 30
        return json.dumps(dict(SAMPLE['recommendation'], improvements=[improvement()]))
    value = deepcopy(SAMPLE); value['cost_estimate'] = estimate(120000)
    _, recommend = get_review_stages(llm)
    result = asyncio.run(recommend(value))
    assert result.improvements[0].proposed_quantity == 20
    assert len(seen) == 1

def test_saved_fixtures_roundtrip_without_added_budget_or_improvements():
    assert Report.model_validate(SAMPLE).model_dump(mode='json') == SAMPLE
