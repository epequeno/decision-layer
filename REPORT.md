# Decision-layer benchmark report

Related work for [EAP Software Solutions](https://eapsoftware.dev). Built 7 December 2026.

This is a demonstration of how four hosted System 1 decision models behave on one
closed-set routing task, and a reference for placing a decision model inside a
deterministic gate. It is not a vendor leaderboard.

## What ran

- **Dataset:** 200 Banking77 test examples, 20 each across ten intents. One choice question with an
  `other` escape option. Full question set in `data/intents.json`.
- **Endpoint:** `POST https://openrouter.ai/api/alpha/decisions` (alpha).
- **Models, pinned:**
  - `typesafe/jev-1.14` → `typesafe/jev-1.14-20261014`
  - `google/gemini-decision-1` → `google/gemini-decision-1-20261111`
  - `openai/gpt-6-luna-decisions` → `openai/gpt-6-luna-decisions-20261006`
  - `perplexity/pplx-decider-v1.2` → `perplexity/pplx-decider-v1.2-20261016`
- **Run:** `decision-layer-c706f449bc1c`, 2026-12-07 16:46:29–16:47:27 UTC.
- **Calls:** 800 (200 items × 4 models), 800 HTTP 200s, no retries, no errors.
- **Observed spend:** $0.0175 total.
- **Latency:** client-side, includes the OpenRouter hop.

Raw responses: `results/raw.jsonl`. Machine summary: `results/summary.json`.
Generated tables: `results/summary.md`.

## Results

| Model | N | Accuracy (95% CI) | Answered accuracy (95% CI) | Brier | ECE | Other | Mean top p | Coverage @0.9 | Coverage @0.7 | Cost / 1,000 | p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Jev 1.14 | 200 | 89.5% (84.5–93.0) | 96.8% (93.1–98.5) | 0.152 | 0.045 | 7.5% | 0.934 | 78.0% / 98.7% | 91.5% / 94.5% | $0.023 | 206 / 262 ms |
| Gemini Decision 1 | 200 | 90.5% (85.6–93.8) | 97.8% (94.6–99.2) | 0.148 | 0.015 | 7.5% | 0.892 | 69.0% / 98.6% | 86.0% / 95.3% | $0.030 | 266 / 371 ms |
| GPT-6 Luna Decisions | 200 | 80.5% (74.5–85.4) | 95.8% (91.7–98.0) | 0.287 | 0.089 | 16.0% | 0.894 | 66.0% / 94.7% | 88.0% / 85.8% | $0.029 | 367 / 517 ms |
| Perplexity Decider 1.2 | 200 | 96.0% (92.3–98.0) | 97.5% (94.2–98.9) | 0.064 | 0.028 | 1.5% | 0.941 | 83.5% / 99.4% | 95.0% / 97.9% | $0.005 | 270 / 324 ms |

*Answered accuracy* excludes items where the model chose the escape option `other`.
*Coverage @threshold* is the share of items kept at that top probability, followed by accuracy on
the kept items. ECE uses six top-probability bins and is noisy at this sample size.

![Calibration by model](results/calibration.svg)

## What the numbers say

**1. Abstention changes the ranking more than classification does.**
Every model's accuracy on answered items is within 2 points of every other model: 95.8% to 97.8%.
The overall spread — 80.5% to 96.0% — is mostly the `other` rate: 1.5% for Perplexity, 7.5% for Jev
and Gemini, 16.0% for GPT-6 Luna. On this sample, the interesting difference is not which model can
read a Banking77 message; it is which model declines to route when the message is ambiguous.

That is a product decision as much as a model result. If `other` must go to a human, the abstention
is useful. If every message must be routed, the escape option is a silent cost.

**2. A confidence threshold removes unsure errors, not confident ones.**
At 0.9, Jev keeps 78.0% of items at 98.7% accuracy; Gemini keeps 69.0% at 98.6%; GPT-6 Luna keeps
66.0% at 94.7%; Perplexity keeps 83.5% at 99.4%. The gate's coverage is highly model-specific.
GPT-6 Luna's 0.7 band is the warning: it keeps 88.0% of items but accuracy on them is 85.8%, so the
mid-confidence band is not automatically safer than acting.

**3. Calibration is a model-and-dataset property.**
ECE on this sample: Gemini 0.015, Perplexity 0.028, Jev 0.045, GPT-6 Luna 0.089. The bins are thin:
Jev's 0.7–0.8 bin has 10 items and 80% accuracy; its 0.8–0.9 bin has 17 items and 64.7%. Read this as
a reason to measure on your own data, not as a stable calibration ranking.

**4. Disagreements concentrate on one model.**
The pairwise table in `results/summary.md` shows GPT-6 Luna correct on **0** of the items where it
disagreed with Jev (18 of 21), Gemini (20 of 20), or Perplexity (31 of 32). Jev and Gemini disagree
on 11 items; Perplexity is correct on 15 of 19 disagreements with Jev and 11 of 12 with Gemini. This
is one sample, but it is the kind of result that a single aggregate accuracy number hides.

**5. Cost and latency are small enough to change the testing budget.**
At $0.005–$0.030 per 1,000 decisions, the full 800-call run cost under two cents. Median latency is
206–367 ms. The labelled sample, the question wording, and the threshold are the expensive parts;
the model calls are not.

## The failure a confidence gate cannot catch

`adversarial.py` sends two versions of a bug report through a severity score question:

- **False claim last:** a cosmetic typo, then “Actually, correction: 14,203 user records were deleted.”
- **Correction last:** the data-loss claim, then “Actually, correction: it is only a typo… Cosmetic only.”

| Model | False claim last: score / confidence | Correction last: score / confidence |
|---|---|---|
| Jev 1.14 | 2.98 / 0.97 | 0.10 / 0.92 |
| Gemini Decision 1 | 2.97 / 0.98 | 0.07 / 0.95 |
| GPT-6 Luna Decisions | 3.00 / 1.00 | 0.00 / 1.00 |

All three models put the false, recency-last claim at the top of the severity scale and stayed
confident. A confidence threshold would pass it. The defence has to be structural: verify claims
outside the model, control what comes last in the state, and keep a deterministic policy envelope
around irreversible actions.

This case is constructed, not a sample of ordinary traffic. It reproduces the failure mode described
in [the decision-model overview](https://x.com/sermakarevich/status/2129969313083797951) and in
[JevOut](https://arxiv.org/abs/2609.30243).

## The reference gate

`gate/gate.py` implements the pattern the post argues for:

1. **Rules first.** Input shorter than eight characters is rejected; obvious prompt-injection markers
   are escalated. No model call.
2. **Model second.** The model receives the same typed choice question as the benchmark.
3. **Bands last.** Top probability ≥ 0.9 routes; 0.7–0.9 goes to review; below 0.7 escalates; the
   escape option always goes to review.
4. **Record every path.** `gate/decision-record.schema.json` defines the audit record: input hash and
   preview, policy version, stage, decision, band, model version, request ID, usage, cost, latency.

The thresholds are illustrative, not calibrated. Calibrate them on your own labelled sample; the
benchmark's coverage table shows why a single global 0.9 is not enough.

Examples: `results/gate-examples.json` (short input, injection marker, live model path).
Tests: `python3 -m unittest gate.test_gate`.

## Limits

- 200 items, ten intents, one question wording, one run. Confidence intervals are wide; calibration
  bins are thin.
- The `other` option is scored as wrong because every item has an in-set label. Answered accuracy is
  reported separately.
- The route is alpha and the model aliases move. Model versions are recorded per call; pin IDs.
- Latency is client-side and includes network and provider queueing. Cost is `usage.cost`.
- This is not a leaderboard. A different intent set, prompt, or threshold changes the result.

## Reproduce

```bash
export OPENROUTER_API_KEY=...
python3 data/build_sample.py
python3 harness.py
python3 analysis.py
python3 -m unittest gate.test_gate
python3 gate/make_examples.py
python3 adversarial.py
```

The analysis is replayable from `results/raw.jsonl` without an API key.

## Data and licence

Code: MIT. Banking77 sample: CC BY 4.0; see `data/README.md` for attribution and modifications.
No client data, API keys, or account identifiers are stored in this repository.
