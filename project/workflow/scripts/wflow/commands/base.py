"""What a command is, and how commands register themselves.

To add a command: write a class that extends `Command` in the module of its phase and put
`@register` above it. Nothing else changes: `cli.py` builds the parser from the registry.
"""
from __future__ import annotations

import argparse
from abc import ABC, abstractmethod

from ..context import Context

REGISTRY: list["Command"] = []


class Command(ABC):
    name: str                 # what the user types after wf.py
    summary: str              # one line, shown in `wf.py --help`
    description: str = ""     # more, shown in `wf.py <name> --help`
    takes_slug = True         # most commands act on one run, named first

    def configure(self, parser: argparse.ArgumentParser) -> None:
        """Add this command's own arguments."""

    @abstractmethod
    def run(self, args: argparse.Namespace, ctx: Context) -> None: ...


def register(cls: type[Command]) -> type[Command]:
    REGISTRY.append(cls())
    return cls
