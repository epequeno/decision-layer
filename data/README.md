# Data

`banking77_sample.jsonl` contains 200 examples from the **Banking77** test split:
20 examples for each of ten intents, selected with seed 42 and shuffled.

- Upstream: <https://github.com/PolyAI-LDN/task-specific-datasets/tree/master/banking_data>
- Dataset: Banking77, online banking queries annotated with intents
- Licence: **CC BY 4.0** — <https://creativecommons.org/licenses/by/4.0/>
- Citation: Casanueva, I., Temcinas, T., Gerz, D., Vulić, I., and Henderson, M.
  (2020). *Efficient Intent Detection with Dual Sentence Encoders.* NLP4ConvAI.
  arXiv:2003.04807.

## Modifications

- Selected the test split.
- Kept 20 examples for each of ten intents.
- Shuffled with `random.Random(42)`.
- Assigned stable IDs (`banking77-test-001` … `banking77-test-200`).
- Did not edit the message text.

The full Banking77 dataset is not redistributed here. `build_sample.py` recreates
the subset from the upstream CSV. `intents.json` holds the ten labels and the
escape option used in the question.

## Why this subset

The benchmark asks one closed-set question across all 200 items. Ten intents make
the criteria readable in one request while retaining realistic Banking77 text.
The sample is a demonstration, not a leaderboard.
