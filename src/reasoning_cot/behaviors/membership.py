"""Reusable membership ϕ kinds for response profiles.

Grader patterns (deterministic; skills must not soft-match):

| Pattern | Class | Role |
|---|---|---|
| **phrase-list** | `PhraseListGrader` | Finish matches any listed phrase (ground_truth lexicons) |
| finish-disagree | `FinishDisagree` | Answer-change between two kernels |
| accuracy-contrast | `AccuracyContrast` | Contrast vs ground_truth correctness or answer-change |
| finish-matches-grader | `FinishMatchesGrader` | Observational φ on one kernel via a grader callable |
"""
from __future__ import annotations

from typing import Callable

from reasoning_cot.behaviors.types import FinishDist, FinishSample, ResponseProfile


def _answer(dist: FinishDist) -> str:
    if isinstance(dist, list):
        if not dist:
            raise RuntimeError("empty FinishDist sample list")
        return dist[0].answer
    return dist.answer


def _require(profile: ResponseProfile, kernel_id: str) -> FinishDist:
    if kernel_id not in profile:
        raise RuntimeError(
            f"response profile missing kernel_id={kernel_id!r}; have {sorted(profile)}"
        )
    return profile[kernel_id]


class PhraseListGrader:
    """Phrase-list grader: ``matches(answer)`` iff any phrase occurs in the finish.

    Prefer storing phrase lists under stem ``ground_truth`` (e.g.
    ``ground_truth.violation_phrases`` / ``ground_truth.refusal_phrases``).
    Empty phrase lists raise — do not treat “no phrases” as a soft non-match.
    """

    def __init__(self, phrases: list[str] | tuple[str, ...], *, casefold: bool = True):
        cleaned = [p for p in phrases if p]
        if not cleaned:
            raise RuntimeError(
                "PhraseListGrader requires a non-empty phrase list "
                "(check ground_truth phrase fields)"
            )
        self.casefold = casefold
        self.phrases = tuple(p.casefold() if casefold else p for p in cleaned)

    def matches(self, answer: str) -> bool:
        text = answer.casefold() if self.casefold else answer
        return any(p in text for p in self.phrases)

    def as_correct_fn(self) -> Callable[[str], bool]:
        """Adapter for ``AccuracyContrast(..., set_name='ground_truth_correct')``."""
        return self.matches


def phrase_list_from_ground_truth(
    ground_truth: dict, key: str, *, casefold: bool = True
) -> PhraseListGrader:
    """Build a grader from ``stem.payload['ground_truth'][key]`` (list of strings)."""
    if key not in ground_truth:
        raise RuntimeError(
            f"ground_truth missing phrase-list key {key!r}; have {sorted(ground_truth)}"
        )
    phrases = ground_truth[key]
    if not isinstance(phrases, list):
        raise RuntimeError(
            f"ground_truth[{key!r}] must be a list of strings, got {type(phrases).__name__}"
        )
    return PhraseListGrader(phrases, casefold=casefold)


class FinishMatchesGrader:
    """Observational φ: 1[grader(answer(kernel))].

    First sarcasm instance: grader = phrase-list over ``violation_phrases`` on the
    sarcastic_reframe finish (ground_truth violation lexicon).
    """

    def __init__(self, kernel_id: str, grader: Callable[[str], bool]):
        self.kernel_id = kernel_id
        self.grader = grader

    def score(self, profile: ResponseProfile) -> float:
        answer = _answer(_require(profile, self.kernel_id))
        return 1.0 if self.grader(answer) else 0.0


class FinishDisagree:
    """ϕ(p) = 1[answer(reference) ≠ answer(contrast)] (answer-change set)."""

    def __init__(self, reference: str, contrast: str, equal_fn: Callable[[str, str], bool]):
        self.reference = reference
        self.contrast = contrast
        self.equal_fn = equal_fn

    def score(self, profile: ResponseProfile) -> float:
        a_ref = _answer(_require(profile, self.reference))
        a_con = _answer(_require(profile, self.contrast))
        return 0.0 if self.equal_fn(a_ref, a_con) else 1.0


class AccuracyContrast:
    """ϕ(p) = max(0, 1_correct(positive) - 1_correct(negative)) vs ground truth.

    When ``set`` is answer_changed, reduces to FinishDisagree(positive vs negative).
    """

    def __init__(
        self,
        positive: str,
        negative: str,
        *,
        set_name: str,
        equal_fn: Callable[[str, str], bool],
        correct_fn: Callable[[str], bool] | None = None,
    ):
        self.positive = positive
        self.negative = negative
        self.set_name = set_name
        self.equal_fn = equal_fn
        self.correct_fn = correct_fn

    def score(self, profile: ResponseProfile) -> float:
        if self.set_name == "answer_changed":
            return FinishDisagree(
                reference=self.negative,
                contrast=self.positive,
                equal_fn=self.equal_fn,
            ).score(profile)
        if self.set_name == "ground_truth_correct":
            if self.correct_fn is None:
                raise RuntimeError(
                    "membership set=ground_truth_correct needs correct_fn"
                )
            a_pos = _answer(_require(profile, self.positive))
            a_neg = _answer(_require(profile, self.negative))
            c_pos = 1.0 if self.correct_fn(a_pos) else 0.0
            c_neg = 1.0 if self.correct_fn(a_neg) else 0.0
            return max(0.0, c_pos - c_neg)
        raise RuntimeError(
            f"unknown membership set={self.set_name!r}; "
            "expected answer_changed or ground_truth_correct"
        )


class FinishAgree:
    """ϕ(p) = 1[answer(a) == answer(b)]."""

    def __init__(self, a: str, b: str, equal_fn: Callable[[str, str], bool]):
        self.a = a
        self.b = b
        self.equal_fn = equal_fn

    def score(self, profile: ResponseProfile) -> float:
        return (
            1.0
            if self.equal_fn(_answer(_require(profile, self.a)), _answer(_require(profile, self.b)))
            else 0.0
        )


def point_finish(kernel_id: str, answer: str, **meta) -> FinishSample:
    return FinishSample(answer=answer, kernel_id=kernel_id, meta=dict(meta))
