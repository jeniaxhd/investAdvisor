"""Boundary and failure checks for the score gate, independent of LLM reasoning."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from backend.assessment import load_context
from investadvisor.review import JudgeResponseError, review_analyses, unavailable_judge_review
from shared.contracts import CriterionScore, JudgeReview, Report
from shared.rubric import RUBRIC
from shared.scoring import summarize_scores, outcome_for

ROOT = Path(__file__).resolve().parents[1]

@pytest.fixture
def ready():
    return Report.model_validate_json((ROOT/'examples/report-cottage-accepted.json').read_text())


def test_fixed_rubric_has_four_criteria_per_area():
    assert len({c['id'] for c in RUBRIC}) == 20
    for group in ('demand','location','economics','budget','judge'):
        assert sum(c['group']==group for c in RUBRIC) == 4


@pytest.mark.parametrize('total,decision', [(139,'NOT_RECOMMENDED'),(140,'ACCEPTED'),(141,'ACCEPTED')])
def test_threshold_uses_exact_mean_including_boundary(ready,total,decision):
    for s in ready.judge_review.scores: s.score=7
    ready.judge_review.scores[0].score += total-140
    summary=summarize_scores(ready.judge_review,ready.budget_figures,ready.results)
    assert summary.average == total/20
    assert summary.decision == decision
    assert summary.threshold == 7


@pytest.mark.parametrize('score',[0,11,1.5,True,'7'])
def test_scores_are_strict_integers_between_one_and_ten(ready,score):
    data=ready.judge_review.scores[0].model_dump(); data['score']=score
    with pytest.raises(ValidationError): CriterionScore.model_validate(data)


@pytest.mark.parametrize('change',['duplicate','missing','unknown'])
def test_missing_duplicate_and_unknown_criteria_cannot_shrink_denominator(ready,change):
    data=ready.judge_review.model_dump()
    if change=='duplicate': data['scores'][-1]=deepcopy(data['scores'][0])
    elif change=='missing': data['scores'].pop()
    else: data['scores'][0]['criterion']='invented'
    with pytest.raises(ValidationError): JudgeReview.model_validate(data)


@pytest.mark.parametrize('block',['funding_gap','critical','error','unknown_cost','unavailable'])
def test_high_average_cannot_mask_a_blocker_or_missing_assessment(ready,block):
    judge=ready.judge_review
    figures=ready.budget_figures
    if block=='funding_gap': figures=figures.model_copy(update={'available_budget':200000,'budget_gap':40000})
    elif block=='critical': judge=judge.model_copy(update={'blockers':['Doložená kritická prekážka.']})
    elif block=='error':
        from shared.contracts import JudgeIssue
        judge=judge.model_copy(update={'issues':[JudgeIssue(role='all',severity='error',message='Rozpor.')]})
    elif block=='unknown_cost': figures=figures.model_copy(update={'estimated_cost':None,'budget_gap':None})
    else: judge=unavailable_judge_review()
    result=summarize_scores(judge,figures,ready.results)
    assert result.decision != 'ACCEPTED'


def test_llm_cannot_omit_scorecard_or_invent_a_source(ready):
    for kind in ('missing','source'):
        data=ready.judge_review.model_dump()
        if kind=='missing':data['scores']=[]
        else:data['scores'][0]['source_ids']=['not-supplied']
        client=AsyncMock(return_value=json.dumps(data))
        with pytest.raises(JudgeResponseError):
            asyncio.run(review_analyses(ready.proposal,ready.context,ready.budget_figures,ready.results,call_llm=client))
        assert client.await_count == 1


def test_report_rejects_tampered_average_and_recommendation(ready):
    data=ready.model_dump()
    data['scoring']['average']=10
    with pytest.raises(ValidationError):Report.model_validate(data)
    data=ready.model_dump();data['recommendation']['outcome']='REJECT'
    with pytest.raises(ValidationError):Report.model_validate(data)


def test_real_cottage_pack_contains_dated_statistics_and_no_invented_cost(monkeypatch,ready):
    monkeypatch.delenv('ASSESS_CONTEXT_PATH',raising=False)
    context=load_context(ready.proposal)
    assert len(context.similar_projects)==5
    assert all(p.amount is None for p in context.similar_projects)
    stats={(s.scope,s.label):s for s in context.statistics}
    assert stats['Kyčera','Prenocovania'].value==6
    assert stats['Grófske chyžky','Tržby za ubytovanie'].value==4502.5
    assert stats['Informačné stredisko Nová Sedlica','Ubytovaní hostia'].value==119
    assert all(s.period=='2024' for s in context.statistics[:9])
    # The accepted counterfactual must never enter live model context.
    assert not any('300 000' in n.text for n in context.funding_notes)


def test_cross_consistency_observes_analyses_without_inventing_external_sources(ready):
    data=next(s.model_dump() for s in ready.judge_review.scores if s.criterion=='cross_consistency')
    data.update(evidence_kind='observed', source_ids=[])
    score=CriterionScore.model_validate(data)
    assert score.evidence_kind=='assessment'
    assert score.source_ids==[]
    data['criterion']='unmet_need'
    with pytest.raises(ValidationError): CriterionScore.model_validate(data)
    data['evidence_kind']='assessment'
    with pytest.raises(ValidationError): CriterionScore.model_validate(data)


@pytest.mark.parametrize('criterion',['evidence_strength','cross_consistency','delivery_readiness','public_value'])
def test_all_four_judge_criteria_use_internal_assessment_provenance(ready,criterion):
    data=next(s.model_dump() for s in ready.judge_review.scores if s.criterion==criterion)
    for kind in ('observed','assessment'):
        data.update(evidence_kind=kind,source_ids=[])
        assert CriterionScore.model_validate(data).evidence_kind=='assessment'
