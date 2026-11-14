"""Deterministic comparisons of a conditional LLM estimate with user funding."""
from decimal import Decimal, ROUND_HALF_UP
from shared.contracts import BudgetAnalysis, CostEstimate


def calculate_budget_analysis(estimate: CostEstimate, budget: float | None) -> BudgetAnalysis:
    def rounded(value):
        return float(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
    def gap(cost):
        if cost is None or budget is None:
            return None
        return rounded(max(Decimal(0), Decimal(str(cost)) - Decimal(str(budget))))
    cost = estimate.estimated_cost
    remaining = None if cost is None or budget is None else rounded(max(Decimal(0), Decimal(str(budget)) - Decimal(str(cost))))
    coverage = None if cost is None or cost == 0 or budget is None else rounded(Decimal(str(budget)) / Decimal(str(cost)) * 100)
    return BudgetAnalysis(remaining_budget=remaining, coverage_percent=coverage,
                          low_cost_gap=gap(estimate.low), high_cost_gap=gap(estimate.high))
