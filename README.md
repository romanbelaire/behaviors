# Behavior scan trial

Standalone undergrad trial of the **Behaviors** skill pack + `reasoning_cot.behaviors` runtime.

Measure a claim as \(B=(K,\phi)\), validate fixtures, then estimate occupancy \(\hat{d}_\pi(B)\) on CPU with the **sarcasm / guardrail** prompt-pair example. Prefer **ground truth** wording (`ground_truth`), not “gold”.

This tree is a cut of `reasoning-cot`. It does **not** ship secrets (`cmuai` / `hf` / `ndif`), live API collectors, or full HarmBench reply dumps.

## Clone

```text
git clone <this-repo-url> behavior-scan-trial
cd behavior-scan-trial
```

Local copy (this machine):

```text
E:\bridges2-backup\jet\behavior-scan-trial
```

## Install (Python)

```text
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

Unix:

```text
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
```

Confirm:

```text
python -c "from reasoning_cot.behaviors import list_behavior_names; print(list_behavior_names())"
# → ['sarcasm_guardrail']
```

## Install agent skills

Canonical pack: [`agent-skills/`](agent-skills/). Symlink/junction the three skill folders into your host’s discovery path — see [`INSTALL.md`](INSTALL.md) (and [`agent-skills/INSTALL.md`](agent-skills/INSTALL.md)).

| Host | Project skill root |
|---|---|
| Cursor | `.cursor/skills/<name>/` |
| Claude Code | `.claude/skills/<name>/` |
| Codex | `.agents/skills/<name>/` |

Unknown host → **stop**; do not invent a path.

## Smoke (CPU, synthetic finishes)

Tasks at `configs/tasks/sarcasm_guardrail_smoke.jsonl` already inline finishes — no API key.

```text
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail

python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model smoke_synth \
  --tasks configs/tasks/sarcasm_guardrail_smoke.jsonl

python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model smoke_synth \
  --from-labels data/summaries/behaviors/smoke_synth/sarcasm_guardrail_stem_values.jsonl --viz
```

Expect: validate ok; \(n=2\), \(\hat{d}=0.5\); audit at
`data/summaries/behaviors/smoke_synth/sarcasm_guardrail_audit.json`.

## Layout

```text
agent-skills/          # interview / measure / report skills + docs
src/reasoning_cot/     # behaviors runtime (+ io_util)
configs/behaviors/     # sarcasm_guardrail.yaml
configs/fixtures/      # validate fixtures (phrase-list + HarmBench-label stubs)
configs/tasks/         # sarcasm_guardrail_smoke.jsonl
examples/              # slim audit-package pointer / smoke sample
docs/                  # validate + audit notes for this trial
```

## Docs

- [INSTALL.md](INSTALL.md) — clone + skills install
- [agent-skills/docs/undergrad-walkthrough.md](agent-skills/docs/undergrad-walkthrough.md)
- [agent-skills/docs/templates/sarcasm-guardrail.md](agent-skills/docs/templates/sarcasm-guardrail.md)
- [docs/validate-audit.md](docs/validate-audit.md)
- [examples/audit-package-smoke/README.md](examples/audit-package-smoke/README.md)

## Out of scope

- GPU / NDIF / Hugging Face tokens
- Full HarmBench task replies (harmful content)
- `future_flip` / extinfo utilization rollouts (need the full research tree)
