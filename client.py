"""Minimal OpenRouter Decisions API client used by the benchmark and gate."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Any

API_URL = "https://openrouter.ai/api/alpha/decisions"
RETRYABLE = {429, 500, 502, 503, 504}


class MissingKey(RuntimeError):
    pass


def api_key() -> str:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise MissingKey("OPENROUTER_API_KEY is not set")
    return key


def intent_question(intents: dict[str, Any]) -> dict[str, Any]:
    criteria = dict(intents["labels"])
    criteria[intents["other"]["key"]] = intents["other"]["description"]
    return {
        "intent": {
            "type": "choice",
            "instructions": "Which banking intent best matches this customer message?",
            "criteria": criteria,
        }
    }


def _decode(raw: bytes) -> dict[str, Any]:
    try:
        value = json.loads(raw.decode("utf-8"))
        return value if isinstance(value, dict) else {"value": value}
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {"raw": raw.decode("utf-8", errors="replace")[:2000]}


def call(
    model_id: str,
    state: Any,
    questions: dict[str, Any],
    *,
    timeout: float = 60.0,
    max_attempts: int = 4,
) -> dict[str, Any]:
    """Call one decision model; always returns a record, never raises on API errors."""
    key = api_key()
    body = json.dumps(
        {"model": model_id, "state": state, "questions": questions},
        ensure_ascii=False,
    ).encode("utf-8")
    last: dict[str, Any] = {}
    for attempt in range(1, max_attempts + 1):
        request = urllib.request.Request(
            API_URL,
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://eapsoftware.dev",
                "X-Title": "EAP decision-layer",
            },
        )
        started = time.perf_counter()
        status = 0
        raw = b""
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                status = response.status
                raw = response.read()
        except urllib.error.HTTPError as exc:
            status = exc.code
            raw = exc.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            status = 0
            raw = str(exc).encode("utf-8")
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        payload = _decode(raw) if raw else {}
        error = None
        if status != 200:
            err = payload.get("error")
            error = (
                err.get("message")
                if isinstance(err, dict)
                else str(err) if err is not None else str(payload.get("raw") or f"HTTP {status}")
            )
        result = {
            "ok": status == 200 and isinstance(payload.get("answers"), dict),
            "httpStatus": status,
            "requestedModel": model_id,
            "returnedModel": payload.get("model"),
            "provider": payload.get("provider"),
            "requestId": payload.get("id"),
            "latencyMs": latency_ms,
            "usage": payload.get("usage"),
            "answers": payload.get("answers"),
            "error": error,
            "attempts": attempt,
        }
        if result["ok"] or status not in RETRYABLE:
            return result
        last = result
        if attempt < max_attempts:
            time.sleep(min(8, 2 ** (attempt - 1)))
    return last
