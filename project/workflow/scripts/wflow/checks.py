"""Running the project's checks on the current commit, and counting the failures."""
from __future__ import annotations

import subprocess

from . import git
from .clock import now
from .context import Context
from .errors import WorkflowError
from .gates import require_branch, require_committed
from .shell import git_bash
from .tasks import task_of


def run_checks(ctx: Context, slug: str, quick: bool) -> None:
    state = ctx.store.load(slug)
    cwd = require_branch(ctx, state)
    kind = "quick" if quick else "full"
    require_committed(cwd)  # the result is recorded for a commit
    limit = ctx.config.max_attempts
    number = None
    if kind == "full":
        failed = state.get("full_attempts", 0)
        stop = f"ask the user, then `wf.py retry {slug}`"
        state["stage"] = "checks"
    else:
        active = [t for t in state["tasks"] if t["status"] == "progress" and not t["blocked"]]
        if len(active) != 1:
            raise WorkflowError("the quick check needs exactly one task in progress (and not blocked)")
        number, failed = active[0]["n"], active[0]["attempts"]
        stop = f"`wf.py task {slug} {number} block --reason ...`, ask the user, then start it again"
    # The first failure is not a fix attempt, so `limit` fixes means limit + 1 failures.
    if failed > limit:
        raise WorkflowError(f"still failing after {limit} fixes: {stop}")
    state["now"] = f"Running {kind} checks"
    ctx.store.save(state)

    log = ctx.store.folder(slug) / f"check-{kind}.log"
    with log.open("w", encoding="utf-8") as handle:
        code = subprocess.run([git_bash(), "-c", ctx.config.checks[kind]], cwd=cwd,
                              stdout=handle, stderr=subprocess.STDOUT).returncode

    state = ctx.store.load(slug)
    state["checks"] = {"kind": kind, "passed": code == 0, "at": now(), "sha": git.head(cwd)}
    state["now"] = f"{kind.title()} checks {'passed' if code == 0 else 'FAILED'}"
    failed += code != 0
    if number:
        task_of(state, number)["attempts"] = failed
    else:
        state["full_attempts"] = failed if code != 0 else 0
    ctx.store.save(state)
    print(state["now"])
    if code != 0:
        left = limit + 1 - failed
        print(f"failure {failed}: " + (f"{left} fix attempt(s) left" if left else f"no attempts left: {stop}"))
        print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-60:]))
        raise WorkflowError(f"full log: {log}")
