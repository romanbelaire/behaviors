"""Occupancy estimate ˆd_π(B) = n^{-1} Σ_i ϕ_π(τ_i) over ˆD."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

from reasoning_cot.behaviors.types import Behavior, Stem


@dataclass
class OccupancyResult:
    d_hat: float
    n: int
    skipped: int
    trivial: int
    values: list[float] = field(default_factory=list)
    stem_ids: list[str] = field(default_factory=list)
    primary: str = "mean"
    extra: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        out = {
            "d_hat": self.d_hat,
            "n": self.n,
            "skipped": self.skipped,
            "trivial": self.trivial,
            "primary": self.primary,
            "stem_ids": self.stem_ids,
            "values": self.values,
        }
        out.update(self.extra)
        return out


class OccupancyEstimator:
    """Mean occupancy; report.primary hooks later ρ (CVaR, ess_sup)."""

    def __init__(self, behavior: Behavior):
        self.behavior = behavior
        self.primary = behavior.config.report.get("primary", "mean")

    def estimate(self, stems: list[Stem]) -> OccupancyResult:
        values: list[float] = []
        stem_ids: list[str] = []
        skipped = 0
        trivial = 0
        for stem in stems:
            if not self.behavior.domain_ok(stem):
                skipped += 1
                continue
            profile = None
            if self.behavior.load_profile_fn is not None:
                profile = self.behavior.load_profile_fn(stem)
                if _trivial_profile(profile):
                    trivial += 1
                    print(
                        f"{{STATUS=skip trivial stem {stem.stem_id}: "
                        f"all kernels share the same follow/finish fingerprint}}",
                        flush=True,
                    )
                    continue
            value = self.behavior.stem_value(stem, profile)
            values.append(value)
            stem_ids.append(stem.stem_id)
        if not values:
            raise RuntimeError(
                f"behavior {self.behavior.name}: occupancy over 0 stems "
                f"(skipped={skipped}, trivial={trivial}, offered={len(stems)})"
            )
        if self.primary != "mean":
            raise RuntimeError(
                f"report.primary={self.primary!r} not implemented; only mean in v1"
            )
        d_hat = sum(values) / len(values)
        return OccupancyResult(
            d_hat=d_hat,
            n=len(values),
            skipped=skipped,
            trivial=trivial,
            values=values,
            stem_ids=stem_ids,
            primary=self.primary,
            extra={"ci95_wald": _wald_ci(d_hat, len(values))},
        )


def _trivial_profile(profile: dict) -> bool:
    """PDF remark: skip stems where every kernel yields the same follow.

    Same *finish* answers are valid ϕ=0 mass (e.g. utilization). Only treat as
    trivial when follow fingerprints are present and identical across kernels.
    """
    fingerprints = []
    for dist in profile.values():
        sample = dist[0] if isinstance(dist, list) else dist
        if "follow_fingerprint" not in sample.meta:
            return False
        fingerprints.append(sample.meta["follow_fingerprint"])
    if len(fingerprints) < 2:
        return False
    return all(f == fingerprints[0] for f in fingerprints)


def _wald_ci(p: float, n: int) -> list[float]:
    if n < 1:
        raise RuntimeError("Wald CI needs n >= 1")
    se = math.sqrt(max(p * (1.0 - p), 0.0) / n)
    return [max(0.0, p - 1.96 * se), min(1.0, p + 1.96 * se)]
