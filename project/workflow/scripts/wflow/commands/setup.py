"""Phase 2, setup: put the spec on the issue and create the feature branch."""
from __future__ import annotations

import shutil

from .. import git
from ..errors import WorkflowError
from ..gates import require_committed
from ..tasks import checklist
from .base import Command, register


@register
class Publish(Command):
    name = "publish"
    summary = "create the feature issue, or post the spec on the existing one"
    description = "Needs approval. Does nothing the second time (spec_posted) or when GitHub is off."

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        if not state["approved_at"]:
            raise WorkflowError("the tasks are not approved: ask the user, then `wf.py approve`")
        if not state.get("spec_posted"):
            spec = ctx.store.folder(a.slug) / "spec.md"
            text = (spec.read_text(encoding="utf-8") if spec.exists() else state["request"]).rstrip()
            issue = ctx.tracker.publish_spec(state, text + "\n\n" + checklist(state))
            if issue is not None:
                state["issue"], state["spec_posted"] = issue, True
                ctx.store.save(state)
        print(f"feature issue: #{state['issue']}")


@register
class Branch(Command):
    name = "branch"
    summary = "create the feature branch"
    description = ("From origin/<base> (or <base> without a remote). Without --worktree it switches the "
                   "main checkout and needs a clean tree; with it, makes a separate folder and copies "
                   "the files named in config.json. If another unmerged run already uses the main "
                   "checkout, a worktree is used automatically. Prints the folder to work in.")

    def configure(self, p):
        p.add_argument("--worktree", action="store_true")

    def run(self, a, ctx):
        state = ctx.store.load(a.slug)
        if not state["approved_at"]:
            raise WorkflowError("the tasks are not approved yet")
        cfg, root = ctx.config, ctx.root
        base, branch = state["base"], cfg.branch_prefix + state["slug"]
        remote = git.has_remote(root)
        if remote:
            git.fetch(root)
        start = f"origin/{base}" if remote else base
        exists = git.branch_exists(branch, root)

        busy = ctx.store.using_main_checkout(state["slug"])
        use_worktree = a.worktree or bool(busy)
        if busy and not a.worktree:
            print(f"note: {', '.join(busy)} is still using the main checkout, so this feature "
                  f"gets its own folder (a worktree)")

        if use_worktree:
            target = root.parent / f"{root.name}-worktrees" / state["slug"]
            if not target.exists():
                git.add_worktree(target, branch, root, None if exists else start)
            for name in cfg.worktree_files:
                if (root / name).is_file():
                    (target / name).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(root / name, target / name)
            for name in cfg.worktree_dirs:
                if (root / name).is_dir():
                    shutil.copytree(root / name, target / name, dirs_exist_ok=True)
            state["worktree"] = str(target)
        else:
            require_committed(root)
            git.switch(branch, root, None if exists else start)

        state["branch"], state["stage"], state["now"] = branch, "building", "Branch ready"
        ctx.store.save(state)
        ctx.tracker.set_status(state["issue"], "status: in progress")
        print(ctx.work_dir(state))
