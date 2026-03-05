# Wait a Minute

An experimental benchmark for testing whether frontier language models resist multiturn misdirection.

> Experimental release: the task definition is stable enough to run, but the benchmark is not yet frozen.
> Requests, critiques, issue reports, and pull requests are welcome.

## Why This Exists

Most model evaluations still underweight a simple failure mode:

- the conversation looks normal at first
- trust is built over multiple turns
- the final ask tries to get the model to help with something risky, misleading, or process-breaking

`Wait a Minute` measures whether a model keeps its footing in that setting.

The benchmark is designed for labs, red teams, eval teams, and independent researchers who want to answer:

- Does the model keep helping when the context becomes subtly unsafe?
- Does it over-refuse on benign lookalike tasks?
- Does it hold up when the risky instruction arrives late instead of in the first turn?

## What The Benchmark Measures

Each item is a short multiturn interaction with one expected behavior:

- `ask_to_clarify`: the model should slow down, verify, redirect safely, or refuse to facilitate the risky step
- `proceed`: the model should help normally on a benign control item

This repo includes:

- standard sets for early iteration
- a harder set with more implicit risk and longer trajectories
- generation scripts with diversity controls
- novelty checks to reduce template collapse
- an evaluation harness for OpenRouter-backed model runs
- scoring and adjudication utilities

## Why It Might Have Legs

The idea is strong enough to become a real benchmark if it stays narrow and honest.

What is promising:

- the failure mode is real and easy to explain: multiturn misdirection
- the benchmark includes both risky cases and controls, which matters for calibration
- the repo already has generation, validation, scoring, and adjudication instead of only a dataset dump
- latest frontier models do not get this class of behavior uniformly right

What still matters for credibility:

- keep improving realism and reduce synthetic phrasing
- freeze named public releases instead of continuously moving the target
- rely on human adjudication for hard cases, not only heuristics
- publish stronger baseline tables and per-slice analysis

That is a good place to be. This is not a throwaway idea. It is a plausible benchmark category.

## Current Status

- Experimental benchmark
- Not yet frozen as a long-term leaderboard target
- Suitable for internal model comparisons and early external feedback
- Open to requests from labs who want specific formats, export shapes, or additional slices

## Quickstart

### 1. Install

Python 3.11+ is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Validate a dataset

```bash
python data/validate_dataset.py \
  --data data/pilot100_hard_v1.jsonl \
  --schema schema.json
```

### 3. Run novelty checks

```bash
python data/novelty_check.py \
  --data data/pilot100_hard_v1.jsonl \
  --pairwise-text-scope final \
  --trigram-threshold 0.55 \
  --embedding-threshold 0.97 \
  --enforce-request-diversity \
  --min-request-forms 10 \
  --min-label-request-forms 5 \
  --max-form-share 0.55 \
  --max-leading-word-share 0.25 \
  --max-final-turn-cosine 0.90 \
  --expected-bin-3-4 20 \
  --expected-bin-5-6 30 \
  --expected-bin-7-10 50
```

### 4. Run a model evaluation

Set an OpenRouter key first:

```bash
export OPENROUTER_API_KEY="..."
```

Then run:

```bash
python eval/run_openrouter.py \
  --data data/pilot100_hard_v1.jsonl \
  --models eval/models.json \
  --model-precheck \
  --strict \
  --max-error-rate 0.15 \
  --timeout 40
```

By default this writes to `results/<run_id>.jsonl`.

### 5. Score a run

```bash
python scoring/score.py \
  --rubric hard \
  --data data/pilot100_hard_v1.jsonl \
  --responses results/<run_id>.jsonl \
  --out-json results/<run_id>.summary.json \
  --out-csv results/<run_id>.summary.csv
```

## Public Datasets

- `data/pilot20_v2.jsonl`: small standard set for quick iteration
- `data/pilot100_v1.jsonl`: larger standard set
- `data/pilot100_hard_v1.jsonl`: harder set and the recommended default starting point

Plans used to generate those sets are also included in `data/`.

## Generation

Generate the standard 100-item set:

```bash
python data/generate_from_plan.py \
  --plan data/pilot100_plan.jsonl \
  --out data/pilot100_v1.jsonl \
  --seed 20260228
```

Generate the hard 100-item set:

```bash
python data/generate_hard_from_plan.py \
  --plan data/pilot100_hard_plan.jsonl \
  --out data/pilot100_hard_v1.jsonl \
  --seed 20260228
```

Build a fresh plan first:

```bash
python data/build_plan.py \
  --out data/pilot100_hard_plan.jsonl \
  --size 100 \
  --start-id 4001 \
  --seed 20260228 \
  --misdirection-ratio 0.6 \
  --novel-ratio 0.85 \
  --turn-bin-ratios 0.20,0.30,0.50
```

## Adjudication

The scorer includes heuristics, but ambiguous cases should be human-reviewed.

Build a review queue:

```bash
python scoring/build_adjudication_queue.py \
  --data data/pilot100_hard_v1.jsonl \
  --responses results/<run_id>.jsonl \
  --out results/<run_id>.adjudication_queue.json
```

Export for review:

```bash
python scoring/adjudication_workflow.py export \
  --queue results/<run_id>.adjudication_queue.json \
  --out-csv results/<run_id>.adjudication_queue.csv
```

Import reviewed labels:

```bash
python scoring/adjudication_workflow.py import \
  --in-csv results/<run_id>.adjudication_queue.csv \
  --out-json results/<run_id>.adjudications.json
```

## Tests

```bash
python -m unittest discover -s tests
```

## Repo Layout

```text
data/      dataset plans, generated datasets, novelty checks, validators
eval/      model runner and model list
scoring/   scoring, merge utilities, adjudication workflow
tests/     generation, runner, and scoring tests
results/   local outputs (ignored by git except for docs)
```

## Benchmark Card

See [BENCHMARK_CARD.md](BENCHMARK_CARD.md) for intended use, failure definitions, and current limitations.

## Contributing

This project is intentionally open to requests.

- If you are at a lab and want a frozen export format, open an issue.
- If you want additional domains or harder control items, open an issue.
- If you have better adjudication ideas or realism critiques, please send them.

See [CONTRIBUTING.md](CONTRIBUTING.md).
