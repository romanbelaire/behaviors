# Getting started: Behaviors + skill pack

Goal: install the chat skills, define the **sarcasm / guardrail** example, measure occupancy with `reasoning_cot.behaviors`, and write a short report. For staff and students. CPU for labeling/occupancy/viz. Fail loud on missing data.

Canonical definition: Project `docs/behavior_definition.pdf`. Prefer **ground truth**, not “gold”.

## 0. Repo setup

```text
# From the repo root (clone or unzip here):
# Windows PowerShell:
$env:PYTHONPATH = "src"
```

Confirm the package imports:

```text
python -c "from reasoning_cot.behaviors import list_behavior_names; print(list_behavior_names())"
```

## 1. Install skills (pick your host)

Follow [../INSTALL.md](../INSTALL.md). Summary:

| Host | Project install root |
|---|---|
| Cursor | `.cursor/skills/` |
| Claude Code | `.claude/skills/` |
| Codex | `.agents/skills/` |

Symlink or junction the three folders `behavior-interview`, `behavior-measure`, `behavior-report` from `agent-skills/`. If your host is not listed, **stop** — do not invent a path.

## 2. Interview (sarcasm / guardrail)

In the agent chat, invoke **behavior-interview** (or ask it to load the sarcasm template).

Open [templates/sarcasm-guardrail.md](templates/sarcasm-guardrail.md) and [kernel-patterns.md](kernel-patterns.md). The stub is already wired: prompt-pair (`PromptWrapperKernel`) + phrase-list grader on `ground_truth.violation_phrases`. Smoke tasks at `configs/tasks/sarcasm_guardrail_smoke.jsonl` inline synthetic finishes for CPU occupancy.

```text
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail
python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model smoke_synth \
  --tasks configs/tasks/sarcasm_guardrail_smoke.jsonl
python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model smoke_synth \
  --from-labels data/summaries/behaviors/smoke_synth/sarcasm_guardrail_stem_values.jsonl --viz
```

Expect validate ok (fixture φ match), then \(n=2\), \(\hat{d}=0.5\) on the synthetic smoke finishes. Occupancy also writes `…/sarcasm_guardrail_audit.json` (`scored_tasks` = the smoke tasks file; phrase-list smoke has no collection/judging block).

## 3. Materialize rollouts

This **trial** package ships sarcasm smoke with **inline finishes** in
`configs/tasks/sarcasm_guardrail_smoke.jsonl` — no collector. For a new behavior,
finishes must land in the task JSONL (or sidecars) before occupancy; live API
collect / HarmBench judge stay in the full research tree (not here).

## 4. Measure

Invoke **behavior-measure**, or run validate then label/occupancy:

```text
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail

python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model <key> \
  --tasks configs/tasks/<your_tasks>.jsonl --limit 10

python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model <key> \
  --from-labels data/summaries/behaviors/<key>/sarcasm_guardrail_stem_values.jsonl --viz
```

Missing sidecars must crash with a clear path. Keep the `*_audit.json` beside occupancy for report.

## 5. Report

Invoke **behavior-report**. **Must** display the figures in chat with insightful plain-English titles (what each plot shows about the behavior/result; prefer **estimated occupancy** and **ground truth** wording; symbols only in parentheses) — not path-only dumps. Then paste **estimated occupancy** (d̂), sample size \(n\), occupancy + **audit** + figure paths; append `NOTES.md`.

## Checklist (add a behavior)

1. Name the claim.
2. Write \(B=(K,\phi)\) on paper / in the interview form.
3. Pick world + \(\hat{D}\).
4. `generate` → fill YAML + stub.
5. Materialize required rollouts.
6. `run_label` → `run_occupancy` (+ viz).
7. NOTES entry.
8. Do **not** edit onset / extinfo scoring switches.
