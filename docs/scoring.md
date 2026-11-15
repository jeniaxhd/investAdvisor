# Place-first recommendation (current UI workflow)

The user enters location, goals/problem and available budget. Parking, a cottage
and public toilets are three prepared candidate projects in data/demo-candidates.json;
they are OUTPUT options, never user facility selections. Their capital estimates
(€65k / €240k / €45k) are explicitly synthetic demo assumptions in EUR.

POST /recommend accepts OpportunityRequest (location, description=objective,
available_budget, currency, goals). Each of four analyst requests assesses all
three options. One Judge request returns 20 scores per option (60 total). Backend
selects the highest mean among ACCEPTED candidates; exact ties use fixed registry
order, without implying a meaningful difference. One recommendation request explains
all three results and why each option was or was not selected. Six normal requests,
one round; only a technically failed analyst-role batch retries once.

OpportunityReport retains request and candidates[{id,title,cost_basis,report}],
recommended_candidate_id (nullable), decision, rationale, limitations and mode.
No qualifying candidate gives NO_RECOMMENDATION; unavailable evaluations can give
INSUFFICIENT_EVIDENCE. The UI never silently substitutes a fixture for a live error.
POST /assess remains available as the legacy single-proposal endpoint.

examples/opportunities.json is the saved real-context comparison. The accepted
hypothetical counterpart recommends toilets; it never supplies real evidence to
the live context. User text asking for a cottage may be a goal preference, but
cannot preselect or bypass evaluation of the other prepared options.

# Scored recommendation (current contract)

Judge assigns all 20 criteria in shared/rubric.json. Scores are strict integers
1–10, with reasoning, evidence_kind and supplied source_ids. There are exactly four
criteria per Demand, Location, Economics and Budget, plus four Judge criteria:
evidence strength, consistency, delivery readiness and overall public value/risk.
Missing, duplicate, out-of-range or unknown criteria fail validation. No model may
choose the denominator, threshold or final arithmetic.

Backend shared/scoring.py computes sum(scores)/20 without rounding before the
comparison, plus five equally sized group averages. 6.95 fails; 7.00 meets the
threshold. Criteria reflect readiness: 1–3 substantial gap or poor fit, 4–6 partial
support, 7–8 strong support, 9–10 unusually complete support. Unknown means low
readiness, not proof that a proposal is bad or illegal. Scores are not probability,
ROI or a calibrated predictive model. The 7.00 threshold is a demo policy choice.

Final outcomes:

| Decision | Wire outcome | Slovak report wording |
|---|---|---|
| ACCEPTED | SUPPORT | Odporúčané na ďalšiu prípravu |
| NOT_RECOMMENDED | REJECT | Zámer sa v tejto podobe neodporúča |
| INSUFFICIENT_EVIDENCE | INSUFFICIENT_EVIDENCE | Rozhodnutie nie je možné dokončiť |

Unavailable Judge, incomplete scoring or unavailable analyst prevents a complete
decision. Otherwise a mean below 7, a known positive financing gap, a critical
blocker or severity=error prevents acceptance. A high mean with material evidence
gaps or missing supplied cost/budget remains insufficient. Meeting the threshold
with adequate evidence and no blocker recommends further preparation. No full
analysis repeat is triggered by any score or outcome. Normal run: four parallel
analysts, one Judge and one recommendation; only failed analysts retry once.

JudgeReview adds scores[] and blockers[]. Report adds scoring with average,
threshold=7, group_averages, criterion_count, decision and reasons. Backend computes
this summary and normalizes project_outcome; the final model explains it and must
return the matching outcome. The UI checks ranges, all 20 IDs, source references,
mean, group averages, threshold and outcome before displaying a report.
Unavailable Judge returns no scores, null average and explicit insufficient status.

PreparedContext adds statistics[]: label, value, unit, period, scope, text, kind and
source_ids. Values are supplied facts with their dates; models must not replace
or extrapolate them. Historical examples carry title, location, cost/grant/unknown
semantics and limitations. An existing facility is not proof of success or unmet
local demand. The frontend displays score explanations and historical statistics
separately from analyst prose.

## Cottage example

Live location matching for Nová Sedlica selects data/cottage-context.json (accents
optional). ASSESS_CONTEXT_PATH remains an explicit override. Other locations retain
the regional Poloniny pack; it cannot substantiate an unrelated parcel.

The model proposal is one 8-bed, roughly 80 m² cottage with a €240,000 available
budget. No construction estimate or selected parcel is asserted. The municipal
and park websites provide location/competition context. The park's 2024 annual
report (p. 40; authored February 2025, file served under 2026/04) provides:

| Facility | Guests 2024 | Guest-nights 2024 | Accommodation revenue 2024 |
|---|---:|---:|---:|
| Kyčera | 4 | 6 | €365.40 |
| Grófske chyžky | 106 | 221 | €4,502.50 |
| Information centre Nová Sedlica | 119 | 255 | €3,383.70 |

Original source URL and scope are included in every prepared statistic. Current
undated facility descriptions separately supply permanent bed capacities 4, 16
and 15, with limitations. Do not derive occupancy using assumed operating days
or equate public accommodation revenue to private profitability. Construction
costs, construction years, current commercial occupancy and unmet demand remain
unknown. Read the source links in data/cottage-context.json for provenance.

examples/report-cottage.json combines real context with clearly synthetic saved
analyses/scores. examples/report-cottage-accepted.json is a hypothetical 8.00/10
case assuming the missing prerequisites; those assumptions stay out of live data.
Never present either as a fresh provider run or a real construction approval.


Additional manual comparables cover the other candidate types: P+R Eurocamp
(PSK report, 30 May 2025) and accessible public toilets at Beliansky rybník
(official Spišská Belá opening report, 17 April 2026). The latter explicitly
includes water/electricity connections, an access path and a cesspit. Both
investment amounts remain unknown in this prepared pack. These examples inform
scope and operations; they do not demonstrate local unmet need in Nová Sedlica.

## Validation of this change

Offline endpoint and provider-wrapper checks cover batching, concurrent analysts,
20 criteria per candidate, the exact threshold, deterministic selection, no
qualifying option, unavailable roles/Judge, source IDs and final-outcome mismatch.
The updated live provider attempt could not connect to Anthropic in the execution
environment. Binding a new local server was also denied. No successful live
rehearsal or browser verification of the new UI is claimed.

All four Judge criteria (evidence_strength, cross_consistency, delivery_readiness, public_value) may use evidence_kind=assessment: they assess supplied analyses and inputs, so external source_ids may be empty. Legacy observed-without-source output for these internal judgments is classified as assessment. Other observed facts still require an actual supplied source ID; scores and decision thresholds are never changed by this provenance correction.
