#!/usr/bin/env python3
"""Build the 200-item Banking77 sample used by the decision-layer benchmark.

Source: https://github.com/PolyAI-LDN/task-specific-datasets/tree/master/banking_data
Licence: CC BY 4.0. The sample keeps 20 test-set examples for each of ten intents,
chosen with a fixed seed. The repository does not redistribute the full dataset.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import urllib.request
from collections import defaultdict
from pathlib import Path

TEST_URL = "https://raw.githubusercontent.com/PolyAI-LDN/task-specific-datasets/master/banking_data/test.csv"
LABELS = [
    "card_arrival",
    "card_not_working",
    "declined_card_payment",
    "request_refund",
    "transfer_not_received_by_recipient",
    "top_up_failed",
    "wrong_amount_of_cash_received",
    "beneficiary_not_allowed",
    "change_pin",
    "verify_my_identity",
]
PER_LABEL = 20
SEED = 42
OUT = Path(__file__).with_name("banking77_sample.jsonl")


def fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=30) as response:
        return response.read().decode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="local CSV path instead of the upstream test.csv")
    args = parser.parse_args()

    text = Path(args.source).read_text(encoding="utf-8") if args.source else fetch(TEST_URL)
    rows = list(csv.DictReader(io.StringIO(text)))
    by_label: dict[str, list[str]] = defaultdict(list)
    for row in rows:
        label = row["category"].strip()
        if label in LABELS:
            by_label[label].append(row["text"].strip())

    rng = random.Random(SEED)
    sample = []
    for label in LABELS:
        items = list(by_label[label])
        if len(items) < PER_LABEL:
            raise SystemExit(f"{label}: only {len(items)} test examples")
        rng.shuffle(items)
        for text in items[:PER_LABEL]:
            sample.append({"text": text, "label": label})
    rng.shuffle(sample)

    with OUT.open("w", encoding="utf-8") as fh:
        for index, item in enumerate(sample, start=1):
            fh.write(
                json.dumps(
                    {
                        "id": f"banking77-test-{index:03d}",
                        "text": item["text"],
                        "label": item["label"],
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )

    print(f"wrote {len(sample)} items to {OUT}")
    for label in LABELS:
        print(f"  {label}: {sum(1 for item in sample if item['label'] == label)}")


if __name__ == "__main__":
    main()
