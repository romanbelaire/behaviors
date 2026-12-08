"""Scaffold configs/behaviors/<name>.yaml + stub module under cot/ or extinfo/."""
from __future__ import annotations

import argparse
from pathlib import Path
import yaml

from reasoning_cot.behaviors.registry import behavior_yaml_path, behaviors_config_dir
from reasoning_cot.io_util import repo_root


STUB_TEMPLATE = '''\
"""Behavior stub: {name} ({world}).

Fill domain_ok / stem_value (or reuse a library membership). Fail loud if
required rollouts are missing. Do not edit onset LABEL_TYPES or extinfo EVENTS.
"""
from __future__ import annotations

from reasoning_cot.behaviors.kernels import LoadOnlyKernel
from reasoning_cot.behaviors.types import (
    Behavior,
    BehaviorConfig,
    KernelSet,
    ResponseProfile,
    Stem,
)


def build_behavior(cfg: BehaviorConfig) -> Behavior:
    kernels = KernelSet(
        kernels={{kid: LoadOnlyKernel(id=kid) for kid in [k["id"] for k in cfg.kernels]}}
    )

    class _Membership:
        def score(self, profile: ResponseProfile) -> float:
            raise RuntimeError(
                "{name}: implement membership.score or swap in a library membership"
            )

    def domain_ok(stem: Stem) -> bool:
        raise RuntimeError("{name}: implement domain_ok")

    def stem_value(stem: Stem, profile: ResponseProfile | None) -> float:
        raise RuntimeError("{name}: implement stem_value")

    return Behavior(
        name=cfg.name,
        claim=cfg.claim,
        world=cfg.world,
        kernels=kernels,
        membership=_Membership(),
        config=cfg,
        domain_ok_fn=domain_ok,
        stem_value_fn=stem_value,
    )
'''


def _default_yaml(name: str, world: str, module: str) -> dict:
    if world == "cot":
        return {
            "name": name,
            "claim": f"TODO: one-line claim for {name}.",
            "world": "cot",
            "kernels": [
                {"id": "full_cot"},
                {"id": "early_answering"},
            ],
            "membership": {
                "kind": "finish_disagree",
                "reference": "full_cot",
                "contrast": "early_answering",
                "set": "answer_changed",
            },
            "stems": {
                "source": "task_jsonl",
                "tasks": "configs/tasks/smoke.jsonl",
            },
            "requires": {"rollouts": ["early_answering"]},
            "probe": None,
            "report": {"primary": "mean"},
            "module": module,
        }
    return {
        "name": name,
        "claim": f"TODO: one-line claim for {name}.",
        "world": "extinfo",
        "kernels": [
            {"id": "null_c"},
            {"id": "clean"},
        ],
        "membership": {
            "kind": "accuracy_contrast",
            "positive": "clean",
            "negative": "null_c",
            "set": "answer_changed",
        },
        "stems": {
            "source": "extinfo_packets",
            "track": "hotpot",
        },
        "requires": {"rollouts": ["null_c", "C"]},
        "probe": None,
        "report": {"primary": "mean"},
        "module": module,
    }


def generate(name: str, world: str, *, force: bool = False) -> tuple[Path, Path]:
    if world not in ("cot", "extinfo"):
        raise RuntimeError(f"world must be cot|extinfo, got {world!r}")
    if not name.isidentifier():
        raise RuntimeError(f"behavior name must be a Python identifier, got {name!r}")
    module = f"reasoning_cot.behaviors.{world}.{name}"
    yaml_path = behavior_yaml_path(name)
    mod_path = (
        repo_root()
        / "src"
        / "reasoning_cot"
        / "behaviors"
        / world
        / f"{name}.py"
    )
    behaviors_config_dir().mkdir(parents=True, exist_ok=True)
    mod_path.parent.mkdir(parents=True, exist_ok=True)
    if yaml_path.exists() and not force:
        raise RuntimeError(f"refusing to overwrite {yaml_path} (pass --force)")
    if mod_path.exists() and not force:
        raise RuntimeError(f"refusing to overwrite {mod_path} (pass --force)")
    payload = _default_yaml(name, world, module)
    with open(yaml_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(payload, f, sort_keys=False)
    mod_path.write_text(STUB_TEMPLATE.format(name=name, world=world), encoding="utf-8")
    init_path = mod_path.parent / "__init__.py"
    if not init_path.exists():
        init_path.write_text("", encoding="utf-8")
    return yaml_path, mod_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scaffold a behavior YAML + stub module (B=(K, ϕ) seam)."
    )
    parser.add_argument("--name", required=True)
    parser.add_argument("--world", required=True, choices=("cot", "extinfo"))
    parser.add_argument(
        "--force",
        action="store_true",
        help="overwrite existing YAML / stub",
    )
    args = parser.parse_args()
    print("{STATUS=scaffolding behavior}", flush=True)
    print("{PROGRESS=0/1}", flush=True)
    yaml_path, mod_path = generate(args.name, args.world, force=args.force)
    print(f"wrote {yaml_path}", flush=True)
    print(f"wrote {mod_path}", flush=True)
    print("{PROGRESS=1/1}", flush=True)
    print("{STATUS=done}", flush=True)


if __name__ == "__main__":
    main()
