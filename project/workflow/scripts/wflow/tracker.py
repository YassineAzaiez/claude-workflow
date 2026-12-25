"""The issue tracker and pull requests, behind one interface.

Commands talk to a `Tracker`. `GitHubTracker` uses the `gh` CLI; `NoTracker` does nothing and is
used when `"github": false` in config.json, so commands never ask "is GitHub on?".
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from . import git
from .errors import WorkflowError
from .shell import run

LABELS = {
    "workflow: feature": "5319e7",
    "status: in progress": "fbca04",
    "status: in review": "1d76db",
    "status: blocked": "d73a4a",
}
FEATURE_LABEL = "workflow: feature"


class Tracker(ABC):
    @abstractmethod
    def issue(self, number: int) -> dict:
        """{"title", "body", "state"} of an issue."""

    @abstractmethod
    def publish_spec(self, state: dict, text: str) -> int | None:
        """Put the spec on the feature's issue (create, describe or comment). Returns its number."""

    @abstractmethod
    def comment(self, issue: int, body: str) -> None: ...

    @abstractmethod
    def set_status(self, issue: int | None, label: str | None) -> None:
        """Move the issue's `status:` label. Best effort: the state file is the truth."""

    @abstractmethod
    def open_pull_request(self, state: dict, cwd: Path, body: str) -> dict:
        """Push the branch and create or update the pull request: {"number", "url", "state"}."""

    @abstractmethod
    def pull_request_state(self, number: int) -> str | None:
        """OPEN, MERGED or CLOSED."""

    @abstractmethod
    def close_issue(self, issue: int) -> None: ...


def _number(url: str) -> int:
    return int(url.strip().splitlines()[-1].rsplit("/", 1)[-1])


class GitHubTracker(Tracker):
    def __init__(self, root: Path):
        self.root = root

    def _gh(self, args: list[str]) -> str:
        return run(["gh", *args], self.root)

    def _gh_with_body(self, args: list[str], body: str) -> str:
        fd, tmp = tempfile.mkstemp(suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(body)
        try:
            return self._gh([*args, "--body-file", tmp])
        finally:
            os.unlink(tmp)

    def issue(self, number: int) -> dict:
        return json.loads(self._gh(["issue", "view", str(number), "--json", "title,body,state"]))

    def publish_spec(self, state: dict, text: str) -> int:
        for name, color in LABELS.items():
            self._gh(["label", "create", name, "--color", color, "--force"])
        issue = state["issue"]
        if not issue:
            return _number(self._gh_with_body(
                ["issue", "create", "--title", state["title"], "--label", FEATURE_LABEL], text))
        self._gh(["issue", "edit", str(issue), "--add-label", FEATURE_LABEL])
        if state.get("issue_mode") == "empty":
            self._gh_with_body(["issue", "edit", str(issue)], text)
        else:
            self._gh_with_body(["issue", "comment", str(issue)], "## Spec additions\n\n" + text)
        return issue

    def comment(self, issue: int, body: str) -> None:
        self._gh_with_body(["issue", "comment", str(issue)], body)

    def set_status(self, issue: int | None, label: str | None) -> None:
        if not issue:
            return
        args = ["issue", "edit", str(issue)]
        for name in LABELS:
            if name.startswith("status:") and name != label:
                args += ["--remove-label", name]
        if label:
            args += ["--add-label", label]
        try:
            self._gh(args)
        except WorkflowError as exc:
            print(f"warning: could not update issue #{issue}: {exc}", file=sys.stderr)

    def open_pull_request(self, state: dict, cwd: Path, body: str) -> dict:
        git.push(state["branch"], cwd)
        if state["pr"]:
            self._gh_with_body(["pr", "edit", str(state["pr"]["number"])], body)
            return state["pr"]
        url = self._gh_with_body(["pr", "create", "--base", state["base"], "--head", state["branch"],
                                  "--title", state["title"]], body).splitlines()[-1]
        return {"number": _number(url), "url": url, "state": "OPEN"}

    def pull_request_state(self, number: int) -> str:
        return json.loads(self._gh(["pr", "view", str(number), "--json", "state"]))["state"]

    def close_issue(self, issue: int) -> None:
        self._gh(["issue", "close", str(issue)])


class NoTracker(Tracker):
    """GitHub is off: nothing is created, labelled or pushed."""

    def issue(self, number: int) -> dict:
        raise WorkflowError('GitHub is off ("github": false in config.json): cannot read an issue')

    def publish_spec(self, state: dict, text: str) -> int | None:
        return None

    def comment(self, issue: int, body: str) -> None:
        pass

    def set_status(self, issue: int | None, label: str | None) -> None:
        pass

    def open_pull_request(self, state: dict, cwd: Path, body: str) -> dict:
        return {"number": None, "url": None, "state": "OPEN"}

    def pull_request_state(self, number: int) -> str | None:
        return None

    def close_issue(self, issue: int) -> None:
        pass
