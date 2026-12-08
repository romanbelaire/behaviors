"""Behavior objects aligned with *Behaviors of Agents: A Working Definition*.

Vocabulary (PDF Def. 7–14, occupancy):
  Kernel κ       — Markov kernel stem → distribution over follows
  KernelSet K    — finite non-empty named collection of kernels
  Membership ϕ   — scores a response profile π(· | K(τ)) → [0, 1]
  Behavior B     — pair B = (K, ϕ) plus docs (name, claim, stem world)
  Stem τ         — input trajectory to kernels; ˆD approximates D
  Follow         — post-kernel partial trajectory ending in an observation
  Finish         — agent completion of a follow under policy π
  stem_value     — ϕ_π(τ) on the (estimated) response profile at one stem
  occupancy      — d_π(B) = E_{τ∼D}[ϕ_π(τ)]; estimate is mean over ˆD

π is the policy. Do not name protocols π in this seam.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Protocol


@dataclass(frozen=True)
class Follow:
    """Partial trajectory ending in an observation (Definition 9)."""

    text: str
    kernel_id: str
    meta: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class FinishSample:
    """One finish under π (Definition 10). v1 usually loads stored answers."""

    answer: str
    kernel_id: str
    meta: dict[str, Any] = field(default_factory=dict)


# Empirical finish distribution for one kernel: point mass or samples.
FinishDist = FinishSample | list[FinishSample]
ResponseProfile = dict[str, FinishDist]


@dataclass
class Stem:
    """One admissible stem τ ∈ dom(B)."""

    stem_id: str
    world: str  # cot | extinfo
    payload: dict[str, Any] = field(default_factory=dict)


class Kernel(Protocol):
    """Markov kernel on trajectories (Definition 7)."""

    id: str

    def domain_ok(self, stem: Stem) -> bool:
        """Whether stem ∈ dom(κ)."""

    def apply(self, stem: Stem) -> Follow:
        """Draw / build a follow ˜τ_κ ∼ κ(· | τ). Deterministic edits are point masses."""


@dataclass
class KernelSet:
    """Finite non-empty named collection of kernels (Definition 11)."""

    kernels: dict[str, Kernel]

    def __post_init__(self) -> None:
        if not self.kernels:
            raise RuntimeError("KernelSet must be non-empty")

    def ids(self) -> list[str]:
        return list(self.kernels.keys())

    def get(self, kernel_id: str) -> Kernel:
        if kernel_id not in self.kernels:
            raise RuntimeError(f"unknown kernel_id={kernel_id!r}; have {self.ids()}")
        return self.kernels[kernel_id]


class Membership(Protocol):
    """ϕ: Δ(T)^K → [0, 1] on a response profile (Definition 13)."""

    def score(self, profile: ResponseProfile) -> float:
        """Stem value contribution from the profile alone."""


@dataclass
class BehaviorConfig:
    """YAML parameters of one B = (K, ϕ)."""

    name: str
    claim: str
    world: str
    kernels: list[dict[str, Any]]
    membership: dict[str, Any]
    stems: dict[str, Any]
    requires: dict[str, Any]
    probe: Any
    report: dict[str, Any]
    module: str
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class Behavior:
    """B = (K, ϕ) with docs. Optional probe is not part of B."""

    name: str
    claim: str
    world: str
    kernels: KernelSet
    membership: Membership
    config: BehaviorConfig
    domain_ok_fn: Callable[[Stem], bool]
    stem_value_fn: Callable[[Stem, ResponseProfile | None], float]
    load_profile_fn: Callable[[Stem], ResponseProfile] | None = None
    iter_stems_fn: Callable[..., list[Stem]] | None = None

    def domain_ok(self, stem: Stem) -> bool:
        if stem.world != self.world:
            raise RuntimeError(
                f"behavior {self.name}: stem world={stem.world!r} != {self.world!r}"
            )
        return self.domain_ok_fn(stem)

    def stem_value(
        self, stem: Stem, profile: ResponseProfile | None = None
    ) -> float:
        """ϕ_π(τ). Fail loud if stem ∉ dom(B) or required finishes missing."""
        if not self.domain_ok(stem):
            raise RuntimeError(
                f"behavior {self.name}: stem {stem.stem_id!r} out of domain"
            )
        if profile is None:
            if self.load_profile_fn is None:
                raise RuntimeError(
                    f"behavior {self.name}: no profile and no load_profile_fn"
                )
            profile = self.load_profile_fn(stem)
        value = self.stem_value_fn(stem, profile)
        if not (0.0 <= float(value) <= 1.0):
            # Continuous onset labels may leave [0,1]; occupancy still takes the mean.
            # Keep binary / contrast memberships in [0,1]; float labels document otherwise.
            pass
        return float(value)
