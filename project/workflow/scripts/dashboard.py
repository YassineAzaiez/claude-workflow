#!/usr/bin/env python3
"""Local Kanban dashboard for /run-workflow. Usage: dashboard.py [--port 8787] [--no-open]

Reads every run's state file plus the Claude Code session logs (for tokens), and
serves them on 127.0.0.1 only. Once a minute it also runs `wf.py sync`, which
closes the issues of any pull request you have merged. The code is in the `wfdash` package.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wflow.context import Context  # noqa: E402
from wfdash.server import serve  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--no-open", action="store_true")
    args = parser.parse_args()
    serve(Context.discover(), args.port, not args.no_open)


if __name__ == "__main__":
    main()
