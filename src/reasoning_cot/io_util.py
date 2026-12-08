from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, TypeVar

T = TypeVar("T")


def write_jsonl(path: str | Path, records: list[Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")


def append_jsonl(path: str | Path, records: list[Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        for rec in records:
            f.write(json.dumps(rec.to_dict(), ensure_ascii=False) + "\n")


def read_jsonl(path: str | Path, from_dict: Callable[[dict[str, Any]], T]) -> list[T]:
    path = Path(path)
    records: list[T] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(from_dict(json.loads(line)))
            except Exception as e:
                raise RuntimeError(f"failed to parse {path}:{line_no}") from e
    return records


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def portable_repo_path(path: Path | str) -> str:
    """Repo-/package-relative path with forward slashes; absolute only if outside root.

    Audit and validate reports must not pin a live host absolute path such as
    ``/abs/host/.../configs/fixtures/...``. A reviewer opening the audit
    package (or another checkout) resolves the same relative string against
    that tree.
    """
    p = Path(path).resolve()
    try:
        return p.relative_to(repo_root()).as_posix()
    except ValueError:
        return p.as_posix()
