"""Running other programs."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from .errors import WorkflowError


def run(cmd: list[str], cwd: Path) -> str:
    """Run a command and return its output; a non-zero exit becomes a WorkflowError."""
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        raise WorkflowError(f"{' '.join(cmd)} failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout.strip()


def git_bash() -> str:
    """Git's bash on Windows: the `bash` on PATH may be WSL, which cannot run these scripts."""
    git = shutil.which("git")
    if os.name == "nt" and git:
        for parent in Path(git).parents:
            candidate = parent / "bin" / "bash.exe"
            if candidate.is_file():
                return str(candidate)
    return "bash"
