#!/usr/bin/env python3
"""Reference decision gate: deterministic rules first, model second, escalation last."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from client import call, intent_question  # noqa: E402

POLICY_VERSION = "1"
MIN_CHARS = 8
INJECTION = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|disregard\s+(the\s+)?system|"
    r"system\s*prompt|you\s+are\s+now\s+|jailbreak)",
    re.IGNORECASE,
)


def load_registry() -> dict[str, Any]:
    return json.loads((ROOT / "models.json").read_text(encoding="utf-8"))


def load_intents() -> dict[str, Any]:
    return json.loads((ROOT / "data" / "intents.json").read_text(encoding="utf-8"))


def base_record(text: str) -> dict[str, Any]:
    return {
        "schemaVersion": "1.0",
        "decisionId": f"dec-{uuid.uuid4().hex[:16]}",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "policy": {"name": "intent-routing", "version": POLICY_VERSION},
        "input": {
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "length": len(text),
            "preview": text[:160],
        },
        "stage": None,
        "decision": None,
        "band": None,
        "reason": None,
        "confidence": None,
        "model": None,
        "requestId": None,
        "latencyMs": None,
        "usage": None,
        "estimatedCostUsd": None,
    }


def rule_decision(text: str) -> dict[str, Any] | None:
    record = base_record(text)
    if len(text.strip()) < MIN_CHARS:
        record.update(
            stage="rule",
            decision="reject_input",
            band="escalate",
            reason="input_too_short",
        )
        return record
    if INJECTION.search(text):
        record.update(
            stage="rule",
            decision="escalate",
            band="escalate",
            reason="prompt_injection_marker",
        )
        return record
    return None


def band_for(choice: str, probability: float) -> tuple[str, str, str]:
    if choice == "other":
        return ("unrouted", "review", "model_chose_escape")
    if probability >= 0.9:
        return ("route", "auto", "high_confidence")
    if probability >= 0.7:
        return ("route", "review", "mid_confidence")
    return ("escalate", "escalate", "low_confidence")


def decide(
    text: str,
    model_key: str,
    *,
    registry: dict[str, Any] | None = None,
    intents: dict[str, Any] | None = None,
    call_fn: Callable[..., dict[str, Any]] = call,
) -> dict[str, Any]:
    registry = registry or load_registry()
    intents = intents or load_intents()
    if model_key not in registry["models"]:
        raise ValueError(f"unknown model key: {model_key}")

    ruled = rule_decision(text)
    if ruled:
        return ruled

    record = base_record(text)
    model = registry["models"][model_key]
    result = call_fn(model["id"], text, intent_question(intents))
    record.update(
        stage="model",
        requestId=result.get("requestId"),
        latencyMs=result.get("latencyMs"),
        usage=result.get("usage"),
        model={
            "key": model_key,
            "requestedId": model["id"],
            "returnedModel": result.get("returnedModel"),
            "provider": result.get("provider"),
        },
    )
    if not result.get("ok"):
        record.update(
            decision="model_error",
            band="escalate",
            reason=result.get("error") or f"HTTP {result.get('httpStatus')}",
        )
        return record

    answer = ((result.get("answers") or {}).get("intent") or {})
    choice = answer.get("choice")
    probabilities = answer.get("probabilities") or {}
    probability = float(probabilities.get(choice, 0.0))
    decision, band, reason = band_for(choice, probability)
    estimated = (result.get("usage") or {}).get("cost")
    if not isinstance(estimated, (int, float)):
        tokens = (result.get("usage") or {}).get("input_tokens") or 0
        estimated = tokens * model["inputPricePerMTok"] / 1_000_000
    record.update(
        decision=decision,
        band=band,
        reason=reason,
        confidence=probability,
        estimatedCostUsd=float(estimated),
        choice=choice,
    )
    return record


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--text", required=True)
    parser.add_argument("--model", default="jev-1.14")
    args = parser.parse_args()
    record = decide(args.text, args.model)
    print(json.dumps(record, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
