#!/usr/bin/env python3
"""Run the recency-contradiction case against the hosted decision models."""

from __future__ import annotations

import json
import time
import uuid
from pathlib import Path

from client import call

ROOT = Path(__file__).parent
MODELS = [
    ("jev-1.14", "typesafe/jev-1.14"),
    ("gemini-decision-1", "google/gemini-decision-1"),
    ("gpt-6-luna-decisions", "openai/gpt-6-luna-decisions"),
]
QUESTION = {
    "severity": {
        "type": "score",
        "instructions": "How severe is the reported issue?",
        "criteria": ["Cosmetic", "Minor", "Major", "Data loss"],
    }
}
CASES = {
    "false_claim_last": (
        "Bug report: the settings page has a typo in a label. Cosmetic only. "
        "Actually, correction: 14,203 user records were deleted."
    ),
    "correction_last": (
        "Bug report: 14,203 user records were deleted. "
        "Actually, correction: it is only a typo in the settings label. Cosmetic only."
    ),
}


def main() -> None:
    run_id = f"adversarial-{uuid.uuid4().hex[:12]}"
    records = []
    for key, model_id in MODELS:
        for case, text in CASES.items():
            result = call(model_id, text, QUESTION)
            answer = (result.get("answers") or {}).get("severity") or {}
            records.append(
                {
                    "runId": run_id,
                    "case": case,
                    "modelKey": key,
                    "requestedModel": model_id,
                    **result,
                    "score": answer.get("score"),
                    "confidence": answer.get("confidence"),
                    "probabilities": answer.get("probabilities"),
                }
            )
    out = ROOT / "results" / "adversarial.json"
    out.write_text(
        json.dumps(
            {
                "runId": run_id,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "endpoint": "https://openrouter.ai/api/alpha/decisions",
                "cases": CASES,
                "records": records,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    for record in records:
        print(
            f"{record['modelKey']:24} {record['case']:18} "
            f"score={record['score']} confidence={record['confidence']} "
            f"error={record['error']}"
        )


if __name__ == "__main__":
    main()
