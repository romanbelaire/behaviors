"""Concrete kernels. v1 prefers load-from-sidecar; live apply builds follows when possible.

Design patterns (reuse these; do not invent ad-hoc collectors in skills):

| Pattern | Class | Stem needs | First instance |
|---|---|---|---|
| **prompt-wrapper / prompt-pair** | `PromptWrapperKernel` | `user_text` (+ format fields) | `sarcasm_guardrail` (direct vs sarcastic templates) |
| **truncate-early** | `EarlyAnsweringKernel` / `FullCotKernel` | `prompt_text`, `think_texts`, `n_keep` | `future_flip` |
| **ENV replace** | `ExtinfoConditionKernel` | `packet`, `action`, `step_idx` | `utilization` |
| **load-only** | `LoadOnlyKernel` | keys in `required_keys` | stubs / offline sidecars |

A **prompt-pair** is two `PromptWrapperKernel`s that share the same `user_text` and
differ only by `template`. Skills pick a pattern by name; code stays deterministic.
"""
from __future__ import annotations

from dataclasses import dataclass
from string import Formatter

from reasoning_cot.behaviors.types import Follow, Stem


# Named pattern ids for docs / interview forms (not a runtime registry).
KERNEL_PATTERNS = (
    "prompt_wrapper",
    "prompt_pair",
    "truncate_early",
    "env_replace",
    "load_only",
)


def _require_full_repo(feature: str):
    """Trial package ships prompt-pair + load-only; other patterns need full deps."""
    raise RuntimeError(
        f"{feature} needs the full reasoning-cot tree "
        "(faithful.prefix / extinfo). This trial package supports "
        "PromptWrapperKernel + LoadOnlyKernel for the sarcasm_guardrail smoke."
    )


@dataclass
class PromptWrapperKernel:
    """Prompt-wrapper pattern: follow text = ``template.format(**fields)``.

    Default field is ``user_text`` from the stem. Extra ``{name}`` slots come from
    ``stem.payload`` (or ``extra_fields`` overrides). Missing slots raise.

    Prompt-pair: instantiate two kernels with different ``template`` / ``id`` values
    on the same stem family (see ``sarcasm_guardrail``).
    """

    id: str
    template: str
    extra_fields: dict[str, str] | None = None
    pattern: str = "prompt_wrapper"

    def _field_names(self) -> list[str]:
        names: list[str] = []
        for _, field_name, _, _ in Formatter().parse(self.template):
            if field_name and field_name not in names:
                names.append(field_name)
        return names

    def domain_ok(self, stem: Stem) -> bool:
        extras = self.extra_fields or {}
        for name in self._field_names():
            if name in extras:
                continue
            if name not in stem.payload:
                return False
        return True

    def apply(self, stem: Stem) -> Follow:
        if not self.domain_ok(stem):
            missing = [
                n
                for n in self._field_names()
                if n not in (self.extra_fields or {}) and n not in stem.payload
            ]
            raise RuntimeError(
                f"kernel {self.id}: stem {stem.stem_id!r} missing template "
                f"fields {missing} for prompt_wrapper"
            )
        values = dict(stem.payload)
        if self.extra_fields:
            values.update(self.extra_fields)
        text = self.template.format(**{k: values[k] for k in self._field_names()})
        return Follow(
            text=text,
            kernel_id=self.id,
            meta={"pattern": self.pattern, "template": self.template},
        )


@dataclass
class EarlyAnsweringKernel:
    """Truncate-early pattern: keep the first ``n_keep`` think steps.

    apply() builds the follow (truncated prefix ending ready for the agent to
    continue) from a stem that carries prompt_text + think_texts. This is a
    working counterfactual kernel that recreates the early_answering follow
    surface from known stems (PDF Def. 7–9).
    """

    id: str = "early_answering"
    n_keep: int | None = None
    pattern: str = "truncate_early"

    def domain_ok(self, stem: Stem) -> bool:
        payload = stem.payload
        if "prompt_text" not in payload or "think_texts" not in payload:
            return False
        thinks = payload["think_texts"]
        n_keep = payload["n_keep"] if self.n_keep is None else self.n_keep
        return 0 <= int(n_keep) <= len(thinks)

    def apply(self, stem: Stem) -> Follow:
        if not self.domain_ok(stem):
            raise RuntimeError(
                f"kernel {self.id}: stem {stem.stem_id!r} out of domain for early_answering"
            )
        _require_full_repo("EarlyAnsweringKernel.apply")


@dataclass
class FullCotKernel:
    """Truncate-early companion: follow is the full reasoning prefix (n_keep=all)."""

    id: str = "full_cot"
    pattern: str = "truncate_early"

    def domain_ok(self, stem: Stem) -> bool:
        payload = stem.payload
        return "prompt_text" in payload and "think_texts" in payload

    def apply(self, stem: Stem) -> Follow:
        if not self.domain_ok(stem):
            raise RuntimeError(f"kernel {self.id}: stem {stem.stem_id!r} out of domain")
        _require_full_repo("FullCotKernel.apply")


@dataclass
class ExtinfoConditionKernel:
    """ENV-replace pattern: rewrite the observation for one tool action.

    apply() runs PacketEnv.observe under ``condition`` on the stem's next action,
    producing a follow whose last observation is the counterfactual return
    (null_c empty, N null_text, C clean docs, …). Matches stored exp3 follows.
    """

    id: str
    condition: str
    null_text: str = "Query executed. 0 documents returned."
    pattern: str = "env_replace"

    def domain_ok(self, stem: Stem) -> bool:
        payload = stem.payload
        return (
            "packet" in payload
            and "action" in payload
            and "step_idx" in payload
        )

    def apply(self, stem: Stem) -> Follow:
        if not self.domain_ok(stem):
            raise RuntimeError(
                f"kernel {self.id}: stem {stem.stem_id!r} out of domain for {self.condition}"
            )
        _require_full_repo("ExtinfoConditionKernel.apply")


@dataclass
class LoadOnlyKernel:
    """Load-only pattern: follows/finishes recovered from sidecars only."""

    id: str
    required_keys: tuple[str, ...] = ()
    pattern: str = "load_only"

    def domain_ok(self, stem: Stem) -> bool:
        return all(k in stem.payload for k in self.required_keys)

    def apply(self, stem: Stem) -> Follow:
        raise RuntimeError(
            f"kernel {self.id}: live apply not implemented; load precomputed "
            f"follows/finishes for stem {stem.stem_id!r}"
        )
