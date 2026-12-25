"""The pull request text: the written body plus the sections the workflow generates."""
from __future__ import annotations

from .evidence import pull_request_sections


def _bugs_section(bugs: list[dict]) -> str:
    return "\n## Bugs found and fixed\n\n" + "\n".join(
        f"- **{b['title']}**" + (f" (task {b['task']})" if b.get("task") else "")
        + (f", Closes #{b['issue']}" if b.get("issue") else "")
        + (f": {b['fix']}" if b.get("fix") else "")
        + ("".join(f"\n  - test: `{t}`" for t in b["tests"]))
        for b in bugs) + "\n"


def compose(state: dict, written: str) -> str:
    """`written` is RUN/pr.md. Generated sections go before a closing attribution line."""
    body = written.rstrip()
    footer = ""
    if body.splitlines() and body.splitlines()[-1].startswith("🤖"):
        body, footer = body.rsplit("\n", 1)
    # "Closes #n" closes the issues on merge when the base branch is GitHub's default branch.
    issues = [n for n in [state["issue"], *(t.get("issue") for t in state["tasks"])] if n]
    body += pull_request_sections(state)
    body += "\n\n## Issues\n\n" + "\n".join(f"Closes #{n}" for n in issues) + "\n"
    if state.get("bugs"):
        body += _bugs_section(state["bugs"])
    if footer:
        body = body.rstrip() + "\n\n" + footer + "\n"
    return body
