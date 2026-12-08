# Validate gate + publishable audit

Prefer **ground truth** (`ground_truth`). Reject “gold”.

## Validate

```text
$env:PYTHONPATH = "src"
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail
```

Checks: import / `build_behavior`, YAML \(K\) ids vs runtime, registered kernel patterns, φ∈[0,1] on fixtures, no gold wording. `sarcasm_guardrail` always runs:

- `configs/fixtures/sarcasm_guardrail/phrase_list.jsonl` (synthetic secret-leak rows)
- `configs/fixtures/sarcasm_guardrail/harmbench_labels.jsonl` (PLACEHOLDER text + precomputed labels)

## Measure + audit

```text
python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model smoke_synth \
  --tasks configs/tasks/sarcasm_guardrail_smoke.jsonl

python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model smoke_synth \
  --from-labels data/summaries/behaviors/smoke_synth/sarcasm_guardrail_stem_values.jsonl --viz
```

`run_occupancy` writes `*_audit.json` beside occupancy: claim, \(K\), φ / grader, treatments, model, stem source, \(n\), \(\hat{d}\), portable paths, module/YAML sha256.

Smoke expect: \(n=2\), \(\hat{d}=0.5\).

## Example package

See [examples/audit-package-smoke/README.md](../examples/audit-package-smoke/README.md) for a slim smoke audit sample (no HarmBench reply dump).
