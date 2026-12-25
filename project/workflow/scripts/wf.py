#!/usr/bin/env python3
"""Entry point of the workflow engine. Run `wf.py --help`; the code is in the `wflow` package.

State lives in the MAIN checkout under .claude/workflow/runs/<slug>/, so every git worktree shares it.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from wflow.cli import main  # noqa: E402

if __name__ == "__main__":
    main()
