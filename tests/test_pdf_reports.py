"""Dossiers preserve decisions and distinguish real evidence from demo inputs."""
import asyncio
from copy import deepcopy
from io import BytesIO
import json
import re
from pathlib import Path

import httpx
from pypdf import PdfReader
import pytest

from backend.main import app, get_llm_client
from backend.opportunities import OpportunityReport
from backend.pdf_reports import render_candidate_pdf, is_cottage_demo

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture
def demo():
    return OpportunityReport.model_validate_json((ROOT/'examples/opportunities-cottage-demo.json').read_text())


def test_cottage_is_highest_scoring_and_assumptions_are_explicit(demo):
    assert demo.recommended_candidate_id=='cottage'
    assert {c.id:c.report.scoring.average for c in demo.candidates}=={'parking':7.15,'cottage':8.55,'toilets':7.55}
    assert all(c.report.mode=='saved_demo' for c in demo.candidates)
    for c in demo.candidates:
        assert all(s.evidence_kind!='observed' for s in c.report.judge_review.scores)
        assert any('hypotetick' in a.lower() for r in c.report.results for a in r.assumptions)


@pytest.mark.parametrize('candidate',['cottage','parking','toilets'])
def test_pdf_endpoint_exports_exact_candidate_without_calling_llm(demo,candidate):
    def forbidden():
        raise AssertionError('PDF export must not resolve the LLM dependency')
    app.dependency_overrides[get_llm_client]=forbidden
    async def post():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test') as client:
            return await client.post(f'/reports/{candidate}.pdf',json=demo.model_dump(mode='json'))
    try:response=asyncio.run(post())
    finally:app.dependency_overrides.clear()
    assert response.status_code==200,response.text[:100] if not response.content.startswith(b'%PDF-') else ''
    assert response.headers['content-type']=='application/pdf'
    assert response.headers['cache-control']=='no-store'
    assert 'attachment;' in response.headers['content-disposition']
    reader=PdfReader(BytesIO(response.content))
    text=re.sub(r'\s+', ' ', '\n'.join(page.extract_text() for page in reader.pages))
    chosen=next(c for c in demo.candidates if c.id==candidate)
    for expected in [chosen.title,'Analýza: Dopyt','Analýza: Lokalita','Analýza: Ekonomika','Analýza: Rozpočet','Zdroje informácií','Čo chýba','Rozpočet','Modelový','Uložené']:
        assert expected in text
    assert '8,55' in text  # Same comparison on all three cover pages.
    assert sum(len(page.get('/Annots',[])) for page in reader.pages)>=10
    if candidate=='cottage':
        for expected in ['208 000','259 600','19 600','1 275','8 250','16 800','482','488','29,1','[supplier-lila]']:
            assert expected in text
        assert 15<=len(reader.pages)<=21
    assert all(len(page.extract_text())>400 for page in reader.pages)


def test_live_and_modified_reports_never_receive_cottage_demo_appendices(demo):
    live=demo.model_copy(deep=True)
    live.mode='live'
    for c in live.candidates:c.report.mode='live'
    assert not is_cottage_demo(live)
    text='\n'.join(p.extract_text() for p in PdfReader(BytesIO(render_candidate_pdf(live,'cottage'))).pages)
    assert 'Export živého výsledku' in text
    assert 'Ekonomika: tri scenáre využitia' not in text
    changed=demo.model_copy(deep=True)
    changed.candidates[0].report.results[0].summary+=' Zmena.'
    assert not is_cottage_demo(changed)


def test_api_rejects_a_forged_decision_and_unknown_candidate(demo):
    payload=demo.model_dump(mode='json');payload['recommended_candidate_id']='parking'
    async def post():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app),base_url='http://test') as client:
            for path,data in [('/reports/cottage.pdf',payload),('/reports/other.pdf',demo.model_dump(mode='json'))]:
                assert (await client.post(path,json=data)).status_code==422
    asyncio.run(post())


def test_pdf_budget_totals_and_financial_scenarios_are_reproducible(demo):
    data=json.loads((ROOT/'data/pdf-dossier.json').read_text())
    for c in demo.candidates:
        assert sum(row[1] for row in data['budgets'][c.id])==c.report.proposal.estimated_cost
    model=data['financial_model'];fixed=sum(row[1] for row in model['fixed_costs'])
    assert [nights*price*(1-model['variable_cost_ratio'])-fixed for _,nights,price in model['scenarios']]==[1275,8250,16800]
    assert 208000*1.2+10000-240000==19600


def test_every_prebuilt_snapshot_matches_its_fixture():
    from backend.pdf_reports import SCENARIOS, snapshot_id
    manifest=json.loads((ROOT/'frontend/public/reports/manifest.json').read_text())
    for scenario,name in SCENARIOS.items():
        report=OpportunityReport.model_validate_json((ROOT/'examples'/name).read_text())
        assert manifest[scenario]['snapshot_id']==snapshot_id(report)
        for c in report.candidates:
            path=ROOT/'frontend/public'/manifest[scenario]['files'][c.id].lstrip('/')
            reader=PdfReader(path)
            assert c.title in re.sub(r'\s+', ' ', reader.pages[0].extract_text())
