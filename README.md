# decision-layer

Benchmark and reference gate for **System 1** decision models.

Related work for [EAP Software Solutions](https://eapsoftware.dev). Public data only.

The benchmark sends one typed choice question to four hosted decision models through OpenRouter's
Decisions API, records every probability and request ID, and reports accuracy, abstention,
calibration, coverage at confidence thresholds, cost, and latency. The gate shows where such a model
belongs in an application: deterministic rules first, model second, escalation and a decision record
last.

## Results at a glance

200 Banking77 test examples, ten intents, one run on 7 December 2026. Full detail in
[REPORT.md](REPORT.md); raw calls in `results/raw.jsonl`.

| Model | Accuracy | Answered accuracy | Coverage @0.9 | Cost / 1,000 | p50 |
|---|---|---|---|---|---|
| Jev 1.14 | 89.5% | 96.8% | 78.0% (98.7% accurate) | $0.023 | 206 ms |
| Gemini Decision 1 | 90.5% | 97.8% | 69.0% (98.6% accurate) | $0.030 | 266 ms |
| GPT-6 Luna Decisions | 80.5% | 95.8% | 66.0% (94.7% accurate) | $0.029 | 367 ms |
| Perplexity Decider 1.2 | 96.0% | 97.5% | 83.5% (99.4% accurate) | $0.005 | 270 ms |

The overall spread is mostly abstention: the models chose the escape option `other` on 1.5% to 16.0%
of items, while answered accuracy stayed within two points. This is a demonstration, not a leaderboard.

## Artifacts

| Path | Contents |
|---|---|
| `data/intents.json` | Ten labels, descriptions, and the escape option |
| `data/banking77_sample.jsonl` | 200 labelled examples from the Banking77 test split |
| `data/README.md` | Dataset attribution, licence, and modifications |
| `harness.py` | OpenRouter benchmark runner with retries and raw capture |
| `analysis.py` | Accuracy, Brier, ECE, coverage, cost, latency, disagreements |
| `results/raw.jsonl` | Per-call answers, probabilities, versions, request IDs, usage |
| `results/summary.md` | Generated results and calibration tables |
| `REPORT.md` | Reader-facing method, findings, and limits |
| `gate/gate.py` | Reference decision gate and decision record |
| `gate/decision-record.schema.json` | JSON Schema for the audit record |
| `adversarial.py` | Recency-contradiction case across three models |

## Reproduce

Python 3.11+; no third-party packages. You need an OpenRouter key.

```bash
export OPENROUTER_API_KEY=...
python3 data/build_sample.py      # fetch Banking77 test CSV and rebuild the 200-item sample
python3 harness.py                # 800 calls, about a minute, under two cents
python3 analysis.py               # summary.json, summary.md, calibration.svg
python3 -m unittest gate.test_gate
python3 gate/make_examples.py     # two rule paths and one live model path
python3 adversarial.py            # six calls; recency-contradiction case
```

Run only some models:

```bash
python3 harness.py --models jev-1.14,gemini-decision-1 --limit 20
```

Replay the analysis from the checked-in raw results without an API key:

```bash
python3 analysis.py
```

Try the gate:

```bash
python3 gate/gate.py --text "My card has not arrived after two weeks." --model jev-1.14
```

## Models and pricing

Pinned IDs in `models.json`; prices are per million input tokens, output free:

- `typesafe/jev-1.14` — $0.042
- `google/gemini-decision-1` — $0.10
- `openai/gpt-6-luna-decisions` — $0.10
- `perplexity/pplx-decider-v1.2` — $0.02

The endpoint is `https://openrouter.ai/api/alpha/decisions` and is marked alpha. Pin model IDs; log
the returned version from every response.

## Limits

- 200 items, ten intents, one question, one run. Confidence intervals are wide and ECE bins are thin.
- `other` is scored as wrong in overall accuracy; answered accuracy is reported separately.
- Latency includes the OpenRouter hop. Cost is taken from `usage.cost`.
- This is not a vendor leaderboard, and thresholds do not transfer between models or datasets.

## Licence

Code: MIT (`LICENSE`). Banking77 sample: CC BY 4.0 (`data/README.md`).

No client data, API keys, or account identifiers are stored here.
