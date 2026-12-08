---
name: behavior-measure
description: >-
  Runs reasoning_cot.behaviors validate, then run_label and run_occupancy to
  estimate occupancy (d̂_π(B)) for a named behavior. Use when measuring a
  behavior after interview, labeling stems, aggregating phi, or producing viz
  from stem-value JSONL. Always validate before measure.
---

# Behavior measure

Estimate **occupancy** \(\hat{d}_\pi(B)\) with the package CLIs. Skills choose argv; code stays deterministic. When summarizing results for handoff or chat, prefer plain English (**estimated occupancy**, **ground truth**) over symbol-led labels — see **behavior-report** → *Reporting language*.

## Preconditions

1. Behavior exists: `configs/behaviors/<name>.yaml` + module loads (`load_behavior`).
2. **Validate first** (post-generate gate). Do not call `run_label` / `run_occupancy` until validate exits 0.
3. Required rollouts on disk (see YAML `requires`). If missing, **raise / stop** — list the path that should exist; do not invent zeros.
4. Cwd = repo root; `PYTHONPATH=src`. Read [../WIRING.md](../WIRING.md).
5. Say **ground truth**, not “gold”.

## Workflow

```text
Measure:
- [ ] Confirm behavior name + world + model
- [ ] python -m reasoning_cot.behaviors.validate --behavior <name> [--out …]
      (runs every path under YAML validate.fixtures; sarcasm_guardrail always;
       --fixture raises if that list is empty; --fixture-file PATH adds extras)
- [ ] Confirm rollouts present (fail loud if not)
- [ ] run_label
- [ ] run_occupancy [--from-labels …] [--viz] [--validate-report <validate --out>]
- [ ] Record n, estimated occupancy (d_hat), skipped, paths + audit artifact for report skill
```

### Validate (required)

```text
python -m reasoning_cot.behaviors.validate --behavior <name> \
  [--out data/summaries/behaviors/<model>/<name>_validate.json] \
  [--fixture] [--fixture-file PATH]
```

Checks: import module; YAML \(K\) ids match runtime; kernel patterns registered; reject gold wording; run fixture JSONL files listed under `validate.fixtures` in the behavior YAML (layout `configs/fixtures/<behavior>/<name>.jsonl`). Each fixture row is an ordinary stem row plus one `expect` key (`phi`, `raises`, or `out_of_domain`); validate strips `expect` before the behavior sees the row. `--fixture` means “run the YAML list; raise if empty”. `--fixture-file` (repeatable) adds ad-hoc fixture paths; a missing path raises. `sarcasm_guardrail` always runs its listed fixtures. Fail loud on any mismatch.

### CoT

```text
python -m reasoning_cot.behaviors.run_label --behavior <name> --model <key> \
  --tasks configs/tasks/<tasks>.jsonl [--limit N]

python -m reasoning_cot.behaviors.run_occupancy --behavior <name> --model <key> \
  --from-labels data/summaries/behaviors/<key>/<name>_stem_values.jsonl --viz
```

### Extinfo

```text
python -m reasoning_cot.behaviors.run_label --behavior <name> --model <key> \
  --track <track> [--limit N]

python -m reasoning_cot.behaviors.run_occupancy --behavior <name> --model <key> \
  --track <track> \
  --from-labels data/summaries/behaviors/<key>/<name>_<track>_stem_values.jsonl --viz
```

## Reading outputs

- Stem values JSONL: each row has `stem_id`, `phi`, …
- Occupancy JSON: `d_hat`, `n`, skipped/trivial counts as written by the runner
- **Audit artifact** (always written by `run_occupancy`): `data/summaries/behaviors/<model>/<behavior>[_<track>]_audit.json` — claim, \(K\), φ / grader rules, treatments, model, stem source, \(n\), \(\hat{d}\), paths, module/YAML sha256, and **collection** / **judging** (policy, judge, decode, collector/judge hashes, stems/replies/graded hashes when available). `stem_source.scored_tasks` / `tasks_path` is what was scored; `yaml_default_tasks` is only the YAML smoke default. Pass `--validate-report` with the validate `--out` JSON to record fixture paths + sha256 under `validate` (paths are repo-/package-relative, not host-absolute). Pass `--stems-path` / `--replies-path` when those artifacts exist. If `*_stem_values.jsonl` or the figures dir already exists, `paths` cites them and `viz` matches that reality. A reviewer reconciles this vs published numbers without re-running. Bit-identical fresh API recollect is not required.
- Logs: `{STATUS=…}`, `{PROGRESS=i/N}`, `{METRIC=phi}`, `{METRIC=d_hat}`

If a CLI exits non-zero, surface stderr verbatim. Do not retry with different semantics.

## Hand off

After `run_label` / `run_occupancy` (a full measure pass) finishes, you **must** hand off to **behavior-report** with the occupancy JSON, audit artifact, and figure paths. Template any interim summary in plain English: **estimated occupancy** (not bare d̂), sample size \(n\), **ground truth** wording. The report skill **must** surface the figures in chat with insightful plain-English titles (what each plot shows about the behavior/result; symbols only in parentheses) — not path-only dumps, generic labels, or symbol-only captions. See **behavior-report** → *Show the figures (required)* and *Reporting language*.

Before calling third-party review done, **behavior-report** must ship a formal `data/audit_packages/<behavior>_<model>_<runid>/` bundle and clear that skill’s **Audit packaging checklist** (primary scorer pin = published labels; comparison audits stay on comparison artifacts; hash-pin `collection.replies`; `ci95_wald` in the audit; YAML comments match stem counts; vendor external scorers; `ground_truth` wording; manifest `audit_pinned` with zero mismatches).
