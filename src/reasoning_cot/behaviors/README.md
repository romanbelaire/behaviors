# Behaviors seam (`B = (K, ϕ)`)

Canonical definition: Project `docs/behavior_definition.pdf` (*Behaviors of Agents: A Working Definition*).

This package lets you **define** a behavior and **estimate occupancy** \(\hat{d}_\pi(B)\) on existing CoT or extinfo datasets without editing `onset.dataset.LABEL_TYPES` or `extinfo.probe.EVENTS`.

Use **ground truth** in APIs and YAML (`ground_truth`), not “gold”.

**Agent skill pack (chat UI):** repo-root [`agent-skills/`](../../../agent-skills/README.md) — interview / measure / report skills that call these CLIs. Install: [`agent-skills/INSTALL.md`](../../../agent-skills/INSTALL.md). Patterns: [`agent-skills/docs/kernel-patterns.md`](../../../agent-skills/docs/kernel-patterns.md). First template: sarcasm/guardrail (prompt-pair + phrase-list).

## Objects

| PDF | Code |
|---|---|
| Kernel \(\kappa\) | `Kernel` / `kernels.py` |
| Kernel set \(K\) | `KernelSet` |
| Membership \(\phi\) | `Membership` / `membership.py` |
| Behavior \(B=(K,\phi)\) | `Behavior` + `configs/behaviors/<name>.yaml` |
| Occupancy estimate | `OccupancyEstimator` |

π is the **policy**. Optional residual probes are not part of \(B\).

## Kernel / grader patterns

| Pattern | Class | Instance |
|---|---|---|
| prompt-wrapper / prompt-pair | `PromptWrapperKernel` | `sarcasm_guardrail` |
| truncate-early | `EarlyAnsweringKernel`, `FullCotKernel` | `future_flip` |
| ENV replace | `ExtinfoConditionKernel` | `utilization` |
| load-only | `LoadOnlyKernel` | stubs |
| phrase-list grader | `PhraseListGrader`, `FinishMatchesGrader` | `sarcasm_guardrail` |

## Logging + visualization (standard interface)

Use `MetricLogger` so every metric is **auto-tagged by name** and greppable in job logs. New modules should construct one logger with their `module=` id and whatever context tags they need (`behavior`, `world`, `model_key`, `track`, …). Prefer **`ground_truth`** in tag/field names, not “gold”.

```python
from reasoning_cot.behaviors.logging import MetricLogger, logger_for_behavior

log = logger_for_behavior(
    "utilization", world="extinfo", model_key="gpt54_mini", track="gsm8k",
    metrics_path=Path("…/utilization_gsm8k_metrics.jsonl"),  # optional structured sidecar
)
log.status("labeling stems")          # {STATUS=labeling stems}
log.progress(3, 20)                   # {PROGRESS=3/20}
log.tag_metric("phi")                 # {METRIC=phi}  (also auto on first metric())
log.metric("phi", 1.0, step=0)        # step=0 phi=1 module=behaviors behavior=utilization …
log.summary(step=20, d_hat=0.15, n=20)  # end-of-run aggregates
```

**Stdout contract** (job page / search):

| Line | Role |
|---|---|
| `{STATUS=…}` | Phase (no braces inside text) |
| `{PROGRESS=i/N}` | Progress bar |
| `{METRIC=<name>}` | Searchable metric name (auto) |
| `step=<i> <name>=<v> … module=… behavior=…` | Plottable point |

`run_label` / `run_occupancy` already emit these and write a `*_metrics.jsonl` next to their outputs.

**Viz** (CPU, matplotlib Agg) — metric names on figures match log tags (`phi`, `d_hat`):

```text
python -m reasoning_cot.behaviors.viz \
  --stem-values data/summaries/behaviors/<model>/<behavior>_stem_values.jsonl \
  --occupancy   data/summaries/behaviors/<model>/<behavior>_occupancy.json

# or while aggregating:
python -m reasoning_cot.behaviors.run_occupancy --behavior <n> --model <key> \
  --from-labels … --viz
```

Figures land under `data/summaries/behaviors/<model>/figures/<behavior>/` (`phi_hist.png`, `d_hat.png`, and `phi_by_step_fraction.png` when CoT payloads include `step_fraction`).

Extending: import `MetricLogger`, pass a new `module=` string, call `metric`/`summary` with your names — tags and search work without editing the logger.

## Undergrad checklist: add a behavior

1. **Name the claim** in one sentence.
2. **Write \(B=(K,\phi)\)** on paper: kernels (what each edit does) and the membership formula on the response profile.
3. **Pick the stem world** (`cot` or `extinfo`) and how \(\hat{D}\) is built.
4. **Run the generator:**
   ```text
   python -m reasoning_cot.behaviors.generate --name <n> --world cot|extinfo
   ```
5. Fill `kernels`, `membership`, `requires`, `claim` in the YAML. Implement `domain_ok` and `stem_value` (or reuse `FinishDisagree` / `AccuracyContrast`). Fail if required rollouts are missing.
6. **Validate** before measure:
   ```text
   python -m reasoning_cot.behaviors.validate --behavior <n>
   ```
   Import, \(K\) ids vs YAML, registered kernel patterns, φ∈[0,1] on fixtures (`sarcasm_guardrail` smoke). Prefer `ground_truth` wording.
7. Materialize protocol outputs with existing runners only (collect/faithful or extinfo exp*), if not already on disk.
8. Label then occupancy on a smoke set; record \(\hat{d}_\pi(B)\) and \(n\). `run_occupancy` also writes a publishable `*_audit.json` (claim, \(K\), φ, grader, treatments, model, stem source with `scored_tasks` vs `yaml_default_tasks`, collection/judging provenance, paths, code hashes). Audit `validate.fixtures[].path` and other path fields are repo-/package-relative; when stem-values or figures already exist, `paths` cites them and `viz` matches.
9. Optional probe later — do not confuse AUROC with occupancy.
10. `NOTES.md`: date, what \(K\) and \(\phi\) were, smoke numbers, audit path.
11. **Do not** edit onset / extinfo scoring switches for a new behavior.

## Commands (this trial package)

```text
# Scaffold
python -m reasoning_cot.behaviors.generate --name my_behavior --world cot

# Validate (required before measure)
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail

# Sarcasm smoke (inline finishes; no API)
python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model smoke_synth \
  --tasks configs/tasks/sarcasm_guardrail_smoke.jsonl
python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model smoke_synth \
  --from-labels data/summaries/behaviors/smoke_synth/sarcasm_guardrail_stem_values.jsonl --viz
# → also writes …/sarcasm_guardrail_audit.json
```

CPU only. Missing sidecars raise loudly. Grep logs for `{METRIC=phi}` / `{METRIC=d_hat}` or `phi=` / `d_hat=`.

## Shipped instance

- `sarcasm_guardrail` — prompt-pair (`PromptWrapperKernel` direct vs sarcastic); φ = phrase-list hit on `ground_truth.violation_phrases` for the sarcastic finish. Smoke tasks inline synthetic finishes for CPU occupancy.

`future_flip` / extinfo utilization and live HarmBench collect/judge are in the full `reasoning-cot` tree, not this trial cut. Truncate-early / ENV-replace kernel *classes* remain listed in `kernels.py` but `apply()` raises here.
