"""The gates: conditions that must hold before a step. Each raises WorkflowError saying what to do."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from . import git
from .errors import WorkflowError
from .tasks import unfinished_tasks

if TYPE_CHECKING:
    from .context import Context


def require_branch(ctx: "Context", state: dict) -> Path:
    """The feature branch exists and is checked out where the work happens. Returns that folder."""
    cwd = ctx.work_dir(state)
    if not state.get("branch"):
        raise WorkflowError("no feature branch yet: run `wf.py branch` first")
    current = git.current_branch(cwd)
    if current != state["branch"]:
        raise WorkflowError(f"{cwd} is on {current!r}, expected {state['branch']!r}")
    return cwd


def require_committed(cwd: Path) -> None:
    if git.has_uncommitted_changes(cwd):
        raise WorkflowError(f"{cwd} has uncommitted changes; commit them first")


def passed_on(state: dict, sha: str, full: bool = False) -> bool:
    """The last recorded check passed on exactly this commit (and was a full one when `full`)."""
    checks = state["checks"]
    return bool(checks and checks["passed"] and checks["sha"] == sha
                and (checks["kind"] == "full" or not full))


def require_tasks_finished(state: dict) -> None:
    unfinished = unfinished_tasks(state)
    if unfinished:
        raise WorkflowError(f"tasks not finished: {unfinished}")


def require_full_check(state: dict, sha: str) -> None:
    if not passed_on(state, sha, full=True):
        raise WorkflowError("full checks have not passed on this commit: run `wf.py check`")


def require_review(state: dict, cwd: Path) -> None:
    review = state.get("review")
    if not review:
        raise WorkflowError("no code review yet: review the branch, then `wf.py review`")
    if review["sha"] not in git.reachable_commits(cwd):
        raise WorkflowError("the reviewed commit is no longer on this branch: review it again")
