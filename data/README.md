## Cottage example added 14 November 2026

`cottage-context.json` is a separate, manually selected Nová Sedlica pack. It adds
12 sourced statistics and five manual comparables (three accommodation facilities,
P+R Eurocamp and public toilets at Beliansky rybník); see
[docs/scoring.md](../docs/scoring.md) for exact periods, limitations and selection.
Web descriptions are undated and were checked on 14 November 2026. The annual
report concerns 2024, not 2026. No costs, permits, occupancy rates or success
outcomes are invented. The positive saved scenario is not part of live context.

# Prepared Poloniny context

The live assessment loader defaults to [poloniny-context.json](poloniny-context.json).
This is a small `PreparedContext` in the existing shared schema: selected uploaded
records plus dated, manually reviewed official sources. Models receive this file
directly as ordinary message content. They never open source links or query GIS.

The illustrative project is trailhead parking around **Stakčín, Snina district,
Prešovský kraj**. No parcel or parking occupancy survey has been supplied.
The regional facts are real source records; the proposed investment and budget
remain explicitly synthetic form inputs. This is not a feasibility approval.

## What was selected

All 25 supplied GeoJSON files were parsed. [poloniny-evidence.json](poloniny-evidence.json)
retains 119 selected property records from eight layers, with original filenames,
Library identities and one-based original feature indices. Geometry, personal
contact fields and promotional descriptions are not included in model context.

| Layer | Selected records | Relevance and filter |
| --- | ---: | --- |
| Regionalisation | 11 | Exact Snina district + selected Poloniny municipality names |
| KOCR POI | 32 | Same district/municipality scope; whitespace stripped for matching |
| OSM secondary offer | 15 | Same scope; only accommodation/food layers |
| OSM primary offer | 24 | Same scope; contextual offer, no visitation inference |
| Cultural monuments | 23 | Same scope; monument descriptions, no parcel clearance claim |
| Camps | 1 | Manually selected Nova Sedlica record, geographic screening |
| Cycling routes | 5 | Manually selected Poloniny routes, geographic screening |
| Hiking routes | 8 | Manually selected Poloniny routes, geographic screening |

Municipality allowlist: Stakčín, Jalová, Runina, Ruský Potok, Uličské Krivé, Ulič,
Nová Sedlica, Zboj, Topoľa, Kolbasov and Príslop. This is an intentional corridor
selection, not an assertion that these are all municipalities in Poloniny NP.
The tourism subregion is not the national park's statutory boundary.

Named routes and the campsite were checked against the uploaded Snina district
polygon using their original coordinates. A name-only search would also match
unrelated places such as Zbojnícka chata in the Tatras. Crossing/border routes
were manually narrowed to relevant Poloniny records. No claimed trail distance is
clipped to the district and no length total is calculated. Counts describe export
records, not complete inventories, unique businesses or visitor demand.
Overlapping OSM, KOCR and heritage records must not be added together.

## Additional official sources

The context includes dated PSK reporting about historical Starina–Ruské bicycle
counter passages and delivered Poloniny Trail sections, a regional P+R/shuttle
operating example, and the park authority's published 2026 designated-site document.
The facts, their dates and source URLs are inside the model payload.

The three manual comparables replace the fictional fixture projects:

- Starina–Ruské: a historical cycling investment in the same area.
- Stakčín: another section of the same programme, not independent outcome evidence.
- Tatranská Lomnica P+R: a parking/service-design analogue elsewhere in PSK;
  local Tatra demand and costs are never transferred to Poloniny.

Amounts retain their meaning: the cycling sums are reported total costs; the
parking article supplies no capital amount, so its amount/currency are null.
No per-space benchmark, return estimate or new grant entitlement is inferred.
A count of bicycle passages is not a count of unique visitors or cars.

The designated-site document describes specific pedestrian access, not parking
construction permission. Current parcel conditions and permissions remain unknown.
The notes do not claim a current legal opinion or complete protected-area overlay.

## Data deliberately not fed to the models

[poloniny-provenance.json](poloniny-provenance.json) records the decision for
every uploaded file, including original file identities and feature counts.

| Data | Decision |
| --- | --- |
| District visitors/overnights | Reference year missing in the export; numeric values withheld from active evidence |
| Accommodation tax | Export lacks period/unit metadata; catalog title points to historical data, not current funding or a tax rate |
| Standalone lookout-tower layer | Empty export; not evidence that towers do not exist (KOCR contains them) |
| Museum/gallery layer | No Snina geometry match; not evidence of no museums |
| Country source-market clusters / OOCR associations | No visitor counts or documented weights; no demand inference |
| Airport endpoints/destinations/travel times | Do not establish last-mile parcel access or parking need |
| Schools, general sports, theatres, trade fairs, skiing, local producer contacts, bathing | Outside this parking decision; excluded |
| Project workbook | File reader returned no readable content and local execution was unavailable; no rows or amounts are claimed as inspected |

The official PSK project pages supply the comparables without depending on the
unreadable workbook. The uploaded workbook remains available for a later local
review; no guessed workbook results were substituted.

For GeoJSON, upload date is never treated as observation date. OSM extracts are
attributed to OpenStreetMap contributors; see [OSM attribution](https://www.openstreetmap.org/copyright).
The source files' provider/date/coverage limitations remain visible. This is a
one-off prepared snapshot, with no new ingestion pipeline or service.

## Runtime handoff

No extra dependencies or API keys are required. `backend.assessment.load_context()`
loads and validates `data/poloniny-context.json` by default, including all source IDs.
The same context reaches all four analysts, Judge and recommendation via the
existing runner payload. The #11 review functions are available; live API wiring and rehearsal remain #13/#16 work.

New backend configuration copies the correct path from `backend/.env.example`.
For an existing `backend/.env`, change:

```dotenv
ASSESS_CONTEXT_PATH=data/poloniny-context.json
```

An explicit `ASSESS_CONTEXT_PATH` still overrides the default. If it is left as
`examples/context.json`, the old synthetic context will continue to load.
Do not repurpose this Poloniny pack for a proposal elsewhere in PSK without
selecting evidence for that location.

`examples/context.json` and `examples/report*.json` remain the existing synthetic
saved-mode/offline fixtures. No new live report has been fabricated. Saved mode
continues to load its own embedded synthetic context.

## Validation

The preparation checks parsed every GeoJSON, compared every retained property
against its original feature, checked JSON/shared-contract field shapes, resolved
every source ID and confirmed that excluded undated demand numbers are absent
from the active context. The added Python regression check loads the default
pack through `PreparedContext` and keeps mocked assessment tests pinned to their
synthetic fixture.

Python/pytest and live Claude evaluation were not run in this session because
the local execution environment became unavailable. Run the existing suite when
a checkout is available:

```sh
python -m pytest -q
```
