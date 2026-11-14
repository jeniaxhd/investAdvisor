"""Expected JSON shape of Claude's answer and its validation (plain Python, no LLM)."""
from __future__ import annotations

TOPICS = ("cottages", "parking", "lookout_tower")

# Every parameter is {"value": ..., "quote": "..."}; quote = exact words from the user's prompt.
PARAMETERS = {
    "total_cost_eur": "number",      # estimated total project cost
    "budget_eur": "number",          # money the investor has available
    "location": "string",            # village / area in Prešov region / Poloniny
    "size": "string",                # e.g. "40 cars", "3 houses", "18 m tall"
    "capacity": "number",            # cars / beds / visitors per day
    "timeline_months": "number",     # desired build time
    "funding_source": "string",      # own money, EU grant, loan...
    "notes": "string",               # anything else relevant
}
REQUIRED = ("topic", "budget_eur", "location")

EXAMPLE = {
    "topic": "parking",
    "topic_supported": True,
    "unsupported_reason": None,
    "parameters": {
        "total_cost_eur": {"value": 180000, "quote": "коштуватиме 180 тисяч"},
        "budget_eur": {"value": 120000, "quote": "маю 120 000 євро"},
        "location": {"value": "Nová Sedlica", "quote": "біля Нової Седлиці"},
        "size": {"value": "40 cars", "quote": "на 40 машин"},
        "capacity": {"value": 40, "quote": "на 40 машин"},
        "timeline_months": {"value": None, "quote": None},
        "funding_source": {"value": None, "quote": None},
        "notes": {"value": None, "quote": None},
    },
    "missing_fields": ["timeline_months", "funding_source"],
    "clarifying_questions": [
        {"field": "timeline_months", "question": "За скільки місяців ви плануєте побудувати паркінг?"}
    ],
    "user_language": "uk",
}


class ParseError(ValueError):
    """Claude's answer is not valid against the expected format."""


def _num_ok(v):
    return v is None or (isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0)


def validate(data: object, original_request: str) -> dict:
    if not isinstance(data, dict):
        raise ParseError("answer is not a JSON object")
    for key in ("topic", "topic_supported", "parameters", "missing_fields", "clarifying_questions"):
        if key not in data:
            raise ParseError(f"missing key: {key}")
    topic = data["topic"]
    if topic is not None and topic not in TOPICS:
        raise ParseError(f"topic must be one of {TOPICS} or null, got {topic!r}")
    if not isinstance(data["topic_supported"], bool):
        raise ParseError("topic_supported must be boolean")
    if data["topic_supported"] != (topic is not None):
        raise ParseError("topic_supported must be true exactly when topic is set")
    params = data["parameters"]
    if not isinstance(params, dict):
        raise ParseError("parameters must be an object")
    for name, kind in PARAMETERS.items():
        p = params.get(name)
        if not isinstance(p, dict) or "value" not in p:
            raise ParseError(f"parameters.{name} must be {{value, quote}}")
        v = p["value"]
        if kind == "number" and not _num_ok(v):
            raise ParseError(f"parameters.{name}.value must be a positive number or null")
        if kind == "string" and v is not None and not isinstance(v, str):
            raise ParseError(f"parameters.{name}.value must be string or null")
        if v is not None:
            quote = p.get("quote")
            if not isinstance(quote, str) or not quote.strip():
                raise ParseError(f"parameters.{name} needs a nonempty string quote from the prompt")
            if quote not in original_request:
                raise ParseError(f"parameters.{name}.quote is not present in the original request")
    extra = set(params) - set(PARAMETERS)
    if extra:
        raise ParseError(f"unknown parameters: {sorted(extra)}")
    if not isinstance(data["missing_fields"], list) or not isinstance(data["clarifying_questions"], list):
        raise ParseError("missing_fields and clarifying_questions must be lists")
    for q in data["clarifying_questions"]:
        if not isinstance(q, dict) or not q.get("field") or not q.get("question"):
            raise ParseError("each clarifying question needs field and question")
    # Recompute required gaps in code so the model can't hide them.
    missing = set(data["missing_fields"])
    # Legacy price extraction remains readable but never blocks or requests user input.
    missing.discard("total_cost_eur")
    data["clarifying_questions"] = [q for q in data["clarifying_questions"] if q["field"] != "total_cost_eur"]
    if topic is None:
        missing.add("topic")
    for name in REQUIRED[1:]:
        if params[name]["value"] is None:
            missing.add(name)
    data["missing_fields"] = sorted(missing)
    data["ready_for_analysis"] = data["topic_supported"] and not (set(REQUIRED) & missing)
    return data
