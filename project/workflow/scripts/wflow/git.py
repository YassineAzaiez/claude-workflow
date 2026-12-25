"""Every git call the workflow makes. Each function takes the folder to run in."""
from __future__ import annotations

from pathlib import Path

from .shell import run


def common_root(here: Path) -> Path:
    """The main checkout, also when `here` is inside a worktree."""
    common = run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"], here)
    return Path(common).parent


def head(cwd: Path) -> str:
    return run(["git", "rev-parse", "HEAD"], cwd)


def current_branch(cwd: Path) -> str:
    return run(["git", "branch", "--show-current"], cwd)


def has_uncommitted_changes(cwd: Path) -> bool:
    return bool(run(["git", "status", "--porcelain"], cwd))


def commits_since(sha: str, cwd: Path) -> list[str]:
    """Oldest first."""
    return run(["git", "rev-list", "--reverse", f"{sha}..HEAD"], cwd).split()


def reachable_commits(cwd: Path) -> list[str]:
    return run(["git", "rev-list", "HEAD"], cwd).split()


def shortstat_since(sha: str, cwd: Path) -> str:
    return run(["git", "diff", "--shortstat", f"{sha}..HEAD"], cwd)


def has_remote(cwd: Path) -> bool:
    return bool(run(["git", "remote"], cwd))


def fetch(cwd: Path) -> None:
    run(["git", "fetch", "origin"], cwd)


def branch_exists(branch: str, cwd: Path) -> bool:
    return bool(run(["git", "branch", "--list", branch], cwd))


def switch(branch: str, cwd: Path, create_from: str | None = None) -> None:
    if create_from:
        run(["git", "switch", "--no-track", "-c", branch, create_from], cwd)
    else:
        run(["git", "switch", branch], cwd)


def add_worktree(target: Path, branch: str, cwd: Path, create_from: str | None = None) -> None:
    command = ["git", "worktree", "add", str(target)]
    command += ["--no-track", "-b", branch, create_from] if create_from else [branch]
    run(command, cwd)


def remove_worktree(target: str, cwd: Path) -> None:
    """No --force: a worktree with uncommitted work is kept (this raises)."""
    run(["git", "worktree", "remove", target], cwd)


def push(branch: str, cwd: Path) -> None:
    run(["git", "push", "-u", "origin", branch], cwd)


def kotlin_files(cwd: Path) -> list[str]:
    """Tracked and new (not ignored) *.kt files."""
    listed = run(["git", "-c", "core.quotepath=off", "ls-files", "--cached", "--others",
                  "--exclude-standard", "*.kt"], cwd)
    return sorted(set(listed.splitlines()))
