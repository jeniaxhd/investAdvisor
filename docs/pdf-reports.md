# PDF dossiers for the demo

The presenter uses **Uložené demo → Chata v Novej Sedlici · prezentačné demo →
Nájsť odporúčanie**. All three candidate cards have independent PDF downloads.
The user still enters place, objective and budget rather than choosing a facility.

The hypothetical ranking is cottage **8.55**, toilets **7.55**, parking **7.15**.
The existing 20-criterion arithmetic and threshold determine the selection.
All three pass in this scenario, and cottage is the highest-scoring eligible
choice. This recommends further preparation, not construction. No live prompt,
scoring gate or live recommendation is modified to force that result.

## What is real

Official NP Poloniny descriptions identify local facilities and trail connections.
The 2024 annual report supplies historical guests, guest-nights and accommodation
revenue for three public facilities. Municipal/PSK sources supply WC and parking
comparables. Drevodom Zvolen's LILA catalogue supplies real construction-stage
prices, but no turnkey quote for this project. All links and precise scope are in
the PDF register and data/pdf-dossier.json. Sources were checked 15 November 2026.

The report explicitly detects two source limitations:

- Annual-report line items total 482 guest-nights, while its published aggregate
  says 488. It preserves both and does not use that aggregate as a demand forecast.
- The 2024 annual report says year-round operation while the accommodation web
  offer lists 1 May-30 October. Current saleable days need confirmation.

## What is hypothetical

No parcel, permission, supplier quote, market interview, reservation or financing
confirmation was obtained. Project readiness and acceptance are assumptions of
the presentation scenario, stored under source ID cottage-demo-brief. The PDFs
retain those distinctions on the cover, in analysis assumptions and in the gaps
register. The regional sources do not independently establish unmet demand.

Cottage cash envelope (EUR): 12,000 preparation + 20,000 foundations + 130,000
building + 18,000 utilities + 18,000 furniture + 10,000 exterior = 208,000 before
reserves. Add 22,000 construction contingency and 10,000 operating cash = 240,000.
There is no land purchase and no assumption of VAT recovery; the gross cash and
supplier tax treatment must be confirmed. A 20% rise in the 208,000 base uses all
construction contingency and creates a 19,600 shortfall while preserving 10,000
operating cash. A 10% rise leaves 1,200 construction contingency.

Financial unit: one rented night of the whole cottage, not a bed-night. Scenarios
are 65×180, 100×210, 135×240 EUR with variable expenses at 25% and fixed expenses
7,500 EUR. Cash surpluses are 1,275 / 8,250 / 16,800 EUR before debt, income tax
and depreciation. Fixed expenses include a cash renewal reserve, so this is not
EBITDA. At 210 EUR the operating break-even is 48 nights; simple base capital
payback is 29.1 years. These are sensitivity calculations, not forecasts.

## Implementation and rebuild

`backend/pdf_reports.py` renders PDFs without model calls, external fonts,
remote images, browser printing or extra workflow infrastructure. DejaVu Sans
and its license are bundled for portable Slovak text. Tables use repeated headers,
source URLs are clickable, and every document records the comparison snapshot ID.

The export route validates OpportunityReport and candidate ID before rendering;
contradictory scores or selection are rejected. Rendering runs in a FastAPI worker
thread. The frontend reuses static PDFs only for an exact full-snapshot match.
Changed/live payloads go to the export route and receive their own evidence and
scores. They never receive the cottage presentation's extra budget/finance pages.

Run from the repository root:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python scripts/build_cottage_demo.py
.venv/bin/python scripts/build_pdf_reports.py
.venv/bin/python -m pytest -q
cd frontend
npm test
npm run build
```

Generated assets cover all three scenarios × all three candidates. Keep the
manifest in sync. Install only requirements.txt in a runtime deployment; pypdf is
used for development checks. Backend export works in the ordinary Vite proxy and
with VITE_API_BASE_URL. Saved downloads use Vite's BASE_URL and remain offline.

For visual QA render the PDFs with Poppler or PyMuPDF and inspect every page for
clipping, unwanted continuations, font corruption and source wrapping. The 18-page
cottage dossier and both 13-page alternatives were visually reviewed.
