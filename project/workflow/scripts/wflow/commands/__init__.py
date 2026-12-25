"""The commands, one module per phase of a run, in the order a run goes through them."""
from __future__ import annotations

from . import plan, setup, build, finish, view  # noqa: F401  (importing registers the commands)
from .base import REGISTRY, Command


def all_commands() -> list[Command]:
    return list(REGISTRY)
