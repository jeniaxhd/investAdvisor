"""Build PDF snapshots for every saved UI scenario; run from any directory."""
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.pdf_reports import SCENARIOS, OpportunityReport, render_candidate_pdf, snapshot_id

def build():
    manifest={}
    for scenario, filename in SCENARIOS.items():
        report=OpportunityReport.model_validate_json((ROOT/'examples'/filename).read_text())
        destination=ROOT/'frontend/public/reports'/scenario
        destination.mkdir(parents=True,exist_ok=True)
        entries={}
        for candidate in report.candidates:
            path=destination/f'{candidate.id}.pdf'
            path.write_bytes(render_candidate_pdf(report,candidate.id))
            entries[candidate.id]=f'/reports/{scenario}/{candidate.id}.pdf'
        manifest[scenario]={'snapshot_id':snapshot_id(report),'files':entries}
        print(scenario, entries)
    (ROOT/'frontend/public/reports/manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')

if __name__=='__main__':build()
