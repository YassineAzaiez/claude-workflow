"""End-to-end tests of the gates, in a throwaway git repository (GitHub off).

Run:  python -m unittest discover -s .claude/workflow/tests -v

Each test starts a fresh repository with a copy of the scripts, then runs `wf.py` as a user would.
The stand-in checks pass unless a file named `bad` is committed.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
CONFIG = Path(__file__).resolve().parents[1] / "config.json"


class Repo:
    def __init__(self, folder: Path):
        self.dir = folder
        (folder / ".claude" / "workflow" / "runs").mkdir(parents=True)
        shutil.copytree(SCRIPTS, folder / ".claude" / "workflow" / "scripts",
                        ignore=shutil.ignore_patterns("__pycache__"))
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        config.update(github=False, checks={"quick": "test ! -f bad", "full": "test ! -f bad"})
        (folder / ".claude" / "workflow" / "config.json").write_text(json.dumps(config), encoding="utf-8")
        self.git("init", "-q", "-b", "dev")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.git("config", "core.autocrlf", "false")
        (folder / ".gitignore").write_text(".claude/\n", encoding="utf-8")
        self.commit("init")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.dir, capture_output=True, text=True).stdout

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)

    def write(self, name: str, text: str = "x\n") -> None:
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def wf(self, *args: str) -> tuple[bool, str]:
        proc = subprocess.run([sys.executable, str(self.dir / ".claude/workflow/scripts/wf.py"), *args],
                              cwd=self.dir, capture_output=True, text=True, encoding="utf-8")
        return proc.returncode == 0, proc.stdout + proc.stderr

    def ok(self, *args: str) -> str:
        passed, output = self.wf(*args)
        assert passed, f"wf {' '.join(args)} failed: {output}"
        return output

    def state(self, slug: str = "f") -> dict:
        return json.loads((self.dir / ".claude/workflow/runs" / slug / "state.json").read_text(encoding="utf-8"))

    def start_feature(self, tasks: list[dict]) -> None:
        self.write(".claude/tasks.json", json.dumps(tasks))
        self.ok("init", "f", "--title", "F")
        self.ok("tasks", "f", ".claude/tasks.json")
        self.ok("approve", "f")
        self.ok("branch", "f")


def task(title: str, mark: str = "tdd", criteria: list[str] | None = None) -> dict:
    return {"title": title, "mark": mark, "criteria": criteria or [f"{title} works"]}


def evidence(criteria: list[str], tests: str = "SomeTest#it works", **extra) -> str:
    return json.dumps({"criteria": [{"criterion": c, "tests": [tests]} for c in criteria], **extra})


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.repo = Repo(Path(self._tmp.name))

    def finish_task(self, n: int = 1, criteria: list[str] | None = None):
        """Start task n, commit, check, record evidence for a test that exists, mark done."""
        r = self.repo
        r.ok("task", "f", str(n), "start")
        r.write(f"src/commonMain/F{n}.kt")
        r.write(f"src/commonTest/SomeTest{n}.kt", f"class SomeTest{n} {{ @Test fun `it works`() {{}} }}\n")
        r.commit(f"task {n}")
        r.ok("check", "f", "--quick")
        r.write(".claude/e.json", evidence(criteria or [f"T{n} works"], f"SomeTest{n}#it works"))
        r.ok("evidence", "f", str(n), ".claude/e.json")
        r.ok("task", "f", str(n), "done", "--tests", "ok")


class TaskGates(WorkflowTest):
    def test_done_needs_a_passing_check_on_this_commit(self):
        r = self.repo
        r.start_feature([task("T1")])
        r.ok("task", "f", "1", "start")
        r.write("a"); r.commit("a")
        passed, out = r.wf("task", "f", "1", "done")
        self.assertFalse(passed); self.assertIn("checks have not passed", out)
        r.ok("check", "f", "--quick")
        r.write("b"); r.commit("b")  # a new commit invalidates the check
        passed, out = r.wf("task", "f", "1", "done")
        self.assertFalse(passed); self.assertIn("checks have not passed", out)

    def test_done_needs_evidence(self):
        r = self.repo
        r.start_feature([task("T1")])
        r.ok("task", "f", "1", "start")
        r.write("a"); r.commit("a"); r.ok("check", "f", "--quick")
        passed, out = r.wf("task", "f", "1", "done")
        self.assertFalse(passed); self.assertIn("no evidence", out)

    def test_quick_failures_are_counted_and_stop(self):
        r = self.repo
        r.start_feature([task("T1")])
        r.ok("task", "f", "1", "start")
        r.write("bad"); r.commit("bad")
        for failure in range(1, 5):  # max_attempts=3 fixes = 4 failures
            passed, out = r.wf("check", "f", "--quick")
            self.assertFalse(passed)
            self.assertIn(f"failure {failure}", out)
        passed, out = r.wf("check", "f", "--quick")
        self.assertFalse(passed); self.assertIn("still failing after 3 fixes", out)

    def test_blocked_task_cannot_be_checked_and_restart_gives_new_attempts(self):
        r = self.repo
        r.start_feature([task("T1")])
        r.ok("task", "f", "1", "start")
        r.write("bad"); r.commit("bad"); r.wf("check", "f", "--quick")
        r.ok("task", "f", "1", "block", "--reason", "stuck")
        passed, out = r.wf("check", "f", "--quick")
        self.assertFalse(passed); self.assertIn("exactly one task", out)
        r.ok("task", "f", "1", "start")
        self.assertEqual(r.state()["tasks"][0]["attempts"], 0)

    def test_a_task_waits_for_the_tasks_it_depends_on(self):
        r = self.repo
        second = task("T2"); second["blocked_by"] = [1]
        r.start_feature([task("T1"), second])
        passed, out = r.wf("task", "f", "2", "start")
        self.assertFalse(passed); self.assertIn("waits for [1]", out)


class EvidenceGate(WorkflowTest):
    def record(self, text: str, n: int = 1):
        self.repo.write(".claude/e.json", text)
        return self.repo.wf("evidence", "f", str(n), ".claude/e.json")

    def setUp(self):
        super().setUp()
        self.repo.start_feature([task("T1", "tests-only", ["price above 0", "photo | shown"])])
        self.repo.ok("task", "f", "1", "start")
        self.repo.write("src/commonTest/PriceTest.kt", "class PriceTest { @Test fun `zero is invalid`() {} }\n")
        self.repo.commit("tests")

    def test_criteria_must_match_the_task(self):
        passed, out = self.record(evidence(["price above 0"], "PriceTest#zero is invalid"))
        self.assertFalse(passed); self.assertIn("same text and order", out)

    def test_every_criterion_needs_proof(self):
        text = json.dumps({"criteria": [{"criterion": "price above 0", "tests": ["PriceTest#zero is invalid"]},
                                        {"criterion": "photo | shown"}]})
        passed, out = self.record(text)
        self.assertFalse(passed); self.assertIn("without `tests`, `app` or `other`", out)

    def test_tests_only_needs_breaks_or_a_reason(self):
        passed, out = self.record(evidence(["price above 0", "photo | shown"], "PriceTest#zero is invalid"))
        self.assertFalse(passed); self.assertIn("tests-only task needs `breaks`", out)

    def test_named_tests_must_exist(self):
        passed, out = self.record(evidence(["price above 0", "photo | shown"], "PriceTest#nope",
                                           no_breaks="moving tests"))
        self.assertFalse(passed); self.assertIn("no such test", out)

    def test_accepted_with_breaks(self):
        text = evidence(["price above 0", "photo | shown"], "PriceTest#zero is invalid",
                        breaks=[{"change": "price > 0 became price >= 0", "failed": "PriceTest#zero is invalid"}])
        passed, out = self.record(text)
        self.assertTrue(passed, out); self.assertIn("2 criteria covered, 1 break(s) caught", out)

    def test_pull_request_sections(self):
        sys.path.insert(0, str(SCRIPTS))
        from wflow.evidence import pull_request_sections
        state = {"tasks": [{"n": 1, "evidence": {
            "criteria": [{"criterion": "photo | shown", "tests": [], "app": "Add a photo: it appears"}],
            "breaks": [{"change": "flip", "failed": "PriceTest#x"}]}}]}
        text = pull_request_sections(state)
        self.assertIn("- [ ] Add a photo: it appears", text)
        self.assertIn("photo \\| shown", text)
        self.assertIn("flip: caught by `PriceTest#x`", text)


class FullCheckReviewAndPullRequest(WorkflowTest):
    def setUp(self):
        super().setUp()
        self.repo.start_feature([task("T1")])
        self.finish_task(1, ["T1 works"])
        self.repo.write(".claude/pr.md", "body\n")

    def test_full_check_failures_stop_until_retry(self):
        r = self.repo
        r.write("bad"); r.commit("bad")
        for _ in range(4):
            self.assertFalse(r.wf("check", "f")[0])
        passed, out = r.wf("check", "f")
        self.assertFalse(passed); self.assertIn("wf.py retry f", out)
        r.ok("retry", "f")
        self.assertEqual(r.state()["full_attempts"], 0)

    def test_review_needs_a_full_check_on_head(self):
        passed, out = self.repo.wf("review", "f", "--found", "1", "--summary", "early")
        self.assertFalse(passed); self.assertIn("full checks have not passed", out)

    def test_pr_needs_a_review_and_a_full_check_after_review_fixes(self):
        r = self.repo
        r.ok("check", "f")
        passed, out = r.wf("pr", "f", "--body-file", ".claude/pr.md")
        self.assertFalse(passed); self.assertIn("no code review", out)
        r.ok("review", "f", "--found", "1", "--summary", "one")
        r.write("fix"); r.commit("review fix")
        passed, out = r.wf("pr", "f", "--body-file", ".claude/pr.md")
        self.assertFalse(passed); self.assertIn("full checks have not passed", out)
        r.ok("check", "f")
        self.assertIn("github disabled", r.ok("pr", "f", "--body-file", ".claude/pr.md"))

    def test_a_new_task_clears_the_review(self):
        r = self.repo
        r.ok("check", "f"); r.ok("review", "f", "--found", "0", "--summary", "none")
        r.write(".claude/t.json", json.dumps(task("T2")))
        r.ok("add-task", "f", ".claude/t.json")
        r.ok("task", "f", "2", "start")
        self.assertIsNone(r.state()["review"])

    def test_a_rewritten_commit_needs_a_new_review(self):
        r = self.repo
        r.ok("check", "f"); r.ok("review", "f", "--found", "0", "--summary", "none")
        r.git("commit", "-q", "--amend", "-m", "rewritten")
        r.ok("check", "f")
        passed, out = r.wf("pr", "f", "--body-file", ".claude/pr.md")
        self.assertFalse(passed); self.assertIn("no longer on this branch", out)


class Setup(WorkflowTest):
    def test_worktree_branch(self):
        r = self.repo
        r.write(".claude/tasks.json", json.dumps([task("T1")]))
        r.ok("init", "f", "--title", "F"); r.ok("tasks", "f", ".claude/tasks.json"); r.ok("approve", "f")
        out = r.ok("branch", "f", "--worktree").strip().splitlines()[-1]
        self.addCleanup(lambda: shutil.rmtree(out, ignore_errors=True))
        self.assertEqual(Path(out).name, "f")
        self.assertEqual(r.state()["worktree"], out)
        self.assertEqual(r.state()["branch"], "feature/f")

    def test_a_second_feature_gets_its_own_folder_automatically(self):
        r = self.repo
        r.start_feature([task("T1")])  # feature "f" now uses the main checkout
        r.write(".claude/tasks2.json", json.dumps([task("T2")]))
        r.ok("init", "g", "--title", "G"); r.ok("tasks", "g", ".claude/tasks2.json"); r.ok("approve", "g")
        out = r.ok("branch", "g")  # no --worktree
        self.assertIn("f is still using the main checkout", out)
        folder = out.strip().splitlines()[-1]
        self.addCleanup(lambda: shutil.rmtree(folder, ignore_errors=True))
        self.assertEqual(Path(folder).name, "g")
        self.assertEqual(r.git("branch", "--show-current").strip(), "feature/f")  # the first one is untouched
        r.write("only-in-f"); r.commit("work on f")  # f moves ahead of dev...
        r2 = r.git("rev-parse", "feature/g").strip()
        self.assertEqual(r2, r.git("rev-parse", "dev").strip())  # ...but g started from dev, not from f
        self.assertEqual(r.state("g")["worktree"], folder)

    def test_help_lists_every_command(self):
        out = self.repo.ok("--help")
        for name in ("init", "tasks", "add-task", "approve", "publish", "branch", "task", "evidence",
                     "bug", "note", "check", "retry", "review", "pr", "sync", "show", "list"):
            self.assertIn(name, out)


if __name__ == "__main__":
    unittest.main()
