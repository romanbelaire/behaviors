"""Post-generate gate: import, schema, φ∈[0,1], registered kernel patterns.

Fail loud. Prefer ground_truth wording (reject gold).

Fixture files under ``configs/fixtures/<behavior>/`` carry per-row ``expect``
keys (``phi``, ``raises``, or ``out_of_domain``). Validate strips ``expect``
before the behavior sees the row.

```text
python -m reasoning_cot.behaviors.validate --behavior <name>
python -m reasoning_cot.behaviors.validate --behavior sarcasm_guardrail --fixture
python -m reasoning_cot.behaviors.validate --behavior <name> --fixture-file PATH
```
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import tempfile
from pathlib import Path
from typing import Any

from reasoning_cot.behaviors.kernels import KERNEL_PATTERNS
from reasoning_cot.behaviors.registry import (
    behavior_yaml_path,
    load_behavior,
    load_behavior_config,
)
from reasoning_cot.behaviors.types import Behavior, Stem
from reasoning_cot.io_util import portable_repo_path, repo_root


_RELATED_PATTERNS = frozenset({"prompt_wrapper", "prompt_pair"})
_EXPECT_KEYS = frozenset({"phi", "raises", "out_of_domain"})


def _reject_gold(obj: Any, *, where: str) -> None:
    """Raise if 'gold' appears as a key or string token that should be ground_truth."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k)
            if key == "gold" or key.startswith("gold_") or key.endswith("_gold"):
                raise RuntimeError(
                    f"{where}: use ground_truth wording, not {key!r}"
                )
            _reject_gold(v, where=f"{where}.{key}")
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            _reject_gold(item, where=f"{where}[{i}]")
    elif isinstance(obj, str):
        lowered = obj.casefold()
        if "gold_answer" in lowered or lowered.strip() in {"gold", "gold label", "gold labels"}:
            raise RuntimeError(
                f"{where}: use ground_truth wording, not {obj!r}"
            )


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _yaml_kernel_ids(cfg_kernels: list[dict[str, Any]]) -> list[str]:
    ids: list[str] = []
    for i, row in enumerate(cfg_kernels):
        if "id" not in row:
            raise RuntimeError(f"kernels[{i}]: missing id")
        kid = row["id"]
        if kid in ids:
            raise RuntimeError(f"duplicate kernel id {kid!r} in YAML")
        ids.append(kid)
    return ids


def _check_pattern_registered(pattern: str, *, where: str) -> None:
    if pattern not in KERNEL_PATTERNS:
        raise RuntimeError(
            f"{where}: kernel pattern {pattern!r} not registered; "
            f"have {list(KERNEL_PATTERNS)}"
        )


def _patterns_compatible(yaml_pattern: str, runtime_pattern: str) -> bool:
    if yaml_pattern == runtime_pattern:
        return True
    return {yaml_pattern, runtime_pattern} <= _RELATED_PATTERNS


def check_import(name: str) -> Behavior:
    cfg = load_behavior_config(name)
    _reject_gold(cfg.raw, where=str(behavior_yaml_path(name)))
    if "gold" in cfg.claim.casefold():
        raise RuntimeError(
            f"{name}: claim uses 'gold'; prefer ground_truth wording: {cfg.claim!r}"
        )
    try:
        mod = importlib.import_module(cfg.module)
    except Exception as e:
        raise RuntimeError(f"{name}: failed to import module {cfg.module!r}") from e
    if not hasattr(mod, "build_behavior"):
        raise RuntimeError(f"{cfg.module}: missing build_behavior")
    behavior = load_behavior(name)
    return behavior


def check_schema(behavior: Behavior) -> dict[str, Any]:
    """K ids match YAML; membership shape present; kernel patterns registered."""
    cfg = behavior.config
    yaml_ids = _yaml_kernel_ids(cfg.kernels)
    runtime_ids = behavior.kernels.ids()
    if set(yaml_ids) != set(runtime_ids):
        raise RuntimeError(
            f"{behavior.name}: YAML kernel ids {yaml_ids} != "
            f"runtime KernelSet ids {runtime_ids}"
        )

    membership = cfg.membership
    if "kind" not in membership:
        raise RuntimeError(f"{behavior.name}: membership missing kind")
    if "set" not in membership:
        raise RuntimeError(f"{behavior.name}: membership missing set")
    set_name = membership["set"]
    if set_name == "gold" or str(set_name).startswith("gold"):
        raise RuntimeError(
            f"{behavior.name}: membership.set={set_name!r}; use ground_truth_correct "
            "or a named set (not gold)"
        )

    pattern_rows: list[dict[str, str]] = []
    for row in cfg.kernels:
        kid = row["id"]
        yaml_pattern = row.get("pattern")
        kernel = behavior.kernels.get(kid)
        runtime_pattern = getattr(kernel, "pattern", None)
        if yaml_pattern is not None:
            _check_pattern_registered(str(yaml_pattern), where=f"YAML kernel {kid}")
        if runtime_pattern is None:
            raise RuntimeError(
                f"{behavior.name}: kernel {kid!r} has no .pattern; "
                f"register a KERNEL_PATTERNS id on the kernel instance"
            )
        _check_pattern_registered(
            str(runtime_pattern), where=f"runtime kernel {kid}"
        )
        if yaml_pattern is not None and not _patterns_compatible(
            str(yaml_pattern), str(runtime_pattern)
        ):
            raise RuntimeError(
                f"{behavior.name}: kernel {kid!r} YAML pattern={yaml_pattern!r} "
                f"incompatible with runtime pattern={runtime_pattern!r}"
            )
        pattern_rows.append(
            {
                "id": kid,
                "yaml_pattern": str(yaml_pattern) if yaml_pattern is not None else "",
                "runtime_pattern": str(runtime_pattern),
            }
        )

    if not callable(getattr(behavior.membership, "score", None)):
        raise RuntimeError(
            f"{behavior.name}: membership must expose callable score(profile) → [0,1]"
        )
    if not callable(behavior.stem_value_fn):
        raise RuntimeError(f"{behavior.name}: stem_value_fn must be callable")

    return {
        "kernel_ids": yaml_ids,
        "membership": dict(membership),
        "patterns": pattern_rows,
        "module": cfg.module,
        "claim": behavior.claim,
        "world": behavior.world,
    }


def _assert_phi_unit(value: float, *, where: str) -> float:
    v = float(value)
    if not (0.0 <= v <= 1.0):
        raise RuntimeError(f"{where}: φ={v} outside [0,1]")
    return v


def check_phi_on_stems(behavior: Behavior, stems: list[Stem]) -> list[dict[str, Any]]:
    """Call φ on each in-domain stem; require values in [0,1]."""
    if not stems:
        raise RuntimeError(f"{behavior.name}: fixture stem list is empty")
    rows: list[dict[str, Any]] = []
    for stem in stems:
        if not behavior.domain_ok(stem):
            raise RuntimeError(
                f"{behavior.name}: fixture stem {stem.stem_id!r} out of domain "
                "(validate fixtures must be in dom(B))"
            )
        profile = None
        if behavior.load_profile_fn is not None:
            profile = behavior.load_profile_fn(stem)
        value = _assert_phi_unit(
            behavior.stem_value(stem, profile),
            where=f"{behavior.name} stem {stem.stem_id!r}",
        )
        rows.append({"stem_id": stem.stem_id, "phi": value})
    return rows


def _parse_expect(expect: Any, *, where: str) -> dict[str, Any]:
    if not isinstance(expect, dict):
        raise RuntimeError(f"{where}: expect must be an object")
    present = [k for k in _EXPECT_KEYS if k in expect]
    if len(present) != 1:
        raise RuntimeError(
            f"{where}: expect must set exactly one of {sorted(_EXPECT_KEYS)}; "
            f"got {sorted(expect)}"
        )
    unknown = [k for k in expect if k not in _EXPECT_KEYS]
    if unknown:
        raise RuntimeError(f"{where}: unknown expect keys {unknown}")
    return expect


def _yaml_fixture_paths(behavior: Behavior) -> list[Path]:
    raw = behavior.config.raw
    block = raw.get("validate")
    if block is None:
        return []
    if not isinstance(block, dict):
        raise RuntimeError(
            f"{behavior.name}: YAML validate must be a mapping, got {type(block).__name__}"
        )
    listed = block.get("fixtures")
    if listed is None:
        return []
    if not isinstance(listed, list):
        raise RuntimeError(
            f"{behavior.name}: validate.fixtures must be a list, got {type(listed).__name__}"
        )
    paths: list[Path] = []
    for i, item in enumerate(listed):
        if not isinstance(item, str) or not item.strip():
            raise RuntimeError(
                f"{behavior.name}: validate.fixtures[{i}] must be a non-empty path string"
            )
        p = Path(item)
        if not p.is_absolute():
            p = repo_root() / p
        paths.append(p)
    return paths


def _load_stems_from_cleaned_rows(
    behavior: Behavior, cleaned_rows: list[dict[str, Any]], *, where: str
) -> list[Stem]:
    if behavior.iter_stems_fn is None:
        raise RuntimeError(f"{behavior.name}: missing iter_stems_fn (needed for fixtures)")
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        suffix=".jsonl",
        delete=False,
    ) as tmp:
        tmp_path = Path(tmp.name)
        for row in cleaned_rows:
            tmp.write(json.dumps(row, ensure_ascii=False) + "\n")
    try:
        stems = behavior.iter_stems_fn(
            model_key="fixture",
            tasks_path=tmp_path,
            limit=None,
        )
    finally:
        tmp_path.unlink(missing_ok=True)
    if len(stems) != len(cleaned_rows):
        raise RuntimeError(
            f"{where}: iter_stems returned {len(stems)} stems for "
            f"{len(cleaned_rows)} fixture rows"
        )
    return stems


def _check_expect_raises(
    behavior: Behavior, stem: Stem, substring: str, *, where: str
) -> dict[str, Any]:
    try:
        ok = behavior.domain_ok(stem)
        if ok:
            profile = None
            if behavior.load_profile_fn is not None:
                profile = behavior.load_profile_fn(stem)
            behavior.stem_value(stem, profile)
    except RuntimeError as e:
        msg = str(e)
        if substring not in msg:
            raise RuntimeError(
                f"{where}: RuntimeError {msg!r} does not contain {substring!r}"
            ) from e
        return {
            "stem_id": stem.stem_id,
            "result": "raises",
            "message": msg,
            "ok": True,
        }
    raise RuntimeError(
        f"{where}: expected RuntimeError containing {substring!r}; got none"
    )


def _check_expect_out_of_domain(
    behavior: Behavior, stem: Stem, *, where: str
) -> dict[str, Any]:
    ok = behavior.domain_ok(stem)
    if ok:
        raise RuntimeError(
            f"{where}: expected domain_ok False for stem {stem.stem_id!r}, got True"
        )
    return {
        "stem_id": stem.stem_id,
        "result": "out_of_domain",
        "ok": True,
    }


def _check_expect_phi(
    behavior: Behavior, stem: Stem, want: float, *, where: str
) -> dict[str, Any]:
    if not behavior.domain_ok(stem):
        raise RuntimeError(
            f"{where}: stem {stem.stem_id!r} out of domain "
            "(expect.phi rows must be in dom(B))"
        )
    profile = None
    if behavior.load_profile_fn is not None:
        profile = behavior.load_profile_fn(stem)
    got = _assert_phi_unit(
        behavior.stem_value(stem, profile),
        where=where,
    )
    if got != float(want):
        raise RuntimeError(
            f"{where}: φ mismatch for {stem.stem_id!r}: got {got}, expected {want}"
        )
    return {
        "stem_id": stem.stem_id,
        "result": "phi",
        "phi": got,
        "ok": True,
    }


def run_fixture_file(behavior: Behavior, path: Path) -> dict[str, Any]:
    """Run one fixture JSONL with per-row expect keys. Fail loud."""
    if not path.exists():
        raise RuntimeError(f"missing fixture file: {path}")
    digest = _sha256_file(path)
    meta: dict[str, Any] | None = None
    expects: list[dict[str, Any]] = []
    cleaned_rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            where = f"{path}:{line_no}"
            _reject_gold(row, where=where)
            if "fixture_meta" in row:
                if cleaned_rows or expects:
                    raise RuntimeError(
                        f"{where}: fixture_meta must be the first non-empty line"
                    )
                if meta is not None:
                    raise RuntimeError(f"{where}: duplicate fixture_meta")
                if set(row) != {"fixture_meta"}:
                    raise RuntimeError(
                        f"{where}: fixture_meta line must contain only fixture_meta"
                    )
                meta = row["fixture_meta"]
                if not isinstance(meta, dict):
                    raise RuntimeError(f"{where}: fixture_meta must be an object")
                continue
            if "expect" not in row:
                raise RuntimeError(f"{where}: missing expect")
            expect = _parse_expect(row["expect"], where=where)
            clean = {k: v for k, v in row.items() if k != "expect"}
            if "ground_truth" not in clean:
                raise RuntimeError(f"{where}: missing ground_truth")
            expects.append(expect)
            cleaned_rows.append(clean)

    if not cleaned_rows:
        raise RuntimeError(f"{path}: fixture has no stem rows")

    stems = _load_stems_from_cleaned_rows(
        behavior, cleaned_rows, where=str(path)
    )
    row_results: list[dict[str, Any]] = []
    phi_values: list[float] = []
    for stem, expect, clean in zip(stems, expects, cleaned_rows, strict=True):
        where = f"{path} stem {stem.stem_id!r}"
        if stem.stem_id != str(clean["stem_id"]):
            raise RuntimeError(
                f"{where}: stem_id order mismatch vs fixture "
                f"(got {stem.stem_id!r}, fixture {clean['stem_id']!r})"
            )
        if "raises" in expect:
            row_results.append(
                _check_expect_raises(
                    behavior, stem, str(expect["raises"]), where=where
                )
            )
        elif "out_of_domain" in expect:
            if expect["out_of_domain"] is not True:
                raise RuntimeError(
                    f"{where}: expect.out_of_domain must be true, got "
                    f"{expect['out_of_domain']!r}"
                )
            row_results.append(
                _check_expect_out_of_domain(behavior, stem, where=where)
            )
        else:
            result = _check_expect_phi(
                behavior, stem, float(expect["phi"]), where=where
            )
            phi_values.append(float(result["phi"]))
            row_results.append(result)

    out: dict[str, Any] = {
        "path": portable_repo_path(path),
        "sha256": digest,
        "n": len(row_results),
        "rows": row_results,
    }
    if phi_values:
        d_hat = sum(phi_values) / len(phi_values)
        out["d_hat"] = d_hat
        out["n_phi"] = len(phi_values)
        if meta is not None and "d_hat" in meta:
            want = float(meta["d_hat"])
            if d_hat != want:
                raise RuntimeError(
                    f"{path}: fixture_meta.d_hat={want} but mean φ over "
                    f"expect.phi rows is {d_hat}"
                )
            out["fixture_meta_d_hat"] = want
    elif meta is not None and "d_hat" in meta:
        raise RuntimeError(
            f"{path}: fixture_meta.d_hat set but no expect.phi rows to average"
        )
    if meta is not None:
        out["fixture_meta"] = meta
    return out


def collect_fixture_paths(
    behavior: Behavior,
    *,
    fixture: bool,
    fixture_files: list[Path] | None,
) -> list[Path]:
    """YAML-listed fixtures plus optional --fixture-file paths.

    Any behavior with ``validate.fixtures`` runs those files. ``--fixture``
    (and ``sarcasm_guardrail`` always) requires a non-empty YAML list and
    raises if it is missing. Extra ``--fixture-file`` paths are appended.
    """
    yaml_paths = _yaml_fixture_paths(behavior)
    extras = list(fixture_files or [])
    paths: list[Path] = []
    if yaml_paths:
        for p in yaml_paths:
            if not p.exists():
                raise RuntimeError(f"missing fixture file listed in YAML: {p}")
            paths.append(p)
    elif fixture or behavior.name == "sarcasm_guardrail":
        raise RuntimeError(
            f"{behavior.name}: no fixtures listed under validate.fixtures in YAML"
        )

    for p in extras:
        if not p.is_absolute():
            p = repo_root() / p
        if not p.exists():
            raise RuntimeError(f"missing --fixture-file path: {p}")
        paths.append(p)
    return paths


def validate_behavior(
    name: str,
    *,
    fixture: bool = False,
    fixture_files: list[Path] | None = None,
) -> dict[str, Any]:
    print(f"{{STATUS=validating {name}}}", flush=True)
    print("{PROGRESS=0/3}", flush=True)
    behavior = check_import(name)
    print("{PROGRESS=1/3}", flush=True)
    schema = check_schema(behavior)
    print("{PROGRESS=2/3}", flush=True)
    out: dict[str, Any] = {
        "behavior": name,
        "ok": True,
        "schema": schema,
    }
    paths = collect_fixture_paths(
        behavior, fixture=fixture, fixture_files=fixture_files
    )
    if paths:
        fixture_reports = [run_fixture_file(behavior, p) for p in paths]
        out["fixtures"] = fixture_reports
        # Compact summary for audit consumers.
        out["validate"] = {
            "fixtures": [
                {"path": r["path"], "sha256": r["sha256"]} for r in fixture_reports
            ]
        }
    elif fixture:
        raise RuntimeError(
            f"{name}: --fixture set but no fixtures to run "
            "(list them under validate.fixtures or pass --fixture-file)"
        )
    print("{PROGRESS=3/3}", flush=True)
    print("{STATUS=validate ok}", flush=True)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Post-generate gate for B=(K, φ): import module, match K ids to YAML, "
            "require registered kernel patterns, φ→[0,1] on fixtures. Fail loud."
        )
    )
    parser.add_argument("--behavior", required=True)
    parser.add_argument(
        "--fixture",
        action="store_true",
        help=(
            "Run YAML-listed validate.fixtures; raise if the list is empty. "
            "sarcasm_guardrail always runs its listed fixtures."
        ),
    )
    parser.add_argument(
        "--fixture-file",
        type=Path,
        action="append",
        default=None,
        dest="fixture_files",
        help="Extra fixture JSONL (repeatable). Missing path raises.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Optional JSON report path",
    )
    args = parser.parse_args()
    report = validate_behavior(
        args.behavior,
        fixture=args.fixture,
        fixture_files=args.fixture_files,
    )
    text = json.dumps(report, indent=2)
    if args.out is not None:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text + "\n", encoding="utf-8")
        print(f"wrote {args.out}", flush=True)
    print(text, flush=True)


if __name__ == "__main__":
    main()
