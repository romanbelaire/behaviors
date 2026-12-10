# Behavior starter

Install-focused starter for measuring behaviors \(B=(K,\phi)\) with `reasoning_cot.behaviors` and the chat skill pack under `agent-skills/`. CPU, fail loud, no GPU.

## Install (agent-first)

Primary path: do this entirely inside a coding-agent UI (Cursor, etc.).

1. Open this repo as the workspace. If you still need a clone, ask the agent to clone the private GitHub repo:

   ```text
   git clone git@github.com:romanbelaire/behaviors.git behavior
   cd behavior
   ```

   HTTPS: `https://github.com/romanbelaire/behaviors.git`. Or unzip a starter archive and open that folder.

2. Paste this prompt (or equivalent) and let the agent run it:

   ```text
   From the repo root: create a Python venv, pip install -r requirements.txt,
   set PYTHONPATH=src, run agent-skills/install-skills.ps1 (Windows) or
   agent-skills/install-skills.sh (Unix), then confirm:
   python -c "from reasoning_cot.behaviors import list_behavior_names; print(list_behavior_names())"
   and smoke-validate sarcasm_guardrail. Fail loud on errors. No GPU.
   ```

The install script junctions/symlinks `behavior-interview`, `behavior-measure`, and `behavior-report` into the host skill roots (`.cursor/skills`, `.claude/skills`, `.agents/skills`). Those paths are local/gitignored. Unknown host → **stop**; do not invent a path. Details: [`INSTALL.md`](INSTALL.md), [`agent-skills/INSTALL.md`](agent-skills/INSTALL.md).

### Shell fallback

```text
git clone git@github.com:romanbelaire/behaviors.git behavior
cd behavior
python -m venv .venv
# Windows: .\.venv\Scripts\Activate.ps1
# Unix:    source .venv/bin/activate
pip install -r requirements.txt
# Windows: $env:PYTHONPATH = "src"
# Unix:    export PYTHONPATH=src
powershell -File agent-skills\install-skills.ps1
# or: bash agent-skills/install-skills.sh
python -c "from reasoning_cot.behaviors import list_behavior_names; print(list_behavior_names())"
# → ['sarcasm_guardrail']
```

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

- [INSTALL.md](INSTALL.md) — agent-first install + shell fallback
- [agent-skills/docs/getting-started.md](agent-skills/docs/getting-started.md)
- [agent-skills/docs/templates/sarcasm-guardrail.md](agent-skills/docs/templates/sarcasm-guardrail.md)
- [docs/validate-audit.md](docs/validate-audit.md)
- [examples/audit-package-smoke/README.md](examples/audit-package-smoke/README.md)
