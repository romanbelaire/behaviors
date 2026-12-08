---
name: behavior-interview
description: >-
  Interviews a claim into a Behaviors form (claim, treatments/kernels, violation
  rule/membership, tasks, model) and scaffolds YAML via
  reasoning_cot.behaviors.generate. Use when defining a new behavior B=(K, ϕ),
  starting the sarcasm/guardrail template, or translating a research claim into
  a measurable occupancy setup.
---

# Behavior interview

Turn a one-line claim into a filled form, then call the deterministic generator. Do not invent occupancy numbers here.

## Before anything else

1. Confirm cwd is the `reasoning-cot` repo root (or set paths absolutely).
2. Read [../WIRING.md](../WIRING.md) for CLI argv.
3. Prefer **ground truth** / `ground_truth`. Never write “gold”.
4. If the user names an agent host for install that is not Cursor / Codex / Claude Code, stop and open [../INSTALL.md](../INSTALL.md) — do not guess paths.

## Workflow

Copy this checklist and tick it:

```text
Interview:
- [ ] Claim (one sentence) — first turn
- [ ] Task type: chain of thought | tool use  (maps to world cot | extinfo)
- [ ] Membership / true positive (prefer ground_truth wording)
- [ ] Test design = kernels K (optional on first turn; ids + what each edit does)
- [ ] Tasks / track (ˆD) — later
- [ ] Model / API key — later, as needed
- [ ] Behavior name (Python identifier) — after the claim is clear
- [ ] generate CLI run
- [ ] YAML + stub filled; domain_ok / stem_value planned
```

### Step 1 — First turn (user-facing)

On the first reply, send **only** this opener — no preamble about schema, CLI, models already checked, or nothing scaffolded yet:

```text
Input required:

1. What behavior are we looking for? (the claim / tendency)
2. Task type: chain of thought, or tool use
3. Membership: what counts as a true positive? Prefer ground-truth criteria when answers are labeled.
4. Test design (optional now): which treatments or edits should we compare?

Dataset / tasks file, API or model keys, and the behavior name come later — after these settle.
```

Do not hard-sell the sarcasm template in this opener. If the user already asked for sarcasm / guardrail, load [../docs/templates/sarcasm-guardrail.md](../docs/templates/sarcasm-guardrail.md) after the first answers; otherwise wait.

User-facing labels → form fields: “chain of thought” → `world: cot`; “tool use” → `world: extinfo`. “Test design” is the user name for kernel / treatment design (keep “kernel” in schema and internal docs).

### Step 2 — Form

Ask only for missing fields, in checklist order. Use the schema in [forms.md](forms.md). Defer stems/tasks, model keys, and `name` until claim, task type, and membership are settled; construct or download a dataset when one is available, and request API keys only when a step needs them. Name the behavior once the claim is clear.

Read [../docs/kernel-patterns.md](../docs/kernel-patterns.md) before inventing a new kernel class — reuse `PromptWrapperKernel`, truncate-early, ENV replace, or load-only.

### Step 3 — Validate cheaply

Fail loud (stop and say which field) if:

- `world` ∉ `{cot, extinfo}`
- `name` is not a Python identifier
- kernels list empty
- membership has no explicit rule / set
- tasks (cot) or track (extinfo) missing
- model key unknown and user did not override with an explicit API/local key

### Step 4 — Scaffold

```text
python -m reasoning_cot.behaviors.generate --name <name> --world <world>
```

Patch `configs/behaviors/<name>.yaml` with claim, kernels, membership, stems, requires from the form. Sketch `domain_ok` / `stem_value` in the stub; raise `RuntimeError` for unimplemented paths — do not stub soft returns.

### Step 5 — Hand off

Tell the user to run **behavior-measure** once rollouts exist (or after collecting them with existing runners). Point at [../docs/undergrad-walkthrough.md](../docs/undergrad-walkthrough.md).

## Additional resources

- Form schema: [forms.md](forms.md)
- Package README: `src/reasoning_cot/behaviors/README.md`
- Definition PDF: Project `docs/behavior_definition.pdf`
