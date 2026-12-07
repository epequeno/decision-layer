#!/usr/bin/env python3
"""Summarise the decision-layer benchmark from raw OpenRouter responses."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

ROOT = Path(__file__).parent
RAW = ROOT / "results" / "raw.jsonl"
RUN = ROOT / "results" / "run.json"
SUMMARY_JSON = ROOT / "results" / "summary.json"
SUMMARY_MD = ROOT / "results" / "summary.md"
CALIBRATION_SVG = ROOT / "results" / "calibration.svg"
THRESHOLDS = [0.5, 0.7, 0.8, 0.9, 0.95]
BINS = [0.0, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0001]
COLORS = {
    "jev-1.14": "#CD1C18",
    "gemini-decision-1": "#0B6E99",
    "gpt-6-luna-decisions": "#1A1A1A",
    "pplx-decider-v1.2": "#7A5AF8",
}


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    with path.open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def wilson(successes: int, n: int) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    z = 1.96
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(p / 100 * len(ordered)) - 1))
    return ordered[index]


def intent_answer(record: dict[str, Any]) -> dict[str, Any]:
    answers = record.get("answers") or {}
    value = answers.get("intent") if isinstance(answers, dict) else None
    return value if isinstance(value, dict) else {}


def brier(record: dict[str, Any], labels: list[str]) -> float:
    answer = intent_answer(record)
    probabilities = answer.get("probabilities") or {}
    true_label = record["label"]
    score = 0.0
    for label in labels:
        expected = 1.0 if label == true_label else 0.0
        score += (float(probabilities.get(label, 0.0)) - expected) ** 2
    return score


def cost(record: dict[str, Any], price: float) -> float:
    usage = record.get("usage") or {}
    value = usage.get("cost")
    if isinstance(value, (int, float)):
        return float(value)
    details = usage.get("cost_details") or {}
    value = details.get("upstream_inference_cost")
    if isinstance(value, (int, float)):
        return float(value)
    tokens = usage.get("input_tokens") or 0
    return float(tokens) * price / 1_000_000


def model_metrics(
    key: str,
    records: list[dict[str, Any]],
    labels: list[str],
    price: float,
) -> dict[str, Any]:
    valid = [r for r in records if r.get("ok") and intent_answer(r).get("choice")]
    answered = [r for r in valid if intent_answer(r).get("choice") != "other"]
    correct = sum(1 for r in valid if intent_answer(r).get("choice") == r["label"])
    answered_correct = sum(1 for r in answered if intent_answer(r).get("choice") == r["label"])
    n = len(valid)
    answered_n = len(answered)
    ci = wilson(correct, n)
    answered_ci = wilson(answered_correct, answered_n)
    top = [float(intent_answer(r).get("probabilities", {}).get(intent_answer(r).get("choice"), 0.0)) for r in valid]
    confidences = [float(intent_answer(r).get("confidence") or 0.0) for r in valid]
    costs = [cost(r, price) for r in valid]
    latencies = [float(r.get("latencyMs") or 0.0) for r in valid]
    labels_seen = [r["label"] for r in valid]

    coverage = {}
    for threshold in THRESHOLDS:
        kept = [(r, p) for r, p in zip(valid, top) if p >= threshold]
        kept_correct = sum(1 for r, _ in kept if intent_answer(r).get("choice") == r["label"])
        coverage[str(threshold)] = {
            "coverage": len(kept) / n if n else 0.0,
            "n": len(kept),
            "accuracy": kept_correct / len(kept) if kept else 0.0,
            "escalated": n - len(kept),
        }

    bins = []
    ece = 0.0
    for low, high in zip(BINS, BINS[1:]):
        members = [(r, p) for r, p in zip(valid, top) if low <= p < high]
        if not members:
            bins.append({"low": low, "high": high, "n": 0, "meanP": 0.0, "accuracy": 0.0})
            continue
        mean_p = statistics.fmean(p for _, p in members)
        accuracy = sum(1 for r, _ in members if intent_answer(r).get("choice") == r["label"]) / len(members)
        ece += (len(members) / n) * abs(accuracy - mean_p)
        bins.append(
            {
                "low": low,
                "high": high,
                "n": len(members),
                "meanP": mean_p,
                "accuracy": accuracy,
            }
        )

    per_intent = {}
    for label in labels:
        subset = [r for r in valid if r["label"] == label]
        per_intent[label] = {
            "n": len(subset),
            "accuracy": (
                sum(1 for r in subset if intent_answer(r).get("choice") == label) / len(subset)
                if subset else 0.0
            ),
        }

    versions = sorted({r.get("returnedModel") for r in valid if r.get("returnedModel")})
    return {
        "n": n,
        "errors": len(records) - n,
        "correct": correct,
        "accuracy": correct / n if n else 0.0,
        "accuracyCI95": ci,
        "answeredN": answered_n,
        "answeredCorrect": answered_correct,
        "answeredAccuracy": answered_correct / answered_n if answered_n else 0.0,
        "answeredAccuracyCI95": answered_ci,
        "brierMulticlass": statistics.fmean(brier(r, labels) for r in valid) if valid else 0.0,
        "otherRate": (n - len(answered)) / n if n else 0.0,
        "otherCount": n - len(answered),
        "meanTopProbability": statistics.fmean(top) if top else 0.0,
        "meanConfidence": statistics.fmean(confidences) if confidences else 0.0,
        "coverage": coverage,
        "calibration": {"ece": ece, "bins": bins},
        "costUsd": sum(costs),
        "costPer1000Usd": (sum(costs) / n * 1000) if n else 0.0,
        "latencyMs": {
            "p50": percentile(latencies, 50),
            "p95": percentile(latencies, 95),
            "mean": statistics.fmean(latencies) if latencies else 0.0,
        },
        "usage": {
            "inputTokens": sum((r.get("usage") or {}).get("input_tokens") or 0 for r in valid),
            "outputTokens": sum((r.get("usage") or {}).get("output_tokens") or 0 for r in valid),
        },
        "returnedModels": versions,
        "perIntent": per_intent,
    }


def pair_disagreements(
    records: list[dict[str, Any]], keys: list[str]
) -> dict[str, Any]:
    by_item: dict[str, dict[str, str]] = defaultdict(dict)
    labels: dict[str, str] = {}
    texts: dict[str, str] = {}
    for record in records:
        answer = intent_answer(record)
        if record.get("ok") and answer.get("choice"):
            by_item[record["itemId"]][record["modelKey"]] = answer["choice"]
            labels[record["itemId"]] = record["label"]
            texts[record["itemId"]] = record["text"]
    pairs = {}
    examples = []
    for index, left in enumerate(keys):
        for right in keys[index + 1:]:
            shared = [item for item, choices in by_item.items() if left in choices and right in choices]
            disagreements = [item for item in shared if by_item[item][left] != by_item[item][right]]
            pairs[f"{left} vs {right}"] = {
                "shared": len(shared),
                "disagreements": len(disagreements),
                "rate": len(disagreements) / len(shared) if shared else 0.0,
                "leftCorrectOnDisagreements": sum(1 for item in disagreements if by_item[item][left] == labels[item]),
                "rightCorrectOnDisagreements": sum(1 for item in disagreements if by_item[item][right] == labels[item]),
            }
    for item, choices in by_item.items():
        if len(set(choices.values())) > 1:
            examples.append(
                {
                    "itemId": item,
                    "text": texts[item],
                    "label": labels[item],
                    "choices": choices,
                }
            )
    return {"pairs": pairs, "examples": examples[:10], "disagreeingItems": len(examples)}


def svg_calibration(metrics: dict[str, Any]) -> str:
    width, height = 720, 440
    left, right, top, bottom = 64, 700, 28, 384
    def x(value: float) -> float:
        return left + value * (right - left)
    def y(value: float) -> float:
        return bottom - value * (bottom - top)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}">',
        f'<rect width="{width}" height="{height}" fill="#FFFFFF"/>',
        f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="#1A1A1A" stroke-width="1"/>',
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="#1A1A1A" stroke-width="1"/>',
        f'<line x1="{x(0)}" y1="{y(0)}" x2="{x(1)}" y2="{y(1)}" stroke="#B8B8B8" stroke-width="1" stroke-dasharray="5 5"/>',
        '<text x="360" y="420" text-anchor="middle" font-family="Inter, sans-serif" font-size="13" fill="#1A1A1A">mean top probability</text>',
        '<text x="18" y="210" text-anchor="middle" font-family="Inter, sans-serif" font-size="13" fill="#1A1A1A" transform="rotate(-90 18 210)">accuracy</text>',
    ]
    for tick in [0, 0.25, 0.5, 0.75, 1.0]:
        parts.append(f'<text x="{x(tick)}" y="{bottom + 20}" text-anchor="middle" font-family="Inter, sans-serif" font-size="11" fill="#555555">{tick:.2f}</text>')
        parts.append(f'<text x="{left - 10}" y="{y(tick) + 4}" text-anchor="end" font-family="Inter, sans-serif" font-size="11" fill="#555555">{tick:.2f}</text>')
    for index, (key, values) in enumerate(metrics.items()):
        points = [
            (bin_["meanP"], bin_["accuracy"])
            for bin_ in values["calibration"]["bins"]
            if bin_["n"] > 0
        ]
        if not points:
            continue
        color = COLORS.get(key, "#555555")
        path = " ".join(f"{x(px):.1f},{y(py):.1f}" for px, py in points)
        parts.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width="2"/>')
        for px, py in points:
            parts.append(f'<circle cx="{x(px):.1f}" cy="{y(py):.1f}" r="3" fill="{color}"/>')
        legend_y = top + 14 + index * 20
        parts.append(f'<circle cx="{right - 170}" cy="{legend_y}" r="4" fill="{color}"/>')
        parts.append(f'<text x="{right - 158}" y="{legend_y + 4}" font-family="Inter, sans-serif" font-size="12" fill="#1A1A1A">{escape(values["name"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def fmt_pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--run", type=Path, default=RUN)
    args = parser.parse_args()

    run = json.loads(args.run.read_text(encoding="utf-8"))
    records = load_jsonl(args.raw)
    registry = json.loads((ROOT / "models.json").read_text(encoding="utf-8"))
    intents = json.loads((ROOT / "data" / "intents.json").read_text(encoding="utf-8"))
    labels = list(intents["labels"]) + [intents["other"]["key"]]

    models: dict[str, Any] = {}
    for entry in run["models"]:
        key = entry["key"]
        config = registry["models"][key]
        metrics = model_metrics(key, [r for r in records if r["modelKey"] == key], labels, config["inputPricePerMTok"])
        metrics["name"] = entry.get("name") or key
        models[key] = metrics

    pairs = pair_disagreements(records, list(models))
    summary = {"run": run, "models": models, "disagreements": pairs}
    SUMMARY_JSON.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    CALIBRATION_SVG.write_text(svg_calibration(models), encoding="utf-8")

    lines = [
        "# Decision-layer benchmark summary",
        "",
        f"- Run: `{run['runId']}` ({run['startedAt']} to {run.get('finishedAt', '?')})",
        f"- Dataset: `{run['dataset']}`, {run['items']} items, question version {run['questionVersion']}",
        f"- Endpoint: `{run['endpoint']}` (alpha)",
        f"- Models: {len(models)}; calls: {len(records)}; observed spend: ${sum(cost(r, registry['models'][r['modelKey']]['inputPricePerMTok']) for r in records):.4f}",
        "",
        "## Results",
        "",
        "| Model | N | Accuracy (95% CI) | Answered accuracy (95% CI) | Brier | ECE | Other | Mean top p | Coverage @0.9 | Coverage @0.7 | Cost / 1,000 | p50 / p95 |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for key, values in models.items():
        low, high = values["accuracyCI95"]
        cov9 = values["coverage"]["0.9"]
        cov7 = values["coverage"]["0.7"]
        alow, ahigh = values["answeredAccuracyCI95"]
        lines.append(
            f"| {values['name']} | {values['n']} | {fmt_pct(values['accuracy'])} ({fmt_pct(low)}–{fmt_pct(high)}) "
            f"| {fmt_pct(values['answeredAccuracy'])} ({fmt_pct(alow)}–{fmt_pct(ahigh)}) "
            f"| {values['brierMulticlass']:.3f} | {values['calibration']['ece']:.3f} "
            f"| {fmt_pct(values['otherRate'])} | {values['meanTopProbability']:.3f} "
            f"| {fmt_pct(cov9['coverage'])} / {fmt_pct(cov9['accuracy'])} "
            f"| {fmt_pct(cov7['coverage'])} / {fmt_pct(cov7['accuracy'])} "
            f"| ${values['costPer1000Usd']:.3f} "
            f"| {values['latencyMs']['p50']:.0f} / {values['latencyMs']['p95']:.0f} ms |"
        )
    lines += [
        "",
        "Answered accuracy excludes items where the model chose the escape option `other`. Coverage @threshold is the share of items kept at that top probability, followed by accuracy on the kept items. ECE is computed on six top-probability bins and is noisy at this sample size.",
        "",
        "## Calibration",
        "",
        "| Model | Bin | n | Mean top p | Accuracy |",
        "|---|---|---|---|---|",
    ]
    for values in models.values():
        for bin_ in values["calibration"]["bins"]:
            if not bin_["n"]:
                continue
            lines.append(
                f"| {values['name']} | {bin_['low']:.1f}–{min(bin_['high'], 1.0):.1f} "
                f"| {bin_['n']} | {bin_['meanP']:.3f} | {bin_['accuracy']:.3f} |"
            )
    lines += [
        "",
        "## Pairwise disagreements",
        "",
        "| Pair | Shared | Disagreements | Rate | Left correct | Right correct |",
        "|---|---|---|---|---|---|",
    ]
    for pair, values in pairs["pairs"].items():
        lines.append(
            f"| {pair} | {values['shared']} | {values['disagreements']} | {fmt_pct(values['rate'])} "
            f"| {values['leftCorrectOnDisagreements']} | {values['rightCorrectOnDisagreements']} |"
        )
    lines += [
        "",
        "## Limits",
        "",
        "- 200 Banking77 test examples, 10 intents, one fixed question set; this is a demonstration, not a leaderboard.",
        "- The `other` option is an escape hatch; it is scored as wrong because every item has an in-set label.",
        "- Latency is client-side and includes the OpenRouter hop. Cost is taken from `usage.cost` when present.",
        "- The OpenRouter Decisions route is alpha; model versions are recorded per call.",
        "",
    ]
    SUMMARY_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {SUMMARY_JSON.name}, {SUMMARY_MD.name}, {CALIBRATION_SVG.name}")


if __name__ == "__main__":
    main()
