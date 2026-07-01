"""Safe shell execution for the Studio Agent (Cursor run_terminal equivalent)."""

from __future__ import annotations

import re
import shlex
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
MAX_OUTPUT = 80_000
DEFAULT_TIMEOUT = 180

BLOCKED = [
    re.compile(r"git\s+push\s+.*--force", re.I),
    re.compile(r"git\s+push\s+-f\b", re.I),
    re.compile(r"git\s+reset\s+--hard", re.I),
    re.compile(r"git\s+clean\s+-fd", re.I),
    re.compile(r"rm\s+-rf\s+/", re.I),
    re.compile(r"mkfs\b", re.I),
    re.compile(r"dd\s+if=", re.I),
    re.compile(r">\s*/dev/", re.I),
    re.compile(r"chmod\s+777", re.I),
]


class ShellError(ValueError):
    pass


def _is_blocked(command: str) -> str | None:
    for rx in BLOCKED:
        if rx.search(command):
            return rx.pattern
    return None


def run_terminal(command: str, *, cwd: str | None = None, timeout: int = DEFAULT_TIMEOUT) -> dict[str, Any]:
    command = (command or "").strip()
    if not command:
        raise ShellError("Empty command")
    blocked = _is_blocked(command)
    if blocked:
        raise ShellError(f"Command blocked by safety policy (matched: {blocked})")

    workdir = ROOT
    if cwd:
        workdir = (ROOT / cwd.strip().replace("\\", "/")).resolve()
        if not str(workdir).startswith(str(ROOT.resolve())):
            raise ShellError("cwd must stay inside repo root")

    try:
        proc = subprocess.run(
            command,
            shell=True,
            cwd=str(workdir),
            capture_output=True,
            text=True,
            timeout=min(timeout, DEFAULT_TIMEOUT),
            env=None,
        )
    except subprocess.TimeoutExpired as exc:
        raise ShellError(f"Command timed out after {timeout}s") from exc

    stdout = (proc.stdout or "")[:MAX_OUTPUT]
    stderr = (proc.stderr or "")[:MAX_OUTPUT]
    truncated = len(proc.stdout or "") > MAX_OUTPUT or len(proc.stderr or "") > MAX_OUTPUT
    return {
        "command": command,
        "cwd": str(workdir.relative_to(ROOT)),
        "exit_code": proc.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "truncated": truncated,
    }


def run_python_script(script_path: str, args: list[str] | None = None, *, timeout: int = DEFAULT_TIMEOUT) -> dict[str, Any]:
    rel = script_path.strip().replace("\\", "/")
    if rel.startswith("./"):
        rel = rel[2:]
    fp = (ROOT / rel).resolve()
    if not str(fp).startswith(str(ROOT.resolve())):
        raise ShellError("Script must be inside repo")
    if fp.suffix != ".py":
        raise ShellError("Only .py scripts allowed")
    allowed_roots = ("scripts/", "studio/scripts/", "studio/")
    rel_str = str(fp.relative_to(ROOT)).replace("\\", "/")
    if not any(rel_str.startswith(p) for p in allowed_roots):
        raise ShellError(f"Script must be under scripts/ or studio/ (got {rel_str})")
    if not fp.is_file():
        raise ShellError(f"Script not found: {rel_str}")

    parts = ["python3", shlex.quote(rel_str)]
    for arg in args or []:
        parts.append(shlex.quote(str(arg)))
    return run_terminal(" ".join(parts), timeout=timeout)
