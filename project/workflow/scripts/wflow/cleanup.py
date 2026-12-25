"""After a merge: drop the run's working files and its worktree."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

from . import git
from .context import Context
from .errors import WorkflowError


def clean_up(ctx: Context, state: dict) -> None:
    """The spec and PR text live on GitHub, so delete them. state.json stays: the dashboard
    shows finished features (tasks, cost, dates) from it."""
    folder = ctx.store.folder(state["slug"])
    for path in folder.iterdir():
        if path.name == "state.json":
            continue
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    if state.get("worktree") and Path(state["worktree"]).exists():
        try:  # no --force: a worktree with uncommitted work is kept
            git.remove_worktree(state["worktree"], ctx.root)
            state["worktree"] = None
            ctx.store.save(state, record_session=False)
        except WorkflowError as exc:
            print(f"warning: worktree kept: {exc}", file=sys.stderr)
