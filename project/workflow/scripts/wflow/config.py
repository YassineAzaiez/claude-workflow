"""config.json: the project settings, and the only file to edit in another project."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    project_name: str
    base_branch: str
    branch_prefix: str
    github: bool
    checks: dict          # {"quick": "<shell command>", "full": "<shell command>"}
    max_attempts: int
    worktree_files: list
    worktree_dirs: list
    cost: dict            # prices for the dashboard

    @classmethod
    def load(cls, path: Path) -> "Config":
        raw = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            project_name=raw["project_name"], base_branch=raw["base_branch"],
            branch_prefix=raw["branch_prefix"], github=raw["github"], checks=raw["checks"],
            max_attempts=raw["max_attempts"], worktree_files=raw["worktree_files"],
            worktree_dirs=raw["worktree_dirs"], cost=raw["cost"])
