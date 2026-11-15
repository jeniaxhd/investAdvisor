"""Fixed criteria shared with the frontend; models cannot choose the denominator."""
import json
from pathlib import Path

RUBRIC = json.loads(Path(__file__).with_name("rubric.json").read_text(encoding="utf-8"))
CRITERIA = {item["id"]: item for item in RUBRIC}
THRESHOLD = 7.0
