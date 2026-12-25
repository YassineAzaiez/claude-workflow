"""Builds the argument parser from the registered commands and runs the chosen one."""
from __future__ import annotations

import argparse
import sys

from .commands import all_commands
from .context import Context
from .errors import WorkflowError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="wf.py", description="Deterministic half of /run-workflow: state, gates, branches, checks "
        "and GitHub. See .claude/workflow/COMMANDS.md for every command.")
    sub = parser.add_subparsers(dest="command", required=True)
    for command in all_commands():
        p = sub.add_parser(command.name, help=command.summary,
                           description=f"{command.summary}. {command.description}".strip())
        if command.takes_slug:
            p.add_argument("slug")
        command.configure(p)
        p.set_defaults(handler=command)
    return parser


def main(argv: list[str] | None = None) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    try:
        args.handler.run(args, Context.discover())
    except WorkflowError as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)
