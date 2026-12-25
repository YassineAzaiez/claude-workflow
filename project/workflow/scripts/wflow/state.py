"""The shape of a new run's state file."""
from __future__ import annotations

from .clock import now

# What the spec must hold, by how much the feature's issue already says. Shown by `wf.py init`.
SPEC_MODES = {
    "new": "no issue yet: write a full spec; publish creates the issue from it",
    "empty": "the issue has no description: write a full spec; publish puts it on the issue",
    "described": "the issue is described (see issue.md): write only clarifications, uncovered points "
                 "and hidden scenarios; publish posts them as a comment on the issue",
}


def new_run(slug: str, title: str, request: str | None, grill: bool, base: str,
            issue: int | None, issue_mode: str) -> dict:
    return {
        "slug": slug, "title": title, "request": request or title, "grill": grill,
        "stage": "planning", "approved_at": None, "created_at": now(), "updated_at": now(),
        "finished_at": None, "sessions": [], "branch": None, "worktree": None,
        "base": base, "issue": issue, "issue_mode": issue_mode,
        "spec_posted": False, "pr": None, "now": "Planning", "checks": None,
        "full_attempts": 0, "review": None, "tasks": [], "bugs": [],
    }
