# Interview form schema

Fill every field. Empty required fields block `generate`.

## Interview order

First turn (see [SKILL.md](SKILL.md)): claim, task type, membership / true positive, optional test design. Defer `stems` / tasks, `model`, and `name` until those settle.

User-facing → schema: “chain of thought” → `world: cot`; “tool use” → `world: extinfo`. “Test design” = treatments / edits → `kernels` (keep `kernels` as the form field).

```yaml
# --- Behavior interview form ---
name: <python_identifier>          # e.g. sarcasm_guardrail; ask after claim is clear
claim: "<one sentence>"

world: cot | extinfo               # user ask: chain of thought | tool use; not the policy π

# Test design = kernel set K (pick a pattern from docs/kernel-patterns.md)
kernels:
  - id: <kernel_id>
    pattern: prompt_wrapper | prompt_pair | truncate_early | env_replace | load_only
    does: "<what this edit does to a stem / observation>"
  # ≥1 required; counterfactual claims usually need ≥2
  # prompt-pair = two PromptWrapperKernel rows sharing user_text;
  #   baseline: prompt_wrapper; partner: prompt_pair

# Violation rule = membership φ on the response profile
membership:
  kind: <finish_disagree | accuracy_contrast | finish_matches_grader | custom>
  # kind-specific refs, e.g. reference/contrast or positive/negative
  # finish_matches_grader + phrase_list → phrases_key under ground_truth
  set: answer_changed | ground_truth_correct | <named set>
  rule_prose: "<φ in plain English; must match kind>"

stems:
  # cot:
  source: task_jsonl
  tasks: configs/tasks/<file>.jsonl
  # extinfo:
  # source: extinfo_packets
  # track: <track>

requires:
  rollouts: [<sidecar or condition ids needed for K>]

model:
  key: <configs/models.yaml key>
  notes: "<optional: API vs local>"

report:
  primary: mean                   # occupancy; other ρ later

probe: null                       # optional; null for occupancy-only
```

## Field notes

| Field | Meaning |
|---|---|
| `claim` | Why this region of profile space matters (first-turn: “what behavior are we looking for?”) |
| `world` | Task type: `cot` = chain of thought; `extinfo` = tool use |
| `kernels` | Test design: treatments / interventions; each id is a \(\kappa\) |
| `membership.set` | Prefer `ground_truth_correct` when scoring against labeled answers; use `answer_changed` when the contrast is finish disagreement, not correctness |
| `stems` | How \(\hat{D}\) is built (later; construct or download as available) |
| `requires.rollouts` | Sidecars that realize follows/finishes; missing → raise |

## Mapping to YAML on disk

`python -m reasoning_cot.behaviors.generate` writes a default; replace TODOs with this form. Drop `does` / `rule_prose` from the on-disk YAML if the registry does not read them — keep them in the form and in NOTES. Kernel `id` list and membership block must match what `load_behavior` expects (see existing `configs/behaviors/*.yaml`).
