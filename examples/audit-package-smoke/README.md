# Example audit package (smoke)

This folder holds a **slim** publishable audit sample for the synthetic
`smoke_synth` / `sarcasm_guardrail` run (\(n=2\), \(\hat{d}=0.5\)).

It is **not** a HarmBench reply dump. Full research audit packages with live
model replies stay in the private `reasoning-cot` tree under
`data/audit_packages/` and are omitted from this trial on purpose.

## What a reviewer needs

| File | Role |
|---|---|
| `sarcasm_guardrail_audit.json` | Claim, \(K\), φ, grader, \(n\), \(\hat{d}\), hashes, portable paths |
| `sarcasm_guardrail_occupancy.json` | Occupancy aggregate |
| `sarcasm_guardrail_validate.json` | Validate report (optional but useful) |
| `NOTES_excerpt.md` | Short human reading of the numbers |

Regenerate locally with the smoke commands in the repo root [README.md](../../README.md); copy the three JSON files from `data/summaries/behaviors/smoke_synth/` into this folder when you want a checked-in sample.

## Pointer (full research tree)

Full research audit packages live under `data/audit_packages/` in the private `reasoning-cot` tree (not shipped here).

Do not copy HarmBench graded replies into this starter.
