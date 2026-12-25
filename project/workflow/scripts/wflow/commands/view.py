"""Looking at runs. Changes nothing."""
from __future__ import annotations

import json

from .base import Command, register


@register
class Show(Command):
    name = "show"
    summary = "print one run"
    description = "The whole state.json. Use it to resume: it says what is done and what is next."

    def run(self, a, ctx):
        print(json.dumps(ctx.store.load(a.slug), indent=2, ensure_ascii=False))


@register
class ListRuns(Command):
    name = "list"
    summary = "list all runs"
    description = "One line per run: slug, stage, finished/total tasks, where it works (main checkout or a worktree folder), the 'now' line."
    takes_slug = False

    def run(self, a, ctx):
        for state in ctx.store.load_all():
            done = sum(t["status"] in ("review", "done") for t in state["tasks"])
            where = state["worktree"] or ("main checkout" if state["branch"] else "-")
            print(f"{state['slug']}\t{state['stage']}\t{done}/{len(state['tasks'])}\t{where}\t{state['now']}")
