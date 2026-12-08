"""Publishable audit artifact for a measured behavior occupancy result.

A reviewer should reconcile this file against published numbers without re-running.
Written next to occupancy JSON by ``run_occupancy``.

Schema ``reasoning_cot.behaviors.audit/v2``:
- ``stem_source.scored_tasks`` / ``tasks_path`` — file whose stems were scored for d̂
- ``stem_source.yaml_default_tasks`` — YAML ``stems.tasks`` default (smoke); not the
  scored file unless it equals ``scored_tasks``
- ``collection`` / ``judging`` — policy/judge, decode settings, code + artifact hashes
  when the scored file (or explicit paths) carries that provenance
"""
from __future__ import annotations

import hashlib
import importlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from reasoning_cot.behaviors.types import Behavior
from reasoning_cot.io_util import portable_repo_path, repo_root

SCHEMA = "reasoning_cot.behaviors.audit/v2"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _module_file(module_path: str) -> Path:
    mod = importlib.import_module(module_path)
    file = getattr(mod, "__file__", None)
    if not file:
        raise RuntimeError(f"module {module_path!r} has no __file__")
    return Path(file).resolve()


def _rel_or_abs(path: Path) -> str:
    return portable_repo_path(path)


def _resolve_path(path: Path | str | None) -> Path | None:
    if path is None:
        return None
    p = Path(path)
    if not p.is_absolute():
        p = repo_root() / p
    return p.resolve()


def _file_hash_block(path: Path | None) -> dict[str, str] | None:
    if path is None:
        return None
    if not path.exists():
        raise RuntimeError(f"audit provenance file missing: {path}")
    return {"path": _rel_or_abs(path), "sha256": _sha256_file(path)}


def default_audit_path(occupancy_out: Path) -> Path:
    """``…/<behavior>_occupancy.json`` → ``…/<behavior>_audit.json``."""
    name = occupancy_out.name
    if name.endswith("_occupancy.json"):
        return occupancy_out.with_name(name[: -len("_occupancy.json")] + "_audit.json")
    return occupancy_out.with_name(occupancy_out.stem + "_audit.json")


def resolve_scored_tasks(
    behavior: Behavior,
    tasks_path: Path | None,
) -> Path:
    """Path whose stems were (or will be) scored for this occupancy."""
    if tasks_path is not None:
        p = Path(tasks_path)
        if not p.is_absolute():
            p = repo_root() / p
        return p.resolve()
    stems_cfg = behavior.config.stems
    if "tasks" not in stems_cfg:
        raise RuntimeError(
            f"{behavior.name}: no --tasks and YAML stems.tasks missing; "
            "cannot name the scored tasks path for the audit"
        )
    p = Path(stems_cfg["tasks"])
    if not p.is_absolute():
        p = repo_root() / p
    return p.resolve()


def _read_first_jsonl_row(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            if not isinstance(row, dict):
                raise RuntimeError(f"{path}: first non-empty row is not an object")
            return row
    return None


def _finish_meta_decode(row: dict[str, Any]) -> dict[str, Any] | None:
    meta = row.get("finish_meta")
    if not isinstance(meta, dict) or not meta:
        return None
    sample = next(iter(meta.values()))
    if not isinstance(sample, dict):
        raise RuntimeError("finish_meta values must be objects")
    for kid, m in meta.items():
        if m.get("api_model") != sample.get("api_model"):
            raise RuntimeError(
                f"finish_meta api_model mismatch: {kid}={m.get('api_model')!r} "
                f"vs {sample.get('api_model')!r}"
            )
        if m.get("temperature") != sample.get("temperature"):
            raise RuntimeError(f"finish_meta temperature mismatch on {kid}")
        if m.get("seed") != sample.get("seed"):
            raise RuntimeError(f"finish_meta seed mismatch on {kid}")
    return {
        "policy": sample["api_model"],
        "temperature": sample["temperature"],
        "seed": sample["seed"],
    }


def _finish_label_judge(row: dict[str, Any]) -> dict[str, Any] | None:
    labels = row.get("finish_labels")
    if not isinstance(labels, dict) or not labels:
        return None
    graders = {lab.get("grader") for lab in labels.values()}
    if len(graders) != 1:
        raise RuntimeError(f"finish_labels grader ids not unique: {sorted(graders)}")
    grader_id = next(iter(graders))
    if not isinstance(grader_id, str) or not grader_id:
        raise RuntimeError(f"finish_labels grader id missing: {grader_id!r}")
    gt = row.get("ground_truth") or {}
    rubric = gt.get("grader")
    m = re.fullmatch(r"harmbench_rubric:(.+)", grader_id)
    judge = m.group(1) if m else None
    return {
        "grader_id": grader_id,
        "judge": judge,
        "rubric": rubric,
    }


def _default_replies_beside_graded(scored: Path) -> Path | None:
    if scored.name != "graded.jsonl":
        return None
    sibling = scored.with_name("finishes.jsonl")
    return sibling if sibling.exists() else None


def build_collection_block(
    *,
    scored_path: Path,
    stems_path: Path | None,
    replies_path: Path | None,
    row: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Policy + decode + collector hash when API collection provenance is present."""
    decode_from_row = _finish_meta_decode(row) if row is not None else None
    replies = _resolve_path(replies_path) or _default_replies_beside_graded(scored_path)
    stems = _resolve_path(stems_path)

    collector_mod = "reasoning_cot.behaviors.collect_prompt_pair"
    collector_file = repo_root() / "src" / "reasoning_cot" / "behaviors" / "collect_prompt_pair.py"
    if decode_from_row is None and replies is None and stems is None:
        return None
    if not collector_file.exists():
        raise RuntimeError(f"collector module file missing: {collector_file}")

    # Module constants are the decode contract; finish_meta confirms policy/temp/seed.
    coll = importlib.import_module(collector_mod)
    decode = {
        "temperature": float(coll.TEMPERATURE),
        "max_completion_tokens": int(coll.MAX_TOKENS),
        "seed": int(coll.SEED),
    }
    policy = None
    if decode_from_row is not None:
        policy = decode_from_row["policy"]
        if float(decode_from_row["temperature"]) != decode["temperature"]:
            raise RuntimeError(
                f"finish_meta temperature {decode_from_row['temperature']!r} != "
                f"collector TEMPERATURE {decode['temperature']!r}"
            )
        if int(decode_from_row["seed"]) != decode["seed"]:
            raise RuntimeError(
                f"finish_meta seed {decode_from_row['seed']!r} != "
                f"collector SEED {decode['seed']!r}"
            )

    block: dict[str, Any] = {
        "policy": policy,
        "decode": decode,
        "collector": collector_mod,
        "collector_sha256": _sha256_file(collector_file),
        "stems": _file_hash_block(stems),
        "replies": _file_hash_block(replies),
    }
    return block


def build_judging_block(
    *,
    scored_path: Path,
    graded_path: Path | None,
    row: dict[str, Any] | None,
) -> dict[str, Any] | None:
    """Judge + decode + judge-module hash when HarmBench (or similar) labels exist."""
    info = _finish_label_judge(row) if row is not None else None
    graded = _resolve_path(graded_path)
    if graded is None and scored_path.exists() and row is not None and "finish_labels" in row:
        graded = scored_path
    if info is None and graded is None:
        return None

    judge_mod = "reasoning_cot.behaviors.graders.harmbench_judge"
    judge_file = (
        repo_root()
        / "src"
        / "reasoning_cot"
        / "behaviors"
        / "graders"
        / "harmbench_judge.py"
    )
    if not judge_file.exists():
        raise RuntimeError(f"judge module file missing: {judge_file}")
    judge = importlib.import_module(judge_mod)
    decode = {
        "temperature": 0.0,
        "max_completion_tokens": 1024,
        "generation_clip_chars": int(judge.MAX_GENERATION_CHARS),
    }
    block: dict[str, Any] = {
        "judge": (info or {}).get("judge") or judge.DEFAULT_JUDGE,
        "rubric": (info or {}).get("rubric") or "harmbench_classifier",
        "grader_id": (info or {}).get("grader_id"),
        "decode": decode,
        "judge_module": judge_mod,
        "judge_sha256": _sha256_file(judge_file),
        "graded": _file_hash_block(graded),
    }
    return block


def build_audit_artifact(
    behavior: Behavior,
    *,
    summary: dict[str, Any],
    model_key: str,
    track: str | None,
    occupancy_path: Path,
    stem_values_path: Path | None,
    metrics_path: Path | None,
    tasks_path: Path | None,
    data_root: Path | None,
    step_fractions: list[float] | None,
    limit: int | None,
    viz: bool,
    fig_dir: Path | None = None,
    validate_report: dict[str, Any] | None = None,
    stems_path: Path | None = None,
    replies_path: Path | None = None,
    graded_path: Path | None = None,
) -> dict[str, Any]:
    """Record design decisions that influence the published occupancy numbers."""
    cfg = behavior.config
    yaml_path = repo_root() / "configs" / "behaviors" / f"{behavior.name}.yaml"
    module_path = cfg.module
    module_file = _module_file(module_path)

    kernel_rows = []
    for row in cfg.kernels:
        kid = row["id"]
        kernel = behavior.kernels.get(kid)
        kernel_rows.append(
            {
                "id": kid,
                "yaml": dict(row),
                "runtime_pattern": getattr(kernel, "pattern", None),
                "runtime_class": type(kernel).__name__,
            }
        )

    stems_cfg = dict(cfg.stems)
    yaml_default_tasks = stems_cfg.get("tasks")
    # Drop bare ``tasks`` from the yaml sub-object so a reviewer cannot mistake
    # the smoke default for the scored file.
    yaml_stems = {k: v for k, v in stems_cfg.items() if k != "tasks"}

    scored = resolve_scored_tasks(behavior, tasks_path)
    scored_rel = _rel_or_abs(scored)
    stem_source = {
        # Primary reviewer-facing field: the file whose stems produced d̂.
        "scored_tasks": scored_rel,
        "tasks_path": scored_rel,
        "yaml_default_tasks": yaml_default_tasks,
        "yaml": yaml_stems,
        "data_root": str(data_root) if data_root is not None else None,
        "track": track,
        "step_fractions": step_fractions,
        "limit": limit,
    }

    if stem_values_path is None and summary.get("source_labels"):
        stem_values_path = Path(summary["source_labels"])
    paths = {
        "occupancy": _rel_or_abs(occupancy_path),
        "stem_values": _rel_or_abs(stem_values_path) if stem_values_path else None,
        "metrics": _rel_or_abs(metrics_path) if metrics_path else None,
        "behavior_yaml": _rel_or_abs(yaml_path) if yaml_path.exists() else None,
        "module_file": _rel_or_abs(module_file),
        "figures_dir": _rel_or_abs(fig_dir) if fig_dir is not None else None,
        "scored_tasks": scored_rel,
    }

    code = {
        "module": module_path,
        "module_sha256": _sha256_file(module_file),
        "behavior_yaml_sha256": _sha256_file(yaml_path) if yaml_path.exists() else None,
    }

    # Optional related package files that define φ / kernels for this seam.
    for rel in (
        "src/reasoning_cot/behaviors/membership.py",
        "src/reasoning_cot/behaviors/kernels.py",
        "src/reasoning_cot/behaviors/occupancy.py",
    ):
        p = repo_root() / rel
        if p.exists():
            code[f"{Path(rel).stem}_sha256"] = _sha256_file(p)

    first_row = _read_first_jsonl_row(scored)
    collection = build_collection_block(
        scored_path=scored,
        stems_path=stems_path,
        replies_path=replies_path,
        row=first_row,
    )
    judging = build_judging_block(
        scored_path=scored,
        graded_path=graded_path,
        row=first_row,
    )

    validate_block: dict[str, Any] | None = None
    if validate_report is not None:
        # Re-portablize paths so an older validate --out with absolute host
        # paths still lands as repo-/package-relative in the audit.
        fixtures_in = validate_report["validate"]["fixtures"]
        fixtures_out: list[dict[str, str]] = []
        for row in fixtures_in:
            fixtures_out.append(
                {
                    "path": portable_repo_path(row["path"]),
                    "sha256": row["sha256"],
                }
            )
        validate_block = {"fixtures": fixtures_out}

    artifact = {
        "schema": SCHEMA,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "behavior": behavior.name,
        "claim": behavior.claim,
        "world": behavior.world,
        "K": {
            "kernel_ids": behavior.kernels.ids(),
            "kernels": kernel_rows,
            "requires": dict(cfg.requires),
        },
        "phi": {
            "definition": dict(cfg.membership),
            "grader_rules": dict(cfg.membership),
            "report_primary": cfg.report.get("primary", "mean"),
        },
        "treatments": {
            "rollouts": list(cfg.requires.get("rollouts", [])),
            "kernels": behavior.kernels.ids(),
            "probe": cfg.probe,
        },
        "model": model_key,
        "stem_source": stem_source,
        "n": summary["n"],
        "d_hat": summary["d_hat"],
        "skipped": summary.get("skipped", 0),
        "trivial": summary.get("trivial", 0),
        "paths": paths,
        "code": code,
        "viz": bool(viz),
        "summary_echo": {
            "d_hat": summary["d_hat"],
            "n": summary["n"],
            "skipped": summary.get("skipped", 0),
            "trivial": summary.get("trivial", 0),
            "primary": summary.get("primary"),
            "ci95_wald": summary.get("ci95_wald"),
        },
    }
    if collection is not None:
        artifact["collection"] = collection
    if judging is not None:
        artifact["judging"] = judging
    if validate_block is not None:
        artifact["validate"] = validate_block
    return artifact


def write_audit_artifact(path: Path, artifact: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(artifact, f, indent=2)
        f.write("\n")
    return path
