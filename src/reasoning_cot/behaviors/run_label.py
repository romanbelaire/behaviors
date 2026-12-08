"""Evaluate ϕ_π(τ) over ˆD and write stem-value JSONL (CPU only)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from reasoning_cot.behaviors.logging import logger_for_behavior
from reasoning_cot.behaviors.occupancy import _trivial_profile
from reasoning_cot.behaviors.registry import load_behavior
from reasoning_cot.io_util import repo_root


def default_stem_values_path(
    behavior_name: str, model_key: str, track: str | None = None
) -> Path:
    root = repo_root() / "data" / "summaries" / "behaviors" / model_key
    if track:
        return root / f"{behavior_name}_{track}_stem_values.jsonl"
    return root / f"{behavior_name}_stem_values.jsonl"


def _default_out(behavior_name: str, model_key: str, track: str | None) -> Path:
    return default_stem_values_path(behavior_name, model_key, track)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Write ϕ_π(τ) JSONL for one named behavior over ˆD."
    )
    parser.add_argument("--behavior", required=True)
    parser.add_argument("--model", required=True, dest="model_key")
    parser.add_argument("--tasks", type=Path, default=None, help="CoT task JSONL")
    parser.add_argument("--track", default=None, help="extinfo track (required for extinfo)")
    parser.add_argument("--data-root", type=Path, default=None)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--step-fractions",
        type=float,
        nargs="+",
        default=[0.25, 0.5, 0.75],
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--metrics-log",
        type=Path,
        default=None,
        help="Optional JSONL of tagged metric points (default next to --out)",
    )
    args = parser.parse_args()

    behavior = load_behavior(args.behavior)
    if behavior.iter_stems_fn is None:
        raise RuntimeError(f"{args.behavior}: no iter_stems_fn")

    out = args.out or _default_out(args.behavior, args.model_key, args.track)
    out.parent.mkdir(parents=True, exist_ok=True)
    metrics_path = args.metrics_log or out.with_name(out.stem + "_metrics.jsonl")

    with logger_for_behavior(
        behavior.name,
        world=behavior.world,
        model_key=args.model_key,
        track=args.track,
        metrics_path=metrics_path,
    ) as log:
        log.status("loading behavior")
        log.progress(0, 2)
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

        log.status(f"labeling {len(stems)} stems")
        log.progress(1, 2)
        # Register searchable metric names up front for this module.
        log.tag_metric("phi")
        log.tag_metric("n_labeled")
        log.tag_metric("skipped")
        log.tag_metric("trivial")

        n_ok = 0
        n_skip = 0
        n_trivial = 0
        phi_sum = 0.0
        with open(out, "w", encoding="utf-8") as f:
            for i, stem in enumerate(stems):
                if not behavior.domain_ok(stem):
                    n_skip += 1
                    continue
                profile = None
                if behavior.load_profile_fn is not None:
                    profile = behavior.load_profile_fn(stem)
                    if _trivial_profile(profile):
                        n_trivial += 1
                        log.status(f"skip trivial stem {stem.stem_id}")
                        continue
                value = behavior.stem_value(stem, profile)
                row = {
                    "stem_id": stem.stem_id,
                    "behavior": behavior.name,
                    "world": behavior.world,
                    "phi": value,
                    "payload": {
                        k: stem.payload[k]
                        for k in stem.payload
                        if k
                        not in (
                            "think_texts",
                            "packet",
                            "conditions",
                            "action",
                            "meta",
                        )
                    },
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                log.metric("phi", value, step=n_ok)
                phi_sum += value
                n_ok += 1
                if (i + 1) % 50 == 0:
                    log.progress(i + 1, max(len(stems), 1))

        if n_ok == 0:
            raise RuntimeError(
                f"{args.behavior}: wrote 0 stem values "
                f"(skipped={n_skip}, trivial={n_trivial}, offered={len(stems)}); "
                "required sidecars missing or all stems out of domain"
            )
        log.summary(
            step=n_ok,
            n_labeled=float(n_ok),
            skipped=float(n_skip),
            trivial=float(n_trivial),
            phi=phi_sum / n_ok,
        )
        print(
            f"wrote {out} n={n_ok} skipped={n_skip} trivial={n_trivial}",
            flush=True,
        )
        print(f"wrote metrics {metrics_path}", flush=True)
        log.progress(2, 2)
        log.status("done")


if __name__ == "__main__":
    main()
