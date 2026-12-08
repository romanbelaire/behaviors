# CLI wiring (`reasoning_cot.behaviors`)

Skills never reimplement occupancy. They fill a form, then run these modules from the **repo root** with `PYTHONPATH=src` (or an editable install). CPU only. Missing sidecars must raise — do not catch and invent defaults.

Prefer field name **`ground_truth`** in YAML, JSON, and prose. Reject “gold”.

## Environment

```text
cd <behavior-scan-trial-repo-root>
# either:
set PYTHONPATH=src          # Windows cmd
$env:PYTHONPATH = "src"     # PowerShell
export PYTHONPATH=src       # Unix
```

Model keys come from `configs/models.yaml`. Task lists under `configs/tasks/`. Behavior YAMLs under `configs/behaviors/`.

## Commands skills call

### 1. Scaffold — after interview form is complete

```text
python -m reasoning_cot.behaviors.generate --name <identifier> --world cot|extinfo
```

- `<identifier>` must be a Python identifier (`sarcasm_guardrail`, not `sarcasm-guardrail`).
- Writes `configs/behaviors/<name>.yaml` and `src/reasoning_cot/behaviors/<world>/<name>.py`.
- Refuses overwrite unless `--force` (skills: ask before `--force`).

Then edit the YAML (claim, kernels, membership, stems, requires) and implement `domain_ok` / `stem_value` (or a library membership). Skills may draft those edits; they do not silently change onset/extinfo switches.

### 2. Validate — post-generate gate (required before measure)

```text
python -m reasoning_cot.behaviors.validate --behavior <name> \
  [--out <validate.json>] [--fixture] [--fixture-file PATH]
```

Import module; YAML \(K\) ids match runtime; kernel patterns registered; reject gold wording. Runs every fixture path listed under the behavior YAML block:

```yaml
validate:
  fixtures:
    - configs/fixtures/<behavior>/<fixture_name>.jsonl
```

Fixture rows are stem rows plus one `expect` key (`phi` / `raises` / `out_of_domain`); `expect` is stripped before the behavior sees the row. Optional first line `{"fixture_meta": {"d_hat": …}}` checks mean φ over `expect.phi` rows. `--fixture` runs the YAML list and raises if it is empty. `--fixture-file` (repeatable) adds extra fixture files; a missing path raises. `sarcasm_guardrail` always runs its listed fixtures (phrase-list + HarmBench-label stubs). Exit non-zero → stop; do not measure.

### 3. Measure — label stems \(\phi_\pi(\tau)\)

**CoT:**

```text
python -m reasoning_cot.behaviors.run_label --behavior <name> --model <key> \
  --tasks configs/tasks/<tasks>.jsonl [--limit N]
```

**Extinfo:**

```text
python -m reasoning_cot.behaviors.run_label --behavior <name> --model <key> \
  --track <track> [--limit N]
```

Outputs: `data/summaries/behaviors/<model>/<behavior>[_<track>]_stem_values.jsonl` (+ `*_metrics.jsonl`).

Prereqs (fail loud if absent):

| World | Need on disk |
|---|---|
| `cot` | Trajectories + `faithful.jsonl` (or live kernels that can rebuild follows) for required rollouts |
| `extinfo` | Packets + exp3 (or equivalent) rollouts for required condition ids |

Materialize with existing collectors only (`reasoning_cot.collect.*`, `reasoning_cot.faithful.*`, `reasoning_cot.extinfo.*`) — not ad-hoc GPU scripts from the skill.

### 4. Measure — occupancy \(\hat{d}_\pi(B)\) + audit artifact

```text
python -m reasoning_cot.behaviors.run_occupancy --behavior <name> --model <key> \
  [--track <track>] --from-labels <stem_values.jsonl> [--viz] \
  [--validate-report <validate.json>]
```

Or omit `--from-labels` to re-score stems (same args as `run_label`). `--viz` writes figures under `data/summaries/behaviors/<model>/figures/<behavior>/`.

Always also writes a publishable **audit** JSON next to occupancy:

```text
data/summaries/behaviors/<model>/<behavior>[_<track>]_audit.json
```

Fields: claim, \(K\), φ / grader rules, treatments, model, stem source, \(n\), \(\hat{d}\), paths, module/YAML hashes, plus **collection** / **judging** when the scored file carries finishes/labels (policy, judge, decode settings, collector/judge sha256, and stems/replies/graded hashes when those paths are known). Pass `--validate-report` (the validate `--out` file; do not search for it) to copy fixture paths + sha256 into `audit.validate`. Fixture `path` strings are **repo-/package-relative** (forward slashes), never a live host absolute path — sha256 still binds the bytes. Stem source: **`scored_tasks` / `tasks_path`** is the file actually scored for \(\hat{d}\); **`yaml_default_tasks`** is only the YAML smoke/default and must not be read as the scored set. Pass `--stems-path` / `--replies-path` / `--graded-path` to pin collection artifacts (sibling `finishes.jsonl` is used when `--tasks` is `…/graded.jsonl`). When the conventional `*_stem_values.jsonl` or figures dir already exists, `paths.stem_values` / `paths.figures_dir` record them and `viz` is true even if this occupancy call re-scored from `--tasks` without `--from-labels` / `--viz`. Override audit path with `--audit-out`.

### 5. Report — figures only (optional if `--viz` already used)

```text
python -m reasoning_cot.behaviors.viz \
  --stem-values data/summaries/behaviors/<model>/<behavior>_stem_values.jsonl \
  --occupancy   data/summaries/behaviors/<model>/<behavior>_occupancy.json
```

When the measure pass finishes, **behavior-report** **must** display the relevant figures in chat with insightful plain-English titles (what each plot shows about the behavior/result; prefer **estimated occupancy** and **ground truth** wording; symbols only in parentheses) — not path-only mentions, generic labels like “occupancy plot”, or symbol-led captions. See **behavior-report** → *Reporting language*.

### 6. Report — NOTES

Append a dated entry to repo-root `NOTES.md`: claim, kernels, membership, model, sample size, **estimated occupancy** (d̂), occupancy + audit paths. Plain sentences; do not lead with symbols alone.

### 7. Report — formal audit package (before review done)

Third-party review is not done until a formal package exists at:

```text
data/audit_packages/<behavior>_<model>_<runid>/
```

Hard checklist lives in **behavior-report** → *Audit packaging checklist*: primary `scorer_sha256` = program that produced published labels; comparison audits point at comparison artifacts only; hash-pin `collection.replies`; put `summary_echo.ci95_wald` in the audit; YAML comments match stem counts; vendor external scorers; **ground truth** wording; manifest `audit_pinned` with zero hash mismatches. Prefer plain **occupancy** language in the package README.

## Log tags (job page)

Runs emit `{STATUS=…}`, `{PROGRESS=i/N}`, `{METRIC=phi}` / `{METRIC=d_hat}`, and `step=` lines. Grep those; do not invent metric names.

## What skills must not do

- Edit `onset.dataset.LABEL_TYPES` or `extinfo.probe.EVENTS`.
- Soften missing-data errors.
- Use GPU from the skill path.
- Call a host install path that is not listed in [INSTALL.md](INSTALL.md).
