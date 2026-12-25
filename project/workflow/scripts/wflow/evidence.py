"""Evidence: how each acceptance criterion of a task was verified.

Format of the JSON file given to `wf.py evidence`:

  {"criteria": [{"criterion": "<exact text>", "tests": ["TestClass#test name"], "app": "", "other": ""}],
   "breaks":   [{"change": "price > 0 became price >= 0", "failed": "TestClass#test name"}],
   "no_breaks": "<reason>"}            (instead of "breaks", for a tests-only task with no rule to break)
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import git
from .errors import WorkflowError


def missing_tests(names: list[str], cwd: Path) -> list[str]:
    """The names ("TestClass#test name") that match no test in the Kotlin test sources."""
    sources = [(cwd / f).read_text(encoding="utf-8", errors="replace")
               for f in git.kotlin_files(cwd) if "test" in f.lower() and (cwd / f).is_file()]

    def exists(name: str) -> bool:
        cls, _, test = name.partition("#")
        if not cls or not test:
            return False
        in_class = re.compile(rf"\bclass\s+{re.escape(cls)}\b")
        function = re.compile(rf"\bfun\s+(`{re.escape(test)}`|{re.escape(test)})\s*\(")
        return any(in_class.search(s) and function.search(s) for s in sources)

    return [n for n in names if not exists(n)]


def require_tests_exist(task: dict, cwd: Path) -> None:
    """Every test named in the task's evidence must still exist (a review fix may rename one)."""
    evidence = task.get("evidence")
    if not evidence:  # a run from before evidence was required
        return
    names = [t for c in evidence["criteria"] for t in c.get("tests", [])]
    names += [b["failed"] for b in evidence.get("breaks", [])]
    missing = missing_tests(names, cwd)
    if missing:
        raise WorkflowError(f"task {task['n']}: no such test (use \"TestClass#test name\"): {missing}")


def validate(task: dict, evidence: dict) -> None:
    """Raise when the evidence does not cover the task's criteria."""
    entries = evidence.get("criteria", [])
    if [e.get("criterion") for e in entries] != task["criteria"]:
        raise WorkflowError("criteria must list the task's acceptance criteria, same text and order:\n"
                            + json.dumps(task["criteria"], indent=2, ensure_ascii=False))
    unproven = [e["criterion"] for e in entries if not (e.get("tests") or e.get("app") or e.get("other"))]
    if unproven:
        raise WorkflowError(f"criteria without `tests`, `app` or `other`: {unproven}")
    breaks = evidence.get("breaks", [])
    if any(not b.get("change") or not b.get("failed") for b in breaks):
        raise WorkflowError("each break needs `change` (what was broken) and `failed` (the test that caught it)")
    if task["mark"] == "tests-only" and not breaks and not evidence.get("no_breaks"):
        raise WorkflowError("a tests-only task needs `breaks`, or `no_breaks` with the reason")


def pull_request_sections(state: dict) -> str:
    """The pull request's app checklist, criteria table and breaks, from every task's evidence."""
    cell = lambda text: str(text).replace("|", "\\|").replace("\n", " ")
    steps, rows, breaks = [], [], []
    for task in state["tasks"]:
        evidence = task.get("evidence") or {}
        for entry in evidence.get("criteria", []):
            if entry.get("app"):
                steps.append(f"- [ ] {entry['app']}")
            proof = [f"`{t}`" for t in entry.get("tests", [])]
            proof += ["check in the app"] if entry.get("app") else []
            proof += [entry["other"]] if entry.get("other") else []
            rows.append(f"| {task['n']} | {cell(entry['criterion'])} | {cell('; '.join(proof))} |")
        breaks += [f"- {b['change']}: caught by `{b['failed']}`" for b in evidence.get("breaks", [])]
    text = ""
    if steps:
        text += "\n\n## Check in the app before merging\n\n" + "\n".join(dict.fromkeys(steps))
    if rows:
        text += ("\n\n## Acceptance criteria\n\n| Task | Criterion | Verified by |\n|---|---|---|\n"
                 + "\n".join(rows))
    if breaks:
        text += "\n\n## Code broken on purpose to test the tests\n\n" + "\n".join(breaks)
    return text
