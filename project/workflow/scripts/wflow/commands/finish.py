"""Phase 4, finish: review the branch, open the pull request, clean up after the merge."""
from __future__ import annotations

import sys
from pathlib import Path

from .. import git
from ..cleanup import clean_up
from ..clock import now
from ..errors import WorkflowError
from ..evidence import require_tests_exist
from ..gates import (require_branch, require_committed, require_full_check, require_review,
                     require_tasks_finished)
from ..pr_body import compose
from .base import Command, register


@register
class Review(Command):
    name = "review"
    summary = "record the code review of the branch"
    description = ("Needs every task finished and a full check passed on HEAD. The commits after it are "
                   "the review's fixes. Starting a new task clears it.")

    def configure(self, p):
        p.add_argument("--found", type=int, required=True, help="number of findings")
        p.add_argument("--summary", required=True, help="one line: what was found")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        cwd = require_branch(ctx, state)
        require_committed(cwd)
        require_tasks_finished(state)
        sha = git.head(cwd)
        require_full_check(state, sha)
        if a.found < 0:
            raise WorkflowError("--found cannot be negative")
        state["review"] = {"sha": sha, "found": a.found, "summary": a.summary, "at": now()}
        state["now"] = f"Code review done: {a.found} finding(s)"
        ctx.store.save(state)
        print(state["now"])


@register
class PullRequest(Command):
    name = "pr"
    summary = "push and open the pull request"
    description = ("Needs every task finished, a full check passed on HEAD, a review on this branch, and "
                   "every named test still present. Adds the generated sections to the body.")

    def configure(self, p):
        p.add_argument("--body-file", required=True)

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        cwd = require_branch(ctx, state)
        require_committed(cwd)
        require_tasks_finished(state)
        require_full_check(state, git.head(cwd))
        require_review(state, cwd)
        for task in state["tasks"]:  # a review fix may have renamed or removed a test
            require_tests_exist(task, cwd)

        body = compose(state, Path(a.body_file).read_text(encoding="utf-8"))
        state["pr"] = ctx.tracker.open_pull_request(state, cwd, body)
        state.update(stage="pr", finished_at=now(), now="Pull request open: waiting for your merge")
        ctx.store.save(state)
        ctx.tracker.set_status(state["issue"], "status: in review")
        print(state["pr"]["url"] or "github disabled: no pull request opened")


@register
class Sync(Command):
    name = "sync"
    summary = "close out merged runs"
    description = ("For each run with an open pull request: if it was merged, close its issues, mark the "
                   "tasks done, and delete the run's files. The dashboard runs this every minute.")
    takes_slug = False

    def configure(self, p):
        p.add_argument("slug", nargs="?")

    def run(self, a, ctx):
        for slug in [a.slug] if a.slug else ctx.store.slugs():
            state = ctx.store.load(slug)
            if state["stage"] != "pr" or not state["pr"]:
                continue
            pr_state = ctx.tracker.pull_request_state(state["pr"]["number"])
            if pr_state is None:  # GitHub is off
                continue
            state["pr"]["state"] = pr_state
            if pr_state != "MERGED":
                continue
            bug_issues = [b.get("issue") for b in state.get("bugs", [])]
            for issue in [state["issue"], *(t.get("issue") for t in state["tasks"]), *bug_issues]:
                if issue:
                    ctx.tracker.set_status(issue, None)
                    try:
                        ctx.tracker.close_issue(issue)
                    except WorkflowError as exc:  # already closed by GitHub's "Closes #n"
                        print(f"note: issue #{issue}: {exc}", file=sys.stderr)
            for task in state["tasks"]:
                task["status"] = "done"
            state.update(stage="merged", now="Merged")
            ctx.store.save(state, record_session=False)
            clean_up(ctx, state)
            print(f"{slug}: merged, run files cleaned up")
