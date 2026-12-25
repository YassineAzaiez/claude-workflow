"""Tasks: what a valid one is, and small questions about the task list."""
from __future__ import annotations

from .errors import WorkflowError

MARKS = ("tdd", "no-tdd", "tests-only")
FINISHED = ("review", "done")


def task_of(state: dict, number: int) -> dict:
    for task in state["tasks"]:
        if task["n"] == number:
            return task
    raise WorkflowError(f"no task {number}")


def add_task(state: dict, item: dict) -> dict:
    """Validate one task from tasks.json and append it to the state."""
    number = len(state["tasks"]) + 1
    if item.get("mark") not in MARKS:
        raise WorkflowError(f"task {number}: mark must be one of {MARKS}")
    if not item.get("title") or not item.get("criteria"):
        raise WorkflowError(f"task {number}: needs a title and at least one acceptance criterion")
    blocked_by = item.get("blocked_by", [])
    if any(not 0 < b < number for b in blocked_by):
        raise WorkflowError(f"task {number}: blocked_by may only name earlier tasks")
    task = {
        "n": number, "title": item["title"], "mark": item["mark"],
        "description": item.get("description", ""), "criteria": item["criteria"],
        "blocked_by": blocked_by, "status": "todo", "blocked": None, "issue": None,
        "attempts": 0, "commits": [], "files": None, "tests": None,
        "start_sha": None, "started_at": None, "ended_at": None,
    }
    state["tasks"].append(task)
    return task


def unfinished_tasks(state: dict) -> list[int]:
    """Numbers of tasks that are not in review or done, or that are blocked."""
    return [t["n"] for t in state["tasks"] if t["status"] not in FINISHED or t["blocked"]]


def waiting_for(state: dict, task: dict) -> list[int]:
    """The tasks this one is blocked by that are not finished yet."""
    return [b for b in task["blocked_by"] if task_of(state, b)["status"] not in FINISHED]


def checklist(state: dict) -> str:
    """The task list as Markdown, for the issue."""
    return "## Tasks\n\n" + "\n".join(
        f"- [ ] {t['n']}. {t['title']} (`{t['mark']}`)" for t in state["tasks"]) + "\n"
