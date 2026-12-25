"""Reads and writes a run's state file: runs/<slug>/state.json."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from .clock import now
from .errors import WorkflowError


class RunStore:
    def __init__(self, runs_dir: Path):
        self.runs_dir = runs_dir

    def folder(self, slug: str) -> Path:
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", slug):
            raise WorkflowError(f"slug must be kebab-case: {slug!r}")
        return self.runs_dir / slug

    def exists(self, slug: str) -> bool:
        return (self.folder(slug) / "state.json").exists()

    def load(self, slug: str) -> dict:
        path = self.folder(slug) / "state.json"
        if not path.exists():
            raise WorkflowError(f"no run named {slug!r}; see `wf.py list`")
        return json.loads(path.read_text(encoding="utf-8"))

    def save(self, state: dict, record_session: bool = True) -> None:
        session = os.environ.get("CLAUDE_CODE_SESSION_ID")
        if record_session and session and session not in state["sessions"]:
            state["sessions"].append(session)
        state["updated_at"] = now()
        folder = self.folder(state["slug"])
        folder.mkdir(parents=True, exist_ok=True)
        # Write then rename: the dashboard reads this file while we write it.
        fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(state, handle, indent=2, ensure_ascii=False)
        os.replace(tmp, folder / "state.json")

    def slugs(self) -> list[str]:
        return [path.parent.name for path in sorted(self.runs_dir.glob("*/state.json"))]

    def load_all(self) -> list[dict]:
        """Every readable run; a file being written or damaged is skipped."""
        states = []
        for slug in self.slugs():
            try:
                states.append(self.load(slug))
            except (OSError, ValueError):
                continue
        return states

    def using_main_checkout(self, except_slug: str) -> list[str]:
        """Other unmerged runs whose branch is checked out in the main checkout (no worktree)."""
        return [s["slug"] for s in self.load_all()
                if s["slug"] != except_slug and s["branch"] and not s["worktree"] and s["stage"] != "merged"]
