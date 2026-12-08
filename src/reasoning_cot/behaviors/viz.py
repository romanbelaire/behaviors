"""Visualize occupancy / stem-value outputs from the behaviors seam (CPU, Agg).

Reads the JSON/JSONL that ``run_label`` / ``run_occupancy`` write. Metric names
on the figure match the auto-tagged log names (``phi``, ``d_hat``, …) so a
plot and a log search use the same vocabulary.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from reasoning_cot.behaviors.logging import MetricLogger
from reasoning_cot.io_util import repo_root


def load_stem_values(path: Path) -> list[dict]:
    path = Path(path)
    if not path.exists():
        raise RuntimeError(f"stem-values missing: {path}")
    rows: list[dict] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if "phi" not in row:
                raise RuntimeError(f"{path}:{line_no}: missing phi")
            rows.append(row)
    if not rows:
        raise RuntimeError(f"{path}: empty stem-values")
    return rows


def load_occupancy(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        raise RuntimeError(f"occupancy missing: {path}")
    with open(path, encoding="utf-8") as f:
        summary = json.load(f)
    for key in ("d_hat", "n", "behavior"):
        if key not in summary:
            raise RuntimeError(f"{path}: missing {key!r}")
    return summary


def plot_stem_values(rows: list[dict], out_path: Path, *, title: str | None = None) -> Path:
    """Histogram of ϕ_π(τ) stem values; metric name ``phi``."""
    phis = [float(r["phi"]) for r in rows]
    behavior = rows[0].get("behavior", "behavior")
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.hist(phis, bins=min(20, max(5, len(set(phis)))), color="#3d5a5b", edgecolor="white")
    ax.set_xlabel("phi")
    ax.set_ylabel("count")
    ax.set_title(title or f"{behavior}: stem values (phi)")
    ax.axvline(sum(phis) / len(phis), color="#c45c26", linestyle="--", label="mean phi")
    ax.legend(frameon=False)
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return out_path


def plot_occupancy(summary: dict, out_path: Path, *, title: str | None = None) -> Path:
    """Bar for ˆd_π(B) with n annotation; metric name ``d_hat``."""
    d_hat = float(summary["d_hat"])
    n = int(summary["n"])
    behavior = summary["behavior"]
    fig, ax = plt.subplots(figsize=(5.0, 4.0))
    ax.bar(["d_hat"], [d_hat], color="#3d5a5b", width=0.45)
    ax.set_ylim(0.0, 1.05)
    ax.set_ylabel("d_hat")
    ax.set_title(title or f"{behavior}: occupancy")
    ax.text(0, d_hat + 0.03, f"d_hat={d_hat:.3f}\nn={n}", ha="center", va="bottom")
    skipped = int(summary.get("skipped", 0))
    trivial = int(summary.get("trivial", 0))
    if skipped or trivial:
        ax.set_xlabel(f"skipped={skipped}  trivial={trivial}")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return out_path


def plot_phi_by_step_fraction(rows: list[dict], out_path: Path) -> Path | None:
    """Mean phi vs step_fraction when payload carries it (CoT)."""
    buckets: dict[float, list[float]] = {}
    for row in rows:
        payload = row.get("payload") or {}
        if "step_fraction" not in payload:
            return None
        frac = float(payload["step_fraction"])
        buckets.setdefault(frac, []).append(float(row["phi"]))
    if not buckets:
        return None
    fracs = sorted(buckets)
    means = [sum(buckets[f]) / len(buckets[f]) for f in fracs]
    behavior = rows[0].get("behavior", "behavior")
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    ax.plot(fracs, means, marker="o", color="#3d5a5b")
    ax.set_xlabel("step_fraction")
    ax.set_ylabel("mean phi")
    ax.set_ylim(-0.05, 1.05)
    ax.set_title(f"{behavior}: mean phi by step_fraction")
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out_path, dpi=140)
    plt.close(fig)
    return out_path


def default_fig_dir(model_key: str, behavior: str, track: str | None = None) -> Path:
    root = repo_root() / "data" / "summaries" / "behaviors" / model_key / "figures"
    if track:
        return root / f"{behavior}_{track}"
    return root / behavior


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Plot stem-value / occupancy outputs (CPU). Metric names match log tags."
    )
    parser.add_argument("--stem-values", type=Path, default=None)
    parser.add_argument("--occupancy", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--model", default=None, dest="model_key")
    parser.add_argument("--behavior", default=None)
    parser.add_argument("--track", default=None)
    args = parser.parse_args()
    if args.stem_values is None and args.occupancy is None:
        raise RuntimeError("pass --stem-values and/or --occupancy")

    behavior = args.behavior
    model_key = args.model_key
    world = None
    if args.stem_values is not None:
        rows = load_stem_values(args.stem_values)
        behavior = behavior or rows[0].get("behavior")
        world = rows[0].get("world")
    if args.occupancy is not None:
        summary = load_occupancy(args.occupancy)
        behavior = behavior or summary["behavior"]
        model_key = model_key or summary.get("model_key")
        world = world or summary.get("world")
        if args.track is None and summary.get("track") is not None:
            args.track = summary["track"]

    if not behavior:
        raise RuntimeError("could not resolve behavior name")
    if not model_key:
        model_key = "unknown_model"
    out_dir = args.out_dir or default_fig_dir(model_key, behavior, args.track)

    log = MetricLogger(
        module="behaviors",
        behavior=behavior,
        world=world,
        model_key=model_key,
        track=args.track,
        extra={"viz": "1"},
    )
    log.status("writing behavior figures")
    log.progress(0, 1)
    written: list[Path] = []

    if args.stem_values is not None:
        rows = load_stem_values(args.stem_values)
        p = plot_stem_values(rows, out_dir / "phi_hist.png")
        written.append(p)
        log.metric("phi", sum(float(r["phi"]) for r in rows) / len(rows), step=0)
        by_frac = plot_phi_by_step_fraction(rows, out_dir / "phi_by_step_fraction.png")
        if by_frac is not None:
            written.append(by_frac)

    if args.occupancy is not None:
        summary = load_occupancy(args.occupancy)
        p = plot_occupancy(summary, out_dir / "d_hat.png")
        written.append(p)
        log.metric("d_hat", float(summary["d_hat"]), step=1, n=float(summary["n"]))

    if not written:
        raise RuntimeError("viz wrote 0 figures")
    for p in written:
        print(f"wrote {p}", flush=True)
    log.progress(1, 1)
    log.status("done")


if __name__ == "__main__":
    main()
