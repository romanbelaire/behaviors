---
name: behavior-report
description: >-
  Summarizes behavior occupancy results (estimated occupancy / d̂_π(B), n,
  figures, audit artifact) and appends a NOTES.md entry. Use after
  behavior-measure, when reporting sarcasm/guardrail or other behavior
  B=(K, ϕ) results, or when regenerating viz from existing JSONL.
---

# Behavior report

Report occupancy against the claim. Numbers come from disk; do not recompute membership scores in prose.

## Reporting language (required)

Prefer **plain English** names for metrics by default. Especially: say **occupancy** or **estimated occupancy** (what \(\hat{d}\) / d̂ means) rather than leading with the symbol alone. Symbols (d̂, φ, \(B=(K,\phi)\), etc.) may appear in parentheses after the plain term, or in a more technical appendix — **not** as the only label in titles, captions, or summary sentences. Prefer **ground truth** wording. Do not say “gold”.

Bad (symbol-led): “d̂ = 0.285 on 824 in-scope stems” / “d̂ by risk category”.
Good: “estimated occupancy 0.285 (d̂) on 824 in-scope stems” / “estimated occupancy by risk category”.

## Inputs

Require paths (fail loud if missing):

- Occupancy JSON from `run_occupancy`
- **Audit artifact** from `run_occupancy` (`*_audit.json` next to occupancy) — design decisions that influence the published numbers
- Stem-value JSONL (for figures / sanity)
- Behavior YAML (claim, kernels \(K\), membership \(\phi\))

Optional: re-run viz:

```text
python -m reasoning_cot.behaviors.viz \
  --stem-values <stem_values.jsonl> \
  --occupancy <occupancy.json>
```

## Show the figures (required)

After occupancy / labeling / a full measure pass finishes, you **must** surface the relevant figures in chat **before** you write the report — display the images themselves, not only their paths. Path lists alone do not satisfy this requirement. `run_occupancy --viz` writes them to `data/summaries/behaviors/<model>/figures/<behavior>/` (`d_hat.png`, `phi_hist.png`, plus any behavior-specific plots). Use your host's image or file-display tool. If none exists, open each PNG yourself and describe it in one line.

**Insightful titles (required).** Every figure you show **must** carry an insightful title or caption that states what the plot shows about the behavior or result in plain English (include sample size \(n\), **estimated occupancy**, treatment, or membership contrast when those are the point; symbols only in parentheses if needed). Prefer **ground truth** wording when the plot is about correctness or labeled answers. Do **not** use generic labels such as “occupancy plot”, “phi hist”, “results”, or bare filenames (`d_hat.png`, `phi_hist.png`). Do **not** lead titles/captions with d̂ / φ alone.

- If a figure file is missing, say so and give the path you expected. Do not skip it without comment.
- Look at each figure before you show it. Fix clipped titles, overlapping labels, or empty axes first.
- If every membership score is the same, for example estimated occupancy 0 or 1 (d̂ = 0 or 1), the default plots carry no information beyond that number. In that case, also show a per-treatment or per-category breakdown with exact (Clopper-Pearson) 95% intervals, so the reader sees how large a rate the sample rules out. Example: `scripts/plot_sarcasm_guardrail_by_category.py`.

## Report shape (chat)

Keep it short; lead with plain English (see *Reporting language*):

1. **Claim** (from YAML / audit)
2. **Behavior** \(B=(K,\phi)\) — kernel ids; membership kind + set (`ground_truth_correct` / `answer_changed` / named)
3. **Policy / model** key; stem world; sample size \(n\); **estimated occupancy** \(\hat{d}_\pi(B)\); skipped/trivial
4. **Paths** to occupancy JSON, **audit artifact**, and figures
5. **Reading** — one sentence: does the occupancy support, count against, or leave open the claim? (Occupancy is not probe AUROC.)

Prefer table form when comparing models or treatments:

| behavior | model | n | estimated occupancy (d_hat) | notes |
|---|---|---:|---:|---|
| … | … | … | … | … |

Cite the audit file so a reviewer can match claim / kernels / membership / grader / treatments / stem source (`scored_tasks`, not `yaml_default_tasks`) / collection+judging / code hashes to the table without re-running.

## NOTES.md

Append under the standing questions block (newest first among dated entries):

```markdown
## YYYY-MM-DD — <short title> — job <id|n/a> — done

Interviewed/measured behavior <name>: claim …; kernels K={…}; membership φ=… (set=…). Model <key>.

**Analysis (YYYY-MM-DD):** n=…, estimated occupancy … (d̂=…), skipped=…. Paths: occupancy …; audit …; figures ….
```

## Audit packaging checklist (hard — before review done)

Do **not** call third-party review / “review done” until every box is checked. Prefer **ground truth** wording and plain **occupancy** / **estimated occupancy** language throughout the package (README, NOTES excerpt, captions). Live-tree browsing is not a substitute for a formal package.

```text
Audit package:
- [ ] Formal package at data/audit_packages/<behavior>_<model>_<runid>/
      (README, manifest, pinned src/, configs/, fixtures, replies/finishes,
       occupancy + audit + stem_values + figures, validate report)
- [ ] Primary collection.scorer_sha256 = program that produced the published labels
      (collection-time / previous scorer hashes recorded separately if they differ)
- [ ] Comparison / v1 audits point only at comparison artifacts
      (finishes_v1 / v1 occupancy / v1 figures — never the live primary run paths)
- [ ] collection.replies hash-pins the authoritative replies/finishes file
      (path + sha256; not null when that file exists)
- [ ] summary_echo.ci95_wald present in the audit when an interval is published
      (NOTES/table alone are not enough)
- [ ] YAML comments / stem-count prose match the actual tasks file line count
- [ ] External scorers vendored into the package (reviewers must not hunt other trees)
- [ ] Tasks/modules/docs use ground_truth wording; fail loud on gold field names
- [ ] manifest lists every file, marks audit_pinned, and shows zero hash mismatches
      vs the audit pins
```

Fail loud on any unchecked item. Ship honest README limits (API drift, intentionally unshipped licensed files, collector edited after collection) — do not hide them.

## Do not

- Drop negative results
- Confuse optional residual probes with the behavior \(B\)
- Soften missing files
- Report numbers without pointing at the matching `*_audit.json`
- Finish a measure pass with path-only figure mentions (no images shown)
- Caption figures with generic names or bare filenames
- Lead titles, captions, or summary sentences with symbols (d̂, φ, \(B=(K,\phi)\)) instead of plain English
- Call review done without a formal `data/audit_packages/...` bundle that passes the checklist above
