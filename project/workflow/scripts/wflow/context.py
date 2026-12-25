"""Wires the pieces together once, so a command receives what it needs instead of building it."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import git
from .config import Config
from .store import RunStore
from .tracker import GitHubTracker, NoTracker, Tracker


@dataclass(frozen=True)
class Context:
    root: Path            # the MAIN checkout: runs live here, so every worktree shares them
    workflow: Path        # <root>/.claude/workflow
    config: Config
    store: RunStore
    tracker: Tracker

    @classmethod
    def discover(cls, here: Path | None = None) -> "Context":
        here = here or Path(__file__).resolve().parent
        root = git.common_root(here)
        workflow = root / ".claude" / "workflow"
        config = Config.load(workflow / "config.json")
        tracker = GitHubTracker(root) if config.github else NoTracker()
        return cls(root, workflow, config, RunStore(workflow / "runs"), tracker)

    def work_dir(self, state: dict) -> Path:
        """Where the feature's files are: its worktree, or the main checkout."""
        return Path(state["worktree"]) if state.get("worktree") else self.root
