"""parse_request(prompt) -> validated dict. CLI: python -m investadvisor.parse "запит"."""
from __future__ import annotations
import json, os, sys
from .prompt import SYSTEM_PROMPT
from .schema import ParseError, validate

DEFAULT_MODEL = "claude-sonnet-4-5"


def _load_dotenv(path=".env"):
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def _extract_json(text: str) -> object:
    t = text.strip()
    if t.startswith("```"):
        t = t.strip("`")
        t = t[t.find("{"):]
    start, end = t.find("{"), t.rfind("}")
    if start < 0 or end < 0:
        raise ParseError("no JSON object in model answer")
    try:
        return json.loads(t[start:end + 1])
    except json.JSONDecodeError as e:
        raise ParseError(f"invalid JSON from model: {e}") from e


def call_claude(prompt: str, client=None, model: str | None = None) -> str:
    if client is None:
        import anthropic
        client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY
    with client.messages.stream(
        model=model or os.environ.get("INVESTADVISOR_MODEL", DEFAULT_MODEL),
        max_tokens=2000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    if getattr(msg, "stop_reason", None) == "refusal":
        raise ParseError("model refused the request")
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")


def parse_request(prompt: str, client=None, model: str | None = None) -> dict:
    if not prompt or not prompt.strip():
        raise ValueError("prompt is empty")
    return validate(_extract_json(call_claude(prompt, client, model)), original_request=prompt)


def main(argv=None):
    _load_dotenv()
    args = sys.argv[1:] if argv is None else argv
    prompt = " ".join(args) if args else input("Опишіть ваш проєкт: ")
    try:
        result = parse_request(prompt)
    except ParseError as e:
        print(json.dumps({"error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
