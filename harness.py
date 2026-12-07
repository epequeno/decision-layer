#!/usr/bin/env python3
"""Run the Banking77 decision benchmark against OpenRouter's Decisions API."""

from __future__ import annotations

import argparse
import json
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any

from client import call, intent_question

ROOT = Path(__file__).parent
MODELS_FILE = ROOT / "models.json"
DATASET = ROOT / "data" / "banking77_sample.jsonl"
INTENTS = ROOT / "data" / "intents.json"
DEFAULT_OUT = ROOT / "results" / "raw.jsonl"
RUN_FILE = ROOT / "results" / "run.json"


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", default="all", help="comma-separated keys from models.json")
    parser.add_argument("--limit", type=int, default=None, help="first N dataset items")
    parser.add_argument("--concurrency", type=int, default=4)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--intents", type=Path, default=INTENTS)
    parser.add_argument("--models-file", type=Path, default=MODELS_FILE)
    args = parser.parse_args()

    registry = json.loads(args.models_file.read_text(encoding="utf-8"))
    intents = json.loads(args.intents.read_text(encoding="utf-8"))
    items = load_jsonl(args.dataset)
    if args.limit:
        items = items[: args.limit]

    if args.models == "all":
        selected = list(registry["models"].items())
    else:
        wanted = [key.strip() for key in args.models.split(",") if key.strip()]
        selected = []
        for key in wanted:
            if key not in registry["models"]:
                raise SystemExit(f"unknown model key: {key}")
            selected.append((key, registry["models"][key]))

    run_id = f"decision-layer-{uuid.uuid4().hex[:12]}"
    run = {
        "runId": run_id,
        "startedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "endpoint": registry["endpoint"],
        "questionVersion": intents.get("questionVersion"),
        "dataset": args.dataset.name,
        "items": len(items),
        "models": [
            {"key": key, "id": model["id"], "name": model.get("name")}
            for key, model in selected
        ],
        "concurrency": args.concurrency,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    RUN_FILE.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")

    question = intent_question(intents)
    lock = threading.Lock()
    done = 0
    started = time.time()

    def task(item: dict[str, Any], key: str, model: dict[str, Any]) -> dict[str, Any]:
        result = call(model["id"], item["text"], question)
        return {
            "runId": run_id,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "itemId": item["id"],
            "text": item["text"],
            "label": item["label"],
            "modelKey": key,
            **result,
        }

    with args.output.open("w", encoding="utf-8") as out:
        with ThreadPoolExecutor(max_workers=args.concurrency) as pool:
            futures = [
                pool.submit(task, item, key, model)
                for item in items
                for key, model in selected
            ]
            for future in as_completed(futures):
                record = future.result()
                with lock:
                    out.write(json.dumps(record, ensure_ascii=False) + "\n")
                    out.flush()
                    done += 1
                    if done % 25 == 0 or done == len(futures):
                        print(f"{done}/{len(futures)} calls", flush=True)

    run["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    run["elapsedSeconds"] = round(time.time() - started, 1)
    RUN_FILE.write_text(json.dumps(run, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {done} records to {args.output}")


if __name__ == "__main__":
    main()
