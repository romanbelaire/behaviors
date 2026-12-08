"""Load Behavior by name from configs/behaviors/<name>.yaml + instance module."""
from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

import yaml

from reasoning_cot.behaviors.types import Behavior, BehaviorConfig
from reasoning_cot.io_util import repo_root


def behaviors_config_dir() -> Path:
    return repo_root() / "configs" / "behaviors"


def behavior_yaml_path(name: str) -> Path:
    return behaviors_config_dir() / f"{name}.yaml"


def load_behavior_config(name: str) -> BehaviorConfig:
    path = behavior_yaml_path(name)
    if not path.exists():
        raise RuntimeError(f"missing behavior config: {path}")
    with open(path) as f:
        raw = yaml.safe_load(f)
    if not raw:
        raise RuntimeError(f"empty behavior config: {path}")
    for key in (
        "name",
        "claim",
        "world",
        "kernels",
        "membership",
        "stems",
        "requires",
        "report",
        "module",
    ):
        if key not in raw:
            raise RuntimeError(f"{path}: missing required key {key!r}")
    if raw["name"] != name:
        raise RuntimeError(f"{path}: name={raw['name']!r} != requested {name!r}")
    if raw["world"] not in ("cot", "extinfo"):
        raise RuntimeError(f"{path}: world must be cot|extinfo, got {raw['world']!r}")
    if not raw["kernels"]:
        raise RuntimeError(f"{path}: kernels must be non-empty")
    return BehaviorConfig(
        name=raw["name"],
        claim=raw["claim"],
        world=raw["world"],
        kernels=list(raw["kernels"]),
        membership=dict(raw["membership"]),
        stems=dict(raw["stems"]),
        requires=dict(raw["requires"]),
        probe=raw.get("probe", None),
        report=dict(raw["report"]),
        module=raw["module"],
        raw=raw,
    )


def load_behavior(name: str) -> Behavior:
    cfg = load_behavior_config(name)
    mod = importlib.import_module(cfg.module)
    build = getattr(mod, "build_behavior")
    behavior = build(cfg)
    if behavior.name != name:
        raise RuntimeError(
            f"module {cfg.module}: build_behavior returned name={behavior.name!r}"
        )
    return behavior


def list_behavior_names() -> list[str]:
    root = behaviors_config_dir()
    if not root.exists():
        return []
    return sorted(p.stem for p in root.glob("*.yaml"))


def dump_inventory() -> list[dict[str, Any]]:
    rows = []
    for name in list_behavior_names():
        cfg = load_behavior_config(name)
        rows.append(
            {
                "name": cfg.name,
                "world": cfg.world,
                "claim": cfg.claim,
                "kernel_ids": [k["id"] for k in cfg.kernels],
                "membership": cfg.membership,
                "module": cfg.module,
                "probe": cfg.probe,
            }
        )
    return rows
