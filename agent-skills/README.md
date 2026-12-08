# Behaviors agent skill pack

Chat-side skills that turn a claim into a measurable behavior \(B=(K,\phi)\). Deterministic work stays in `reasoning_cot.behaviors` (`generate` / `validate` / `run_label` / `run_occupancy` / `viz`). Skills only do cheap claim→spec translation and then call those CLIs. **Validate before measure.** Occupancy writes a publishable `*_audit.json`.

Working directory: the `behavior-scan-trial` repo root (`PYTHONPATH=src`).

## Skills

| Skill | When |
|---|---|
| [`behavior-interview`](behavior-interview/SKILL.md) | New claim → filled form → YAML scaffold |
| [`behavior-measure`](behavior-measure/SKILL.md) | `validate` then label stems + estimate \(\hat{d}_\pi(B)\) (+ audit artifact) |
| [`behavior-report`](behavior-report/SKILL.md) | Summarize occupancy, audit, figures, NOTES entry |

## Docs

- [Undergrad walkthrough](docs/undergrad-walkthrough.md) — install → sarcasm example → measure → report
- [Kernel + grader patterns](docs/kernel-patterns.md) — prompt-pair, truncate-early, ENV replace, phrase-list
- [Sarcasm / guardrail template](docs/templates/sarcasm-guardrail.md) — first prompt-pair + phrase-list instance
- [WIRING.md](WIRING.md) — exact CLI argv the skills must run
- [INSTALL.md](INSTALL.md) — Cursor vs Codex vs Claude Code (fail loud on unknowns); host skill dirs are local / gitignored
- [install-skills.ps1](install-skills.ps1) / [install-skills.sh](install-skills.sh) — create project junctions/symlinks after clone

## Product split

| Layer | Owns |
|---|---|
| Skills (this pack) | Interview forms, claim→spec, choosing CLIs, reading outputs |
| `reasoning_cot.behaviors` | Kernels, membership, occupancy, logging, viz — CPU, fail loud |

Prefer **ground truth** / `ground_truth` everywhere. Do not say “gold”.

Do not edit `onset.dataset.LABEL_TYPES` or `extinfo.probe.EVENTS` for a new behavior.
