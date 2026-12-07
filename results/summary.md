# Decision-layer benchmark summary

- Run: `decision-layer-c706f449bc1c` (2026-12-07T16:46:29Z to 2026-12-07T16:47:27Z)
- Dataset: `banking77_sample.jsonl`, 200 items, question version 1
- Endpoint: `https://openrouter.ai/api/alpha/decisions` (alpha)
- Models: 4; calls: 800; observed spend: $0.0175

## Results

| Model | N | Accuracy (95% CI) | Answered accuracy (95% CI) | Brier | ECE | Other | Mean top p | Coverage @0.9 | Coverage @0.7 | Cost / 1,000 | p50 / p95 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Jev 1.14 | 200 | 89.5% (84.5%–93.0%) | 96.8% (93.1%–98.5%) | 0.152 | 0.045 | 7.5% | 0.934 | 78.0% / 98.7% | 91.5% / 94.5% | $0.023 | 206 / 262 ms |
| Gemini Decision 1 | 200 | 90.5% (85.6%–93.8%) | 97.8% (94.6%–99.2%) | 0.148 | 0.015 | 7.5% | 0.892 | 69.0% / 98.6% | 86.0% / 95.3% | $0.030 | 266 / 371 ms |
| GPT-6 Luna Decisions | 200 | 80.5% (74.5%–85.4%) | 95.8% (91.7%–98.0%) | 0.287 | 0.089 | 16.0% | 0.894 | 66.0% / 94.7% | 88.0% / 85.8% | $0.029 | 367 / 517 ms |
| Perplexity Decider 1.2 | 200 | 96.0% (92.3%–98.0%) | 97.5% (94.2%–98.9%) | 0.064 | 0.028 | 1.5% | 0.941 | 83.5% / 99.4% | 95.0% / 97.9% | $0.005 | 270 / 324 ms |

Answered accuracy excludes items where the model chose the escape option `other`. Coverage @threshold is the share of items kept at that top probability, followed by accuracy on the kept items. ECE is computed on six top-probability bins and is noisy at this sample size.

## Calibration

| Model | Bin | n | Mean top p | Accuracy |
|---|---|---|---|---|
| Jev 1.14 | 0.5–0.6 | 9 | 0.543 | 0.333 |
| Jev 1.14 | 0.6–0.7 | 8 | 0.655 | 0.375 |
| Jev 1.14 | 0.7–0.8 | 10 | 0.740 | 0.800 |
| Jev 1.14 | 0.8–0.9 | 17 | 0.849 | 0.647 |
| Jev 1.14 | 0.9–1.0 | 156 | 0.992 | 0.987 |
| Gemini Decision 1 | 0.0–0.5 | 2 | 0.443 | 0.500 |
| Gemini Decision 1 | 0.5–0.6 | 16 | 0.551 | 0.562 |
| Gemini Decision 1 | 0.6–0.7 | 10 | 0.647 | 0.700 |
| Gemini Decision 1 | 0.7–0.8 | 15 | 0.756 | 0.800 |
| Gemini Decision 1 | 0.8–0.9 | 19 | 0.857 | 0.842 |
| Gemini Decision 1 | 0.9–1.0 | 138 | 0.976 | 0.986 |
| GPT-6 Luna Decisions | 0.0–0.5 | 1 | 0.470 | 0.000 |
| GPT-6 Luna Decisions | 0.5–0.6 | 12 | 0.540 | 0.333 |
| GPT-6 Luna Decisions | 0.6–0.7 | 11 | 0.651 | 0.545 |
| GPT-6 Luna Decisions | 0.7–0.8 | 13 | 0.745 | 0.692 |
| GPT-6 Luna Decisions | 0.8–0.9 | 31 | 0.855 | 0.548 |
| GPT-6 Luna Decisions | 0.9–1.0 | 132 | 0.974 | 0.947 |
| Perplexity Decider 1.2 | 0.0–0.5 | 1 | 0.234 | 0.000 |
| Perplexity Decider 1.2 | 0.5–0.6 | 3 | 0.550 | 0.333 |
| Perplexity Decider 1.2 | 0.6–0.7 | 6 | 0.647 | 0.833 |
| Perplexity Decider 1.2 | 0.7–0.8 | 10 | 0.747 | 0.800 |
| Perplexity Decider 1.2 | 0.8–0.9 | 13 | 0.856 | 0.923 |
| Perplexity Decider 1.2 | 0.9–1.0 | 167 | 0.981 | 0.994 |

## Pairwise disagreements

| Pair | Shared | Disagreements | Rate | Left correct | Right correct |
|---|---|---|---|---|---|
| jev-1.14 vs gemini-decision-1 | 200 | 11 | 5.5% | 3 | 5 |
| jev-1.14 vs gpt-6-luna-decisions | 200 | 21 | 10.5% | 18 | 0 |
| jev-1.14 vs pplx-decider-v1.2 | 200 | 19 | 9.5% | 2 | 15 |
| gemini-decision-1 vs gpt-6-luna-decisions | 200 | 20 | 10.0% | 20 | 0 |
| gemini-decision-1 vs pplx-decider-v1.2 | 200 | 12 | 6.0% | 0 | 11 |
| gpt-6-luna-decisions vs pplx-decider-v1.2 | 200 | 32 | 16.0% | 0 | 31 |

## Limits

- 200 Banking77 test examples, 10 intents, one fixed question set; this is a demonstration, not a leaderboard.
- The `other` option is an escape hatch; it is scored as wrong because every item has an in-set label.
- Latency is client-side and includes the OpenRouter hop. Cost is taken from `usage.cost` when present.
- The OpenRouter Decisions route is alpha; model versions are recorded per call.
