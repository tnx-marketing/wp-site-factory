"""Sandboxed read/write/search within the wp-site-factory repo."""

from __future__ import annotations

import fnmatch
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAX_READ_BYTES = 800_000
MAX_WRITE_BYTES = 1_500_000
MAX_SEARCH_MATCHES = 200
MAX_GLOB_RESULTS = 300
SKIP_DIR_NAMES = {".git", "__pycache__", "node_modules", ".venv", "venv"}


class RepoFsError(ValueError):
    pass


def resolve_repo_path(rel: str) -> Path:
    rel = (rel or ".").strip().replace("\\", "/")
    if rel.startswith("/"):
        candidate = Path(rel)
    else:
        candidate = (ROOT / rel).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise RepoFsError(f"Path escapes repo root: {rel}") from exc
    parts = candidate.parts
    if ".git" in parts:
        raise RepoFsError("Access to .git is not allowed")
    return candidate


def read_file(path: str, *, offset: int = 1, limit: int | None = None) -> dict[str, Any]:
    fp = resolve_repo_path(path)
    if not fp.is_file():
        raise RepoFsError(f"Not a file: {path}")
    raw = fp.read_bytes()
    truncated = len(raw) > MAX_READ_BYTES
    if truncated:
        raw = raw[:MAX_READ_BYTES]
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise RepoFsError(f"Binary file cannot be read as text: {path}") from exc
    lines = text.splitlines()
    start = max(0, offset - 1)
    end = len(lines) if limit is None else min(len(lines), start + limit)
    chunk = lines[start:end]
    numbered = "\n".join(f"{start + i + 1}|{line}" for i, line in enumerate(chunk))
    return {
        "path": str(fp.relative_to(ROOT)),
        "total_lines": len(lines),
        "offset": start + 1,
        "limit": end - start,
        "truncated_bytes": truncated,
        "content": numbered,
    }


def write_file(path: str, content: str) -> dict[str, Any]:
    if len(content.encode("utf-8")) > MAX_WRITE_BYTES:
        raise RepoFsError(f"Content exceeds {MAX_WRITE_BYTES} bytes")
    fp = resolve_repo_path(path)
    fp.parent.mkdir(parents=True, exist_ok=True)
    fp.write_text(content, encoding="utf-8")
    return {
        "path": str(fp.relative_to(ROOT)),
        "bytes": len(content.encode("utf-8")),
        "lines": len(content.splitlines()),
    }


def edit_file(path: str, old_string: str, new_string: str, *, replace_all: bool = False) -> dict[str, Any]:
    fp = resolve_repo_path(path)
    if not fp.is_file():
        raise RepoFsError(f"Not a file: {path}")
    text = fp.read_text(encoding="utf-8")
    if old_string not in text:
        raise RepoFsError(f"old_string not found in {path}")
    count = text.count(old_string)
    if not replace_all and count > 1:
        raise RepoFsError(f"old_string appears {count} times; set replace_all=true or use a unique snippet")
    updated = text.replace(old_string, new_string, count if replace_all else 1)
    fp.write_text(updated, encoding="utf-8")
    return {
        "path": str(fp.relative_to(ROOT)),
        "replacements": count if replace_all else 1,
        "lines": len(updated.splitlines()),
    }


def delete_file(path: str) -> dict[str, Any]:
    fp = resolve_repo_path(path)
    if not fp.is_file():
        raise RepoFsError(f"Not a file: {path}")
    rel = str(fp.relative_to(ROOT))
    fp.unlink()
    return {"deleted": rel}


def glob_files(pattern: str, *, path: str = ".") -> dict[str, Any]:
    base = resolve_repo_path(path)
    if not base.is_dir():
        raise RepoFsError(f"Not a directory: {path}")
    matches: list[str] = []
    for file_path in base.rglob("*"):
        if not file_path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in file_path.parts):
            continue
        rel = str(file_path.relative_to(ROOT))
        name = file_path.name
        rel_pat = rel.replace("\\", "/")
        if fnmatch.fnmatch(name, pattern) or fnmatch.fnmatch(rel_pat, pattern):
            matches.append(rel)
            if len(matches) >= MAX_GLOB_RESULTS:
                break
    return {"pattern": pattern, "path": str(base.relative_to(ROOT)), "matches": matches, "count": len(matches)}


def list_directory(path: str = ".", *, depth: int = 2) -> dict[str, Any]:
    fp = resolve_repo_path(path)
    if not fp.is_dir():
        raise RepoFsError(f"Not a directory: {path}")
    depth = max(0, min(depth, 5))
    entries: list[dict[str, Any]] = []

    def walk(base: Path, level: int) -> None:
        if level > depth:
            return
        try:
            children = sorted(base.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
        except OSError:
            return
        for child in children:
            if child.name in SKIP_DIR_NAMES:
                continue
            rel = str(child.relative_to(ROOT))
            if child.is_dir():
                entries.append({"path": rel, "type": "dir"})
                if level < depth:
                    walk(child, level + 1)
            else:
                entries.append({"path": rel, "type": "file", "bytes": child.stat().st_size})

    walk(fp, 0)
    return {"path": str(fp.relative_to(ROOT)), "depth": depth, "entries": entries[:800]}


def search_files(
    pattern: str,
    *,
    path: str = ".",
    glob: str | None = None,
    case_insensitive: bool = True,
) -> dict[str, Any]:
    base = resolve_repo_path(path)
    if not base.is_dir():
        raise RepoFsError(f"Not a directory: {path}")
    flags = re.IGNORECASE if case_insensitive else 0
    try:
        rx = re.compile(pattern, flags)
    except re.error as exc:
        raise RepoFsError(f"Invalid regex: {exc}") from exc

    matches: list[dict[str, Any]] = []
    for file_path in base.rglob(glob or "*"):
        if not file_path.is_file():
            continue
        if any(part in SKIP_DIR_NAMES for part in file_path.parts):
            continue
        try:
            text = file_path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        rel = str(file_path.relative_to(ROOT))
        for i, line in enumerate(text.splitlines(), 1):
            if rx.search(line):
                matches.append({"path": rel, "line": i, "text": line.strip()[:240]})
                if len(matches) >= MAX_SEARCH_MATCHES:
                    return {"pattern": pattern, "matches": matches, "truncated": True}
    return {"pattern": pattern, "matches": matches, "truncated": False}
