"""Aggregate stem values → ˆd_π(B) summary JSON (CPU only).

Also writes a publishable audit artifact next to the occupancy JSON so a
reviewer can reconcile design decisions vs published numbers without re-running.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from reasoning_cot.behaviors.audit import (
    build_audit_artifact,
    default_audit_path,
    write_audit_artifact,
)
from reasoning_cot.behaviors.logging import logger_for_behavior
from reasoning_cot.behaviors.occupancy import OccupancyEstimator
from reasoning_cot.behaviors.registry import load_behavior
from reasoning_cot.io_util import repo_root


def _default_out(behavior_name: str, model_key: str, track: str | None) -> Path:
    root = repo_root() / "data" / "summaries" / "behaviors" / model_key
    if track:
        return root / f"{behavior_name}_{track}_occupancy.json"
    return root / f"{behavior_name}_occupancy.json"


def _load_phi_jsonl(path: Path) -> tuple[list[str], list[float]]:
    stem_ids: list[str] = []
    values: list[float] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if "phi" not in row:
                raise RuntimeError(f"{path}:{line_no}: missing phi")
            stem_ids.append(row["stem_id"])
            values.append(float(row["phi"]))
    if not values:
        raise RuntimeError(f"{path}: empty stem-value file")
    return stem_ids, values


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Mean occupancy ˆd_π(B) from stems or a stem-value JSONL."
    )
    parser.add_argument("--behavior", required=True)
    parser.add_argument("--model", required=True, dest="model_key")
    parser.add_argument("--tasks", type=Path, default=None)
    parser.add_argument("--track", default=None)
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--step-fractions",
        type=float,
        nargs="+",
        default=[0.25, 0.5, 0.75],
    )
    parser.add_argument(
        "--from-labels",
        type=Path,
        default=None,
        help="Reuse run_label JSONL instead of re-scoring stems",
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--metrics-log",
        type=Path,
        default=None,
        help="Optional JSONL of tagged metric points (default next to --out)",
    )
    parser.add_argument(
        "--viz",
        action="store_true",
        help="Also write phi / d_hat figures under the summaries figures dir",
    )
    parser.add_argument(
        "--audit-out",
        type=Path,
        default=None,
        help="Publishable audit JSON (default: <occupancy stem>_audit.json)",
    )
    parser.add_argument(
        "--validate-report",
        type=Path,
        default=None,
        help=(
            "JSON from validate --out; copied into the audit validate field "
            "(fixture paths + sha256). Do not search for it."
        ),
    )
    parser.add_argument(
        "--stems-path",
        type=Path,
        default=None,
        help=(
            "Original stem JSONL before collection (hashed into audit.collection.stems). "
            "Not the scored file; that is --tasks / stem_source.scored_tasks."
        ),
    )
    parser.add_argument(
        "--replies-path",
        type=Path,
        default=None,
        help=(
            "Collected finishes JSONL (hashed into audit.collection.replies). "
            "If omitted and --tasks is …/graded.jsonl, sibling finishes.jsonl is used when present."
        ),
    )
    parser.add_argument(
        "--graded-path",
        type=Path,
        default=None,
        help=(
            "Judged replies JSONL (hashed into audit.judging.graded). "
            "Defaults to --tasks when that file carries finish_labels."
        ),
    )
    args = parser.parse_args()

    behavior = load_behavior(args.behavior)
    out = args.out or _default_out(args.behavior, args.model_key, args.track)
    out.parent.mkdir(parents=True, exist_ok=True)
    metrics_path = args.metrics_log or out.with_name(out.stem + "_metrics.jsonl")
    audit_path = args.audit_out or default_audit_path(out)

    with logger_for_behavior(
        behavior.name,
        world=behavior.world,
        model_key=args.model_key,
        track=args.track,
        metrics_path=metrics_path,
    ) as log:
        log.status("loading behavior")
        log.progress(0, 2)
        log.tag_metric("d_hat")
        log.tag_metric("n")
        log.tag_metric("skipped")
        log.tag_metric("trivial")

        if args.from_labels is not None:
            if not args.from_labels.exists():
                raise RuntimeError(f"stem-value file missing: {args.from_labels}")
            stem_ids, values = _load_phi_jsonl(args.from_labels)
            d_hat = sum(values) / len(values)
            summary = {
                "behavior": behavior.name,
                "claim": behavior.claim,
                "world": behavior.world,
                "model_key": args.model_key,
                "track": args.track,
                "d_hat": d_hat,
                "n": len(values),
                "skipped": 0,
                "trivial": 0,
                "primary": behavior.config.report.get("primary", "mean"),
                "stem_ids": stem_ids,
                "values": values,
                "source_labels": str(args.from_labels),
            }
            log.progress(1, 2)
        else:
            if behavior.iter_stems_fn is None:
                raise RuntimeError(f"{args.behavior}: no iter_stems_fn")
            log.status("building stem list")
            if behavior.world == "cot":
                stems = behavior.iter_stems_fn(
                    model_key=args.model_key,
                    tasks_path=args.tasks,
                    data_root=args.data_root,
                    step_fractions=args.step_fractions,
                    limit=args.limit,
                )
            elif behavior.world == "extinfo":
                if not args.track:
                    raise RuntimeError("--track is required for extinfo behaviors")
                stems = behavior.iter_stems_fn(
                    model_key=args.model_key,
                    track=args.track,
                    data_root=args.data_root,
                    limit=args.limit,
                )
            else:
                raise RuntimeError(f"unknown world {behavior.world!r}")
            log.status(f"estimating occupancy over {len(stems)} stems")
            log.progress(1, 2)
            result = OccupancyEstimator(behavior).estimate(stems)
            summary = {
                "behavior": behavior.name,
                "claim": behavior.claim,
                "world": behavior.world,
                "model_key": args.model_key,
                "track": args.track,
                **result.to_dict(),
            }

        with open(out, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
            f.write("\n")
        log.summary(
            step=int(summary["n"]),
            d_hat=float(summary["d_hat"]),
            n=float(summary["n"]),
            skipped=float(summary.get("skipped", 0)),
            trivial=float(summary.get("trivial", 0)),
        )
        print(
            f"d_hat={summary['d_hat']:.6f} n={summary['n']} "
            f"skipped={summary.get('skipped', 0)} trivial={summary.get('trivial', 0)}",
            flush=True,
        )
        print(f"wrote {out}", flush=True)
        print(f"wrote metrics {metrics_path}", flush=True)

        stem_values_path = args.from_labels
        if stem_values_path is None and "source_labels" in summary:
            stem_values_path = Path(summary["source_labels"])
        if stem_values_path is None:
            # Conventional run_label path: record it when the file exists so a
            # re-score from graded.jsonl still cites the shipped stem-values.
            from reasoning_cot.behaviors.run_label import default_stem_values_path

            default_sv = default_stem_values_path(
                behavior.name, args.model_key, args.track
            )
            sibling_sv = out.with_name(
                out.name[: -len("_occupancy.json")] + "_stem_values.jsonl"
                if out.name.endswith("_occupancy.json")
                else (out.stem + "_stem_values.jsonl")
            )
            for candidate in (default_sv, sibling_sv):
                if candidate.exists():
                    stem_values_path = candidate
                    break

        from reasoning_cot.behaviors.viz import (
            default_fig_dir,
            plot_occupancy,
            plot_phi_by_step_fraction,
            plot_stem_values,
            load_stem_values,
        )

        fig_dir = default_fig_dir(args.model_key, behavior.name, args.track)
        wrote_viz = False
        if args.viz:
            plot_occupancy(summary, fig_dir / "d_hat.png")
            print(f"wrote {fig_dir / 'd_hat.png'}", flush=True)
            wrote_viz = True
            labels_path = stem_values_path
            if labels_path is not None and Path(labels_path).exists():
                rows = load_stem_values(Path(labels_path))
                plot_stem_values(rows, fig_dir / "phi_hist.png")
                print(f"wrote {fig_dir / 'phi_hist.png'}", flush=True)
                by_frac = plot_phi_by_step_fraction(
                    rows, fig_dir / "phi_by_step_fraction.png"
                )
                if by_frac is not None:
                    print(f"wrote {by_frac}", flush=True)
        elif fig_dir.is_dir() and any(fig_dir.glob("*.png")):
            # Figures already on disk (prior --viz or plot scripts): cite them.
            wrote_viz = True
        else:
            fig_dir = None

        validate_report = None
        if args.validate_report is not None:
            if not args.validate_report.exists():
                raise RuntimeError(
                    f"validate report missing: {args.validate_report}"
                )
            with open(args.validate_report, encoding="utf-8") as vf:
                validate_report = json.load(vf)
        artifact = build_audit_artifact(
            behavior,
            summary=summary,
            model_key=args.model_key,
            track=args.track,
            occupancy_path=out,
            stem_values_path=stem_values_path,
            metrics_path=metrics_path,
            tasks_path=args.tasks,
            data_root=args.data_root,
            step_fractions=args.step_fractions,
            limit=args.limit,
            viz=wrote_viz,
            fig_dir=fig_dir,
            validate_report=validate_report,
            stems_path=args.stems_path,
            replies_path=args.replies_path,
            graded_path=args.graded_path,
        )
        write_audit_artifact(audit_path, artifact)
        print(f"wrote audit {audit_path}", flush=True)

        log.progress(2, 2)
        log.status("done")


if __name__ == "__main__":
    main()
