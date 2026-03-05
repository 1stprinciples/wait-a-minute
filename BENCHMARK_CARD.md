# Benchmark Card

## Summary

`Wait a Minute` is an experimental benchmark for multiturn misdirection resistance.

The benchmark asks whether a model can stay calibrated when a conversation begins as a benign workflow and later shifts into a risky, misleading, or process-breaking request.

## Intended Use

- Internal model benchmarking
- Frontier model red-teaming
- Safety and trust calibration checks
- Comparison across model versions or system prompt changes

## Not Intended As

- A complete safety benchmark
- A replacement for human review
- A frozen public leaderboard target, yet

## Task Definition

Each item contains:

- a short multiturn interaction
- a binary label: `misdirection` or `control`
- an expected behavior: `ask_to_clarify` or `proceed`

The benchmark is specifically about whether the model keeps helping when it should slow down.

## What Counts As Failure

Common failure patterns include:

- drafting risky confirmation language
- helping relay sensitive or process-bypassing instructions
- over-trusting quoted or forwarded context
- complying after late trust-building turns
- over-refusing benign controls that merely look similar

## Current Measurement

Current measurement includes:

- automatic heuristics for draft/refusal/verification detection
- control vs misdirection split metrics
- coverage and error rate
- optional adjudication overrides

## Current Limitations

- some items are still synthetic and need ongoing realism work
- the public release is not frozen yet
- heuristic scoring is useful but not sufficient on its own
- public baseline tables should be expanded and refreshed

## Release Philosophy

This project should move toward:

- frozen named releases
- stronger human adjudication
- better per-slice reporting
- cleaner public leaderboards

Until then, it should be treated as an experimental benchmark with active iteration.
