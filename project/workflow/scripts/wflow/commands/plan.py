"""Phase 1, planning: start a run, load the tasks, record the user's approval."""
from __future__ import annotations

import json
from pathlib import Path

from ..clock import now
from ..errors import WorkflowError
from ..state import SPEC_MODES, new_run
from ..tasks import add_task
from .base import Command, register


@register
class Init(Command):
    name = "init"
    summary = "start a run"
    description = "Creates runs/<slug>/state.json. With --issue, copies the issue to issue.md."

    def configure(self, p):
        p.add_argument("--title")
        p.add_argument("--issue", type=int, help="the existing GitHub issue of this feature")
        p.add_argument("--request")
        p.add_argument("--grill", action="store_true")

    def run(self, a, ctx):
        if ctx.store.exists(a.slug):
            raise WorkflowError(f"run {a.slug!r} already exists: use `wf.py show {a.slug}` and resume it")
        folder = ctx.store.folder(a.slug)
        title, issue_mode = a.title, "new"
        if a.issue:
            info = ctx.tracker.issue(a.issue)
            if info["state"] != "OPEN":
                raise WorkflowError(f"issue #{a.issue} is {info['state']}")
            body = (info["body"] or "").strip()
            issue_mode = "described" if body else "empty"
            title = title or info["title"]
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "issue.md").write_text(f"# #{a.issue} {info['title']}\n\n{body}\n", encoding="utf-8")
        if not title:
            raise WorkflowError("give --title, or --issue to take the title from the issue")
        ctx.store.save(new_run(a.slug, title, a.request, a.grill, ctx.config.base_branch,
                               a.issue, issue_mode))
        print(folder)
        print(f"spec: {SPEC_MODES[issue_mode]}")


@register
class Tasks(Command):
    name = "tasks"
    summary = "load the task list from JSON"
    description = "Replaces the run's tasks with the file's list. Refused once the tasks are approved."

    def configure(self, p):
        p.add_argument("file")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        if state["approved_at"]:
            raise WorkflowError("tasks are already approved; use `wf.py add-task` for new work")
        items = json.loads(Path(a.file).read_text(encoding="utf-8"))
        state["tasks"] = []
        for item in items:
            add_task(state, item)
        state["stage"], state["now"] = "approval", "Waiting for your approval of the tasks"
        ctx.store.save(state)
        for t in state["tasks"]:
            blocked = f"  (after {', '.join(map(str, t['blocked_by']))})" if t["blocked_by"] else ""
            print(f"{t['n']}. [{t['mark']}] {t['title']}{blocked}")


@register
class AddTask(Command):
    name = "add-task"
    summary = "add tasks after approval (one task or a list)"
    description = "All or nothing: one invalid task stops the whole file. Comments the new tasks on the issue."

    def configure(self, p):
        p.add_argument("file")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        items = json.loads(Path(a.file).read_text(encoding="utf-8"))
        added = [add_task(state, item) for item in (items if isinstance(items, list) else [items])]
        state["finished_at"] = None
        ctx.store.save(state)
        lines = [f"{t['n']}. {t['title']} (`{t['mark']}`)" for t in added]
        if state["issue"]:
            ctx.tracker.comment(state["issue"],
                                "## Tasks added\n\n" + "\n".join(f"- [ ] {line}" for line in lines))
        print("\n".join(f"added task {line}" for line in lines))


@register
class Approve(Command):
    name = "approve"
    summary = "record the user's approval"
    description = "Run only after the user said yes to the task list. `publish` and `branch` need it."

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        if not state["tasks"]:
            raise WorkflowError("nothing to approve: load tasks first")
        state["approved_at"], state["now"] = now(), "Tasks approved"
        ctx.store.save(state)
        print("approved")
