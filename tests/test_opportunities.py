"""Place-first recommendation: batch six calls, all candidates, deterministic choice."""
import asyncio
from copy import deepcopy
import json
from pathlib import Path

import httpx
import pytest

from backend.main import app,get_llm_client
from backend.opportunities import OpportunityReport,OpportunityRequest,recommend_opportunities
from shared.prompts import ROLE_INSTRUCTIONS

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def saved():
    return json.loads((ROOT/'examples/opportunities-accepted.json').read_text())


def test_saved_comparisons_have_no_user_facility_selection():
    for name in ('opportunities.json','opportunities-accepted.json'):
        report=OpportunityReport.model_validate_json((ROOT/'examples'/name).read_text())
        assert set(report.request.model_dump())=={'location','description','available_budget','currency','goals'}
        assert {c.id for c in report.candidates}=={'parking','cottage','toilets'}
        assert all(len(c.report.judge_review.scores)==20 for c in report.candidates)


@pytest.mark.parametrize('case',['normal','no_qualified','two_accepted','retry','unavailable_role','unavailable_judge','bad_judge','wrong_final','internal_consistency','unknown_improvement_source','unknown_improvement_line'])
def test_place_first_pipeline_six_batched_calls(monkeypatch,saved,case):
    monkeypatch.delenv('ASSESS_CONTEXT_PATH',raising=False)
    requests=[];started=set();barrier=None;attempts={}
    fixture=deepcopy(saved)
    if case=='no_qualified':fixture=json.loads((ROOT/'examples/opportunities.json').read_text())
    if case=='internal_consistency':
        for c in fixture['candidates']:
            for score in c['report']['judge_review']['scores']:
                if score['criterion'] in {'evidence_strength','cross_consistency','delivery_readiness','public_value'}: score.update(evidence_kind='assessment',source_ids=[])
    if case=='two_accepted':
        for c in fixture['candidates']:
            if c['id']=='parking':
                c['report']['judge_review']=deepcopy(fixture['candidates'][2]['report']['judge_review'])
                for score in c['report']['judge_review']['scores']:score['score']=9
    async def llm(prompt,payload):
        nonlocal barrier
        requests.append((prompt,deepcopy(payload)))
        role=next((r for r,text in ROLE_INSTRUCTIONS.items() if text in prompt),None)
        assert {c['candidate_id'] for c in payload['candidates']}=={'parking','cottage','toilets'}
        assert payload['request']==fixture['request']
        if role:
            started.add(role)
            if barrier is None:barrier=asyncio.Event()
            if len(started)==4:barrier.set()
            await asyncio.wait_for(barrier.wait(),2)
            attempts[role]=attempts.get(role,0)+1
            if role=='demand' and case in {'retry','unavailable_role'} and (attempts[role]==1 or case=='unavailable_role'):
                raise TimeoutError('private-provider-body')
            return json.dumps({'candidates':[{'candidate_id':c['id'],'result':next(r for r in c['report']['results'] if r['role']==role)} for c in fixture['candidates']]})
        if 'Your role is Judge.' in prompt:
            assert len(started)==4
            if case=='unavailable_judge':raise TimeoutError('private-provider-body')
            if case=='bad_judge':return '{}'
            return json.dumps({'candidates':[{'candidate_id':c['id'],'review':c['report']['judge_review']} for c in fixture['candidates']]})
        assert 'Your role is to write the final recommendation.' in prompt
        result={'rationale':fixture['rationale'],'limitations':fixture['limitations'],'candidates':[]}
        for c in payload['candidates']:
            rec=deepcopy(next(x['report']['recommendation'] for x in fixture['candidates'] if x['id']==c['candidate_id']))
            rec['outcome']='SUPPORT' if case=='wrong_final' else c['judge_review']['project_outcome']
            if case in {'unknown_improvement_source','unknown_improvement_line'}:
                rec['improvements']=[dict(title='Menší rozsah',rationale='Nižšie náklady',
                    tradeoff='Menšia kapacita',cost_basis='Podmienený odhad',
                    cost_line_index=0 if case=='unknown_improvement_line' else None,
                    proposed_quantity=1 if case=='unknown_improvement_line' else None,
                    proposed_unit_cost=100 if case=='unknown_improvement_line' else None,
                    source_ids=['invented'] if case=='unknown_improvement_source' else [])]
            result['candidates'].append({'candidate_id':c['candidate_id'],'recommendation':rec})
        return json.dumps(result)
    app.dependency_overrides[get_llm_client]=lambda:llm
    async def run():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test') as client:
            return await client.post('/recommend',json=fixture['request'])
    try:response=asyncio.run(run())
    finally:app.dependency_overrides.clear()
    if case in {'wrong_final','unknown_improvement_source','unknown_improvement_line'}:
        assert response.status_code==502
        return
    assert response.status_code==200,response.text
    report=OpportunityReport.model_validate(response.json())
    expected_calls=5 if case in {'unavailable_judge','bad_judge'} else 7 if case in {'retry','unavailable_role'} else 6
    assert len(requests)==expected_calls
    assert 'private-provider-body' not in response.text
    if case in {'unavailable_role','unavailable_judge','bad_judge'}:
        assert report.recommended_candidate_id is None
        assert report.decision=='INSUFFICIENT_EVIDENCE'
    elif case=='no_qualified':
        assert report.decision=='NO_RECOMMENDATION';assert report.recommended_candidate_id is None
    else:
        assert report.recommended_candidate_id==('parking' if case=='two_accepted' else 'toilets')
        assert report.decision=='RECOMMENDED'
    assert all(c.report.analysis_rounds==1 for c in report.candidates)


def test_selection_cannot_be_invented_or_mapped_to_original_cottage(saved):
    saved['recommended_candidate_id']='cottage'
    with pytest.raises(ValueError):OpportunityReport.model_validate(saved)
    saved['recommended_candidate_id']='toilets';saved['candidates'][0]['report']['proposal']['location']='Elsewhere'
    with pytest.raises(ValueError):OpportunityReport.model_validate(saved)
