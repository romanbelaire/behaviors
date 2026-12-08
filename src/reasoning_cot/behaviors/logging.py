"""Standard metric logging for the behaviors seam (and reusable by new modules).

Job page tags (own lines):
  {STATUS=...}     — phase text
  {PROGRESS=i/N}   — progress bar
  {METRIC=<name>}  — searchable metric name tag (auto-emitted with every metric)

Plottable points (one line):
  step=<int> <metric>=<number> ... module=<m> behavior=<b> ...

Every metric name is auto-tagged so logs are greppable by name without
hand-wiring. Prefer ``ground_truth`` in tag keys / field names, not gold.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO


def _fmt_num(x: float) -> str:
    if x != x:  # NaN
        raise RuntimeError("metric value is NaN")
    if abs(x - int(x)) < 1e-12 and abs(x) < 1e15:
        return str(int(x))
    return f"{x:.6g}"


@dataclass
class MetricLogger:
    """Standard logging interface: status/progress + auto-tagged metrics.

    Construct once per run with stable context tags (module, behavior, …).
    New modules should pass ``module="<their_package>"`` and whatever
    identifiers make metrics searchable (behavior, world, model_key, track).
    """

    module: str
    behavior: str | None = None
    world: str | None = None
    model_key: str | None = None
    track: str | None = None
    extra: dict[str, str] = field(default_factory=dict)
    stream: TextIO | None = None
    metrics_path: Path | None = None

    _seen_metrics: set[str] = field(default_factory=set, init=False, repr=False)
    _metrics_file: TextIO | None = field(default=None, init=False, repr=False)

    def __post_init__(self) -> None:
        if not self.module:
            raise RuntimeError("MetricLogger.module must be non-empty")
        for k in self.extra:
            self._reject_gold_key(k)
        if self.metrics_path is not None:
            self.metrics_path = Path(self.metrics_path)
            self.metrics_path.parent.mkdir(parents=True, exist_ok=True)
            self._metrics_file = open(self.metrics_path, "w", encoding="utf-8")

    def close(self) -> None:
        if self._metrics_file is not None:
            self._metrics_file.close()
            self._metrics_file = None

    def __enter__(self) -> MetricLogger:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def context_tags(self) -> dict[str, str]:
        tags: dict[str, str] = {"module": self.module}
        if self.behavior is not None:
            tags["behavior"] = self.behavior
        if self.world is not None:
            tags["world"] = self.world
        if self.model_key is not None:
            tags["model_key"] = self.model_key
        if self.track is not None:
            tags["track"] = self.track
        for k, v in self.extra.items():
            self._reject_gold_key(k)
            tags[k] = v
        return tags

    def _out(self) -> TextIO:
        import sys

        return self.stream if self.stream is not None else sys.stdout

    def _print(self, line: str) -> None:
        print(line, file=self._out(), flush=True)

    def status(self, text: str) -> None:
        if not text or "{" in text or "}" in text:
            raise RuntimeError(f"STATUS text must be non-empty with no braces, got {text!r}")
        self._print(f"{{STATUS={text}}}")

    def progress(self, i: int, n: int) -> None:
        if n < 1:
            raise RuntimeError(f"PROGRESS N must be >= 1, got {n}")
        if i < 0 or i > n:
            raise RuntimeError(f"PROGRESS i out of range: {i}/{n}")
        self._print(f"{{PROGRESS={i}/{n}}}")

    def tag_metric(self, name: str) -> None:
        """Emit a searchable {METRIC=<name>} tag (idempotent per logger)."""
        self._validate_metric_name(name)
        if name in self._seen_metrics:
            return
        self._seen_metrics.add(name)
        self._print(f"{{METRIC={name}}}")

    def metric(self, name: str, value: float, *, step: int, **more: float) -> None:
        """Log one or more named metrics at ``step``; auto-tags each name."""
        payload = {name: float(value), **{k: float(v) for k, v in more.items()}}
        self.metrics(step=step, **payload)

    def metrics(self, *, step: int, **name_to_value: float) -> None:
        """Emit a dashboard point: step=<i> name=<v> … plus context tags."""
        if not name_to_value:
            raise RuntimeError("metrics() requires at least one name=value")
        if step != int(step) or step < 0:
            raise RuntimeError(f"step must be a non-negative int, got {step!r}")
        step_i = int(step)
        for name in name_to_value:
            self.tag_metric(name)
            if name in ("step", "module", "behavior", "world", "model_key", "track"):
                raise RuntimeError(f"metric name collides with reserved tag {name!r}")
        parts = [f"step={step_i}"]
        for name in sorted(name_to_value):
            parts.append(f"{name}={_fmt_num(float(name_to_value[name]))}")
        ctx = self.context_tags()
        for k in sorted(ctx):
            parts.append(f"{k}={ctx[k]}")
        self._print(" ".join(parts))
        self._write_jsonl(step_i, name_to_value, ctx)

    def summary(self, *, step: int, **name_to_value: float) -> None:
        """Alias for end-of-run aggregate metrics (still a step= point)."""
        self.metrics(step=step, **name_to_value)

    def _write_jsonl(
        self, step: int, metrics: dict[str, float], ctx: dict[str, str]
    ) -> None:
        if self._metrics_file is None:
            return
        row: dict[str, Any] = {"step": step, "metrics": metrics, "tags": ctx}
        self._metrics_file.write(json.dumps(row, ensure_ascii=False) + "\n")
        self._metrics_file.flush()

    @staticmethod
    def _reject_gold_key(name: str) -> None:
        if name == "gold" or name.startswith("gold_") or name.endswith("_gold"):
            raise RuntimeError(
                f"prefer ground_truth wording in metric/tag names, got {name!r}"
            )

    @classmethod
    def _validate_metric_name(cls, name: str) -> None:
        if not name or any(c.isspace() for c in name) or "=" in name or "{" in name:
            raise RuntimeError(f"invalid metric name {name!r}")
        cls._reject_gold_key(name)


def logger_for_behavior(
    behavior_name: str,
    *,
    world: str,
    model_key: str,
    track: str | None = None,
    metrics_path: Path | None = None,
    **extra: str,
) -> MetricLogger:
    """Factory used by behaviors CLIs."""
    return MetricLogger(
        module="behaviors",
        behavior=behavior_name,
        world=world,
        model_key=model_key,
        track=track,
        extra=extra,
        metrics_path=metrics_path,
    )
