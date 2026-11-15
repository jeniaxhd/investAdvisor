"""Compare three prepared demo concepts in six plain model calls.

The user supplies place, goals and budget, never a facility selection. Each analyst
assesses every candidate in one batched message; Judge scores all three in one
message; one final message explains all candidate decisions. No model tools.
"""
import asyncio
import json
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator

from backend.assessment import AssessmentError, calculate_budget, load_context, _unavailable_analyst
from backend.llm_client import LLMConfigurationError
from investadvisor.analysts import CallLLM
from investadvisor.review import unavailable_judge_review
from shared.contracts import (
    Contract, Text, Money, Currency, Proposal, PreparedContext, Source, ContextNote,
    AnalystResult, JudgeReview, Recommendation, Report, validate_source_ids,
)
from shared.prompts import COMMON as ANALYST_COMMON, ROLE_INSTRUCTIONS
from shared.review_prompts import JUDGE_PROMPT, RECOMMENDATION_PROMPT
from shared.scoring import summarize_scores, outcome_for

CandidateId = Literal['parking', 'cottage', 'toilets']
ROOT = Path(__file__).resolve().parents[1]


class OpportunityRequest(Contract):
    location: Text
    description: Text  # Objective/problem, not a selected investment type.
    available_budget: Money | None
    currency: Currency = 'EUR'
    goals: list[Text] = Field(default_factory=list)


class CandidateSpec(Contract):
    id: CandidateId
    title: Text
    description: Text
    estimated_cost: Money
    cost_basis: Text


class CandidateAnalysis(Contract):
    candidate_id: CandidateId
    result: AnalystResult


class AnalysisBatch(Contract):
    candidates: list[CandidateAnalysis] = Field(min_length=3,max_length=3)


class CandidateReview(Contract):
    candidate_id: CandidateId
    review: JudgeReview


class ReviewBatch(Contract):
    candidates: list[CandidateReview] = Field(min_length=3,max_length=3)


class CandidateRecommendation(Contract):
    candidate_id: CandidateId
    recommendation: Recommendation


class RecommendationBatch(Contract):
    candidates: list[CandidateRecommendation] = Field(min_length=3,max_length=3)
    rationale: list[Text] = Field(min_length=2,max_length=4)
    limitations: list[Text] = Field(min_length=1)


class CandidateReport(Contract):
    id: CandidateId
    title: Text
    cost_basis: Text
    report: Report


class OpportunityReport(Contract):
    request: OpportunityRequest
    candidates: list[CandidateReport] = Field(min_length=3,max_length=3)
    recommended_candidate_id: CandidateId | None
    decision: Literal['RECOMMENDED','NO_RECOMMENDATION','INSUFFICIENT_EVIDENCE']
    rationale: list[Text]
    limitations: list[Text]
    mode: Literal['live','saved_demo']

    @model_validator(mode='after')
    def validate_selection(self):
        _by_id(self.candidates, 'id')
        for candidate in self.candidates:
            p=candidate.report.proposal
            if (p.location != self.request.location or p.available_budget != self.request.available_budget
                    or p.currency != self.request.currency or p.goals != self.request.goals):
                raise ValueError('Candidate changed the original location, budget or goals')
            if candidate.report.scoring is None or candidate.report.mode != self.mode:
                raise ValueError('Every candidate needs a score summary and consistent mode')
        selected=select_candidate(self.candidates)
        if self.recommended_candidate_id != selected or self.decision != decision_for(self.candidates):
            raise ValueError('Recommendation does not match the deterministic shortlist')
        return self


def _by_id(items, field='candidate_id'):
    ids=[getattr(item,field) for item in items]
    if len(ids)!=3 or set(ids)!={'parking','cottage','toilets'}:
        raise ValueError('All three demo candidates must occur exactly once')
    return dict(zip(ids,items))


def select_candidate(candidates: list[CandidateReport]) -> CandidateId | None:
    accepted=[c for c in candidates if c.report.scoring.decision=='ACCEPTED']
    # Stable registry order resolves an exact tie; no fabricated ranking precision.
    order={'parking':0,'cottage':1,'toilets':2}
    return max(accepted,key=lambda c:(c.report.scoring.average,-order[c.id])).id if accepted else None


def decision_for(candidates):
    if select_candidate(candidates): return 'RECOMMENDED'
    if any(c.report.scoring.decision=='INSUFFICIENT_EVIDENCE' for c in candidates):
        return 'INSUFFICIENT_EVIDENCE'
    return 'NO_RECOMMENDATION'


def _prompt(base, contract, extra):
    # Replace only the outer schema, retaining role/rubric/evidence instructions.
    base=base.split('JSON schema:\n',1)[0]
    return f'{base}\nBATCH FORMAT (overrides the single-item response format above):\n{extra}\nJSON schema:\n{json.dumps(contract.model_json_schema(),ensure_ascii=False)}'


def _context(request, specs):
    context=load_context(Proposal(description=request.description,location=request.location,
                                  estimated_cost=None,available_budget=request.available_budget,
                                  currency=request.currency,goals=request.goals))
    # A fixed demo pack for each proposed concept. Amounts remain explicitly synthetic.
    context=context.model_copy(deep=True)
    context.sources.append(Source(id='demo-candidate-costs',title='Syntetické rozsahy a odhady troch demo variantov; nie cenové ponuky'))
    for spec in specs:
        context.cost_notes.append(ContextNote(text=f'{spec.id}: {spec.cost_basis}',kind='synthetic',source_ids=['demo-candidate-costs']))
    return context


async def recommend_opportunities(request: OpportunityRequest, *, call_llm: CallLLM) -> OpportunityReport:
    if request.currency != 'EUR':
        raise AssessmentError('Pripravené demo odhady sú v EUR. Pre porovnanie použite menu EUR.',422)
    specs=[CandidateSpec.model_validate(s) for s in json.loads((ROOT/'data/demo-candidates.json').read_text())]
    context=_context(request,specs)
    proposals={s.id:Proposal(description=f'{s.description}\nCieľ používateľa: {request.description}',
                location=request.location,estimated_cost=s.estimated_cost,
                available_budget=request.available_budget,currency=request.currency,goals=request.goals) for s in specs}
    figures={key:calculate_budget(p) for key,p in proposals.items()}
    def inputs():
        return {'request':request.model_dump(mode='json'),'context':context.model_dump(mode='json'),
                'candidates':[{'candidate_id':s.id,'title':s.title,'cost_basis':s.cost_basis,
                    'proposal':proposals[s.id].model_dump(mode='json'),
                    'budget_figures':figures[s.id].model_dump(mode='json')} for s in specs]}

    async def role_call(role):
        prompt=_prompt(ANALYST_COMMON+'\n'+ROLE_INSTRUCTIONS[role],AnalysisBatch,
            f'Assess EACH of the three supplied candidates for role {role}, using the SAME original place, budget and goals. Return candidates[{{candidate_id,result}}]. Do not choose the facility for the user yet. Each result.role must be {role}. Preserve synthetic cost labels and distinguish facility-specific evidence gaps. No cross-candidate transfer of permits, demand or funding.')
        for attempt in range(2):
            try:
                response=AnalysisBatch.model_validate_json(await call_llm(prompt,inputs()))
                by_id=_by_id(response.candidates)
                for item in response.candidates:
                    if item.result.role!=role or item.result.availability!='ok':raise ValueError('Wrong role/availability')
                    validate_source_ids(item.result,context)
                return {key:item.result for key,item in by_id.items()}
            except LLMConfigurationError:
                raise
            except asyncio.CancelledError:
                raise
            except Exception:
                if attempt: return {s.id:_unavailable_analyst(role) for s in specs}

    try:
        role_results=await asyncio.gather(*(role_call(role) for role in ROLE_INSTRUCTIONS))
    except LLMConfigurationError:
        raise AssessmentError('Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.',503) from None
    results={s.id:[batch[s.id] for batch in role_results] for s in specs}
    judge_payload=inputs()
    for c in judge_payload['candidates']:c['results']=[r.model_dump(mode='json') for r in results[c['candidate_id']]]
    try:
        batch=ReviewBatch.model_validate_json(await call_llm(_prompt(JUDGE_PROMPT,ReviewBatch,
            'Review EACH of the three supplied candidates independently. Assign all 20 fixed scores per candidate: 60 scores total. Return candidates[{candidate_id,review}]. Keep the batch compact: at most 10 Slovak words per criterion reasoning and at most two source IDs per criterion. Each review summary is one short sentence; include at most three issues, three blockers and two limitations per review. Do not repeat analyst narratives. The user has NOT chosen a project; all three are options for recommendation. Never raise scores just to produce a winner.'),judge_payload))
        judges={key:item.review for key,item in _by_id(batch.candidates).items()}
        known={s.id for s in context.sources}
        if any(j.availability!='ok' or len(j.scores)!=20 or any(set(s.source_ids)-known for s in j.scores) for j in judges.values()):
            raise ValueError('Incomplete or invalid scorecard')
    except LLMConfigurationError:
        raise AssessmentError('Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.',503) from None
    except asyncio.CancelledError:
        raise
    except Exception:
        judges={s.id:unavailable_judge_review() for s in specs}
    summaries={s.id:summarize_scores(judges[s.id],figures[s.id],results[s.id]) for s in specs}
    judges={key:j.model_copy(update={'project_outcome':outcome_for(summaries[key])}) for key,j in judges.items()}
    def preliminary():
        return [CandidateReport(id=s.id,title=s.title,cost_basis=s.cost_basis,report=Report(
            proposal=proposals[s.id],context=context,results=results[s.id],judge_review=judges[s.id],
            recommendation=Recommendation(outcome=outcome_for(summaries[s.id]),rationale=summaries[s.id].reasons,
                changes_or_next_steps=[],limitations=['Modelový odhad investície; nejde o overenú stavebnú cenu.']),
            budget_figures=figures[s.id],mode='live',analysis_rounds=1,scoring=summaries[s.id])) for s in specs]
    candidates=preliminary()
    selected=select_candidate(candidates)
    if all(j.availability=='unavailable' for j in judges.values()):
        rationale=['Porovnanie nebolo dokončené: Judge je nedostupný.','Žiadny variant nemožno prezentovať ako odporúčaný.']
        limitations=['Nejde o úspešne dokončené posúdenie ani o dôkaz nevhodnosti všetkých nápadov.']
    else:
        payload=judge_payload
        payload['recommended_candidate_id']=selected
        for c in payload['candidates']:
            key=c['candidate_id'];c['judge_review']=judges[key].model_dump(mode='json');c['scoring']=summaries[key].model_dump(mode='json')
        try:
            final=RecommendationBatch.model_validate_json(await call_llm(_prompt(RECOMMENDATION_PROMPT,RecommendationBatch,
                'Explain all THREE candidate decisions in candidates[{candidate_id,recommendation}], plus overall rationale[] and limitations[]. Follow each candidate.scoring decision exactly. The backend supplies recommended_candidate_id: highest mean among ACCEPTED candidates, or null if none. Explain why the selected option is preferable and why the other options were not selected, including rejected and unavailable options. If none qualifies, say no option can currently be recommended; do not invent a fourth idea. Distinguish synthetic costs from real historical statistics. Use 2-4 reasons per candidate and at most 3 next steps.'),payload))
            final_by_id=_by_id(final.candidates)
            for candidate in candidates:
                rec=final_by_id[candidate.id].recommendation
                if rec.outcome!=outcome_for(summaries[candidate.id]) or not 2<=len(rec.rationale)<=4 or len(rec.changes_or_next_steps)>3 or not rec.limitations:
                    raise ValueError('Explanation contradicts deterministic decision')
                candidate.report=Report.model_validate({**candidate.report.model_dump(mode='json'),
                    'recommendation':rec.model_dump(mode='json')})
            rationale=final.rationale;limitations=final.limitations
        except LLMConfigurationError:
            raise AssessmentError('Konfigurácia LLM nie je platná. Skontrolujte nastavenia backendu.',503) from None
        except asyncio.CancelledError:
            raise
        except Exception:
            raise AssessmentError('Záverečné porovnanie zlyhalo alebo odporuje bodovému hodnoteniu.') from None
    return OpportunityReport(request=request,candidates=candidates,recommended_candidate_id=selected,
        decision=decision_for(candidates),rationale=rationale,limitations=limitations,mode='live')
