"""The three things `wf.py task <slug> <n> <action>` can do. One function each, looked up by name."""
from __future__ import annotations

from .. import git
from ..clock import now
from ..errors import WorkflowError
from ..evidence import require_tests_exist
from ..gates import passed_on, require_branch, require_committed
from ..tasks import waiting_for


def start(a, ctx, state, task) -> None:
    cwd = require_branch(ctx, state)
    waiting = waiting_for(state, task)
    if waiting:
        raise WorkflowError(f"task {a.number} waits for {waiting}")
    require_committed(cwd)
    if task["blocked"]:  # the user answered: the task gets a fresh set of attempts
        task["attempts"] = 0
    state["review"] = None  # new work needs a new review
    task.update(status="progress", blocked=None, ended_at=None)
    task["start_sha"] = task["start_sha"] or git.head(cwd)
    task["started_at"] = task["started_at"] or now()
    state.update(stage="building", finished_at=None, now=f"Task {a.number}: {task['title']}")
    ctx.store.save(state)
    ctx.tracker.set_status(state["issue"], "status: in progress")


def done(a, ctx, state, task) -> None:
    cwd = require_branch(ctx, state)
    require_committed(cwd)
    commits = git.commits_since(task["start_sha"], cwd)
    if not commits:
        raise WorkflowError("no commit for this task yet")
    if not passed_on(state, git.head(cwd)):
        raise WorkflowError("checks have not passed on this commit: run `wf.py check --quick`")
    if not task.get("evidence"):
        raise WorkflowError("no evidence for the acceptance criteria: run `wf.py evidence`")
    require_tests_exist(task, cwd)
    task.update(status="review", blocked=None, ended_at=now(), tests=a.tests,
                commits=[c[:9] for c in commits], files=git.shortstat_since(task["start_sha"], cwd))
    state["now"] = f"Task {a.number} done"
    ctx.store.save(state)


def block(a, ctx, state, task) -> None:
    if not a.reason:
        raise WorkflowError("block needs --reason")
    task["blocked"] = a.reason
    state["now"] = f"Blocked on task {a.number}"
    ctx.store.save(state)
    ctx.tracker.set_status(state["issue"], "status: blocked")


ACTIONS = {"start": start, "done": done, "block": block}
