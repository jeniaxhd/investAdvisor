"""One plain-message provider client shared by Issues #6, #11 and #13."""

import json
import math
import os
from pathlib import Path

from dotenv import load_dotenv
from openai import APIConnectionError, APIError, APIStatusError, APITimeoutError, AsyncOpenAI

# An explicit path also supports callers running outside the backend directory.
# Existing process environment variables take precedence over this local file.
load_dotenv(Path(__file__).with_name(".env"), override=False)


class LLMError(RuntimeError):
    """Readable configuration/provider failure, without credentials or response bodies."""


class LLMConfigurationError(LLMError):
    """Configuration must be corrected; callers must not retry this failure."""


async def call_llm(system_prompt: str, payload: str | dict) -> str:
    """Return text from ordinary messages, or deterministic synthetic JSON in fake mode.

    Configuration is read on each call. No tools, functions, search or agent setup
    are sent to the provider. Call parse_llm_json separately when an object is needed.
    """
    if os.getenv("LLM_PROVIDER", "openai").strip().lower() != "openai":
        raise LLMConfigurationError("LLM_PROVIDER must be 'openai'.")

    fake = os.getenv("LLM_FAKE", "0").strip()
    if fake not in {"0", "1"}:
        raise LLMConfigurationError("LLM_FAKE must be 0 or 1.")

    try:
        timeout = float(os.getenv("LLM_TIMEOUT", "30"))
    except ValueError:
        raise LLMConfigurationError("LLM_TIMEOUT must be a finite positive number of seconds.") from None
    if not math.isfinite(timeout) or timeout <= 0:
        raise LLMConfigurationError("LLM_TIMEOUT must be a finite positive number of seconds.")

    if not isinstance(system_prompt, str):
        raise LLMError("system_prompt must be a string.")
    if isinstance(payload, dict):
        try:
            content = json.dumps(payload, ensure_ascii=False)
        except (TypeError, ValueError, RecursionError):
            raise LLMError("payload must be a JSON-serializable dictionary.") from None
    elif isinstance(payload, str):
        content = payload
    else:
        raise LLMError("payload must be a string or dictionary.")

    if fake == "1":
        return json.dumps({
            "synthetic": True,
            "message": "Syntetická vývojová odpoveď; model nebol volaný.",
        })

    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key or api_key == "your_api_key_here":
        raise LLMConfigurationError("Set OPENAI_API_KEY on the backend, or use LLM_FAKE=1 locally.")
    model = os.getenv("OPENAI_MODEL", "").strip()
    if not model or model == "your_model_here":
        raise LLMConfigurationError("Set OPENAI_MODEL to an available model, or use LLM_FAKE=1 locally.")

    try:
        async with AsyncOpenAI(api_key=api_key, timeout=timeout, max_retries=0) as client:
            response = await client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": content},
                ],
            )
    except APITimeoutError:
        raise LLMError("OpenAI request timed out. Retry manually or adjust LLM_TIMEOUT.") from None
    except APIConnectionError:
        raise LLMError("Could not connect to OpenAI. Check connectivity and retry manually.") from None
    except APIStatusError as exc:
        raise LLMError(
            f"OpenAI request failed (HTTP {exc.status_code}). "
            "Check backend credentials, model and provider availability."
        ) from None
    except APIError:
        raise LLMError("OpenAI request failed. Check provider availability and retry manually.") from None

    text = response.choices[0].message.content if response.choices else None
    if not isinstance(text, str) or not text.strip():
        raise LLMError("OpenAI returned an empty text response.")
    return text


def parse_llm_json(response_text: str) -> dict:
    """Parse a JSON object, optionally surrounded by a Markdown JSON code fence."""
    if not isinstance(response_text, str):
        raise ValueError("LLM response must be JSON text.")
    text = response_text.strip()
    lines = text.splitlines()
    if len(lines) >= 2 and lines[0].lower() in {"```json", "```"} and lines[-1] == "```":
        text = "\n".join(lines[1:-1])
    try:
        result = json.loads(text)
    except json.JSONDecodeError:
        raise ValueError("LLM response is not valid JSON.") from None
    if not isinstance(result, dict):
        raise ValueError("LLM response must contain a JSON object.")
    return result
