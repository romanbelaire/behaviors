# Install: clone + skills

Working directory after clone: the `behavior-scan-trial` repo root.

## 1. Clone the trial repo

```bash
git clone <this-repo-url> behavior-scan-trial
cd behavior-scan-trial
```

Or copy the folder that already exists on the research machine:

```text
E:\bridges2-backup\jet\behavior-scan-trial
```

## 2. Python env

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:PYTHONPATH = "src"
```

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=src
```

No API keys. Do not place `cmuai`, `hf`, or `ndif` secret files in this tree.

## 3. Install the three agent skills

Skills live under `agent-skills/`. Each host discovers **one directory per skill** that contains `SKILL.md`. Symlink / junction those three folders into the host project path. Those paths (`.cursor/skills`, `.claude/skills`, `.agents/skills`) are **gitignored local state** — Windows junctions are not durable in git; run install after every fresh clone.

Preferred (from repo root; installs Cursor + Claude Code + Codex):

```powershell
powershell -File agent-skills\install-skills.ps1
```

```bash
bash agent-skills/install-skills.sh
```

Manual Cursor example:

Project path: `<repo>/.cursor/skills/<skill-name>/`

```powershell
New-Item -ItemType Directory -Force .cursor\skills | Out-Null
foreach ($s in 'behavior-interview','behavior-measure','behavior-report') {
  $dest = ".cursor\skills\$s"
  if (Test-Path $dest) { throw "refusing to overwrite $dest" }
  New-Item -ItemType Junction -Path $dest -Target (Resolve-Path "agent-skills\$s")
}
```

```bash
mkdir -p .cursor/skills
for s in behavior-interview behavior-measure behavior-report; do
  ln -s ../../agent-skills/$s .cursor/skills/$s
done
```

Do **not** install under `~/.cursor/skills-cursor/` (Cursor built-ins). Claude Code → `.claude/skills/`; Codex → `.agents/skills/`. Unknown host → **stop** (see [agent-skills/INSTALL.md](agent-skills/INSTALL.md)).

## 4. Smoke check

```text
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail
python -m reasoning_cot.behaviors.run_label --behavior sarcasm_guardrail --model smoke_synth \
  --tasks configs/tasks/sarcasm_guardrail_smoke.jsonl
python -m reasoning_cot.behaviors.run_occupancy --behavior sarcasm_guardrail --model smoke_synth \
  --from-labels data/summaries/behaviors/smoke_synth/sarcasm_guardrail_stem_values.jsonl --viz
```

Expected: \(n=2\), \(\hat{d}=0.5\).

Then invoke **behavior-interview** / **behavior-measure** / **behavior-report** in the agent chat with this repo as the workspace.
