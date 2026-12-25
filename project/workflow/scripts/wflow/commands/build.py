"""Phase 3, build: work through the tasks, one at a time."""
from __future__ import annotations

import json
from pathlib import Path

from .. import evidence as evidence_rules
from ..checks import run_checks
from ..clock import now
from ..gates import require_branch
from ..tasks import task_of
from .base import Command, register
from .task_actions import ACTIONS


@register
class TaskCommand(Command):
    name = "task"
    summary = "move a task: start, done or block"
    description = ("start: needs the branch, a clean tree, and the tasks it waits for finished. "
                   "done: needs a commit, a passing check on that exact commit, and recorded evidence. "
                   "block: needs --reason; the user must decide, then `start` gives new attempts.")

    def configure(self, p):
        p.add_argument("number", type=int)
        p.add_argument("action", choices=tuple(ACTIONS))
        p.add_argument("--tests", help="short test result, for the card")
        p.add_argument("--reason")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        task = task_of(state, a.number)
        ACTIONS[a.action](a, ctx, state, task)
        print(f"task {a.number}: {task['status']}{' (blocked)' if task['blocked'] else ''}")


@register
class Evidence(Command):
    name = "evidence"
    summary = "record how each acceptance criterion of a task was verified"
    description = "See wflow/evidence.py for the JSON format. Checks the named tests exist."

    def configure(self, p):
        p.add_argument("number", type=int)
        p.add_argument("file")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        cwd = require_branch(ctx, state)
        task = task_of(state, a.number)
        evidence = json.loads(Path(a.file).read_text(encoding="utf-8"))
        evidence_rules.validate(task, evidence)
        task["evidence"] = evidence
        evidence_rules.require_tests_exist(task, cwd)
        ctx.store.save(state)
        print(f"task {a.number}: {len(evidence['criteria'])} criteria covered, "
              f"{len(evidence.get('breaks', []))} break(s) caught")


@register
class Bug(Command):
    name = "bug"
    summary = "record a bug found and fixed in this feature, for the pull request"

    def configure(self, p):
        p.add_argument("--title", required=True, help="what was wrong")
        p.add_argument("--fix", required=True, help="what was changed to fix it")
        p.add_argument("--task", type=int, help="the task that found it")
        p.add_argument("--issue", type=int, help="an existing issue this fix resolves; closed after the merge")
        p.add_argument("--test", action="append", help="the test that shows it (repeatable)")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        task = task_of(state, a.task) if a.task else None
        state.setdefault("bugs", []).append({
            "title": a.title, "fix": a.fix, "tests": a.test or [], "task": task["n"] if task else None,
            "issue": a.issue, "at": now()})
        ctx.store.save(state)
        print(f"bug recorded: {a.title}")


@register
class Note(Command):
    name = "note"
    summary = "set the 'now' line"
    description = "The line the dashboard shows. Use it before a long step."

    def configure(self, p):
        p.add_argument("text")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        state["now"] = a.text
        ctx.store.save(state)


@register
class Check(Command):
    name = "check"
    summary = "run the project checks"
    description = ("Runs on the committed tree and records the result for that commit. --quick runs the "
                   "task's check (needs exactly one task in progress); without it, the full check. "
                   "Counts failures; refuses after max_attempts fixes.")

    def configure(self, p):
        p.add_argument("--quick", action="store_true")

    def run(self, a, ctx):
        run_checks(ctx, a.slug, a.quick)


@register
class Retry(Command):
    name = "retry"
    summary = "allow more rounds of the full checks, after the user agreed"
    description = "Resets the full-check failure count. Only after the user says to go on."

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        state["full_attempts"] = 0
        ctx.store.save(state)
        print("full checks: attempts reset")
