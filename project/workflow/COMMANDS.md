# `wf.py` command reference

`WF` below means `python .claude/workflow/scripts/wf.py`. Run it from the checkout you work in. Every command except `sync` and `list` starts with the run's `<slug>`.

`wf.py` owns the state (`runs/<slug>/state.json`), the gates and GitHub. The agent never edits the state file or runs `gh` for the workflow: it calls `WF`, and `WF` refuses when a rule is not met. The error message always says what to do.

## Where each command runs

The steps are those of `.claude/skills/run-workflow/SKILL.md`.

| Step | Commands, in order |
|---|---|
| 0 Preflight | `sync`, `list`, `init` (resume: `show`) |
| 1 Spec | none |
| 2 Tasks | `tasks`, `approve` |
| 3 Setup | `publish`, `branch` |
| 4 Build (per task) | `task … start`, `check --quick`, `evidence`, `task … done` (also `bug`, `note`, `task … block`) |
| 5 Checks | `check`, `retry` |
| 6 Code review | `review` |
| 7 Pull request | `pr` |
| After the PR | `add-task` (requested changes), then steps 4 to 7 again |
| After the merge | `sync` (also run by the dashboard every minute) |

```
init → tasks → approve → publish → branch
         → [ task start → commit → check --quick → evidence → task done ] × each task
         → check → review → (fix, check again) → pr → [merge by the user] → sync
```

## Gates at a glance

| To do this | The workflow requires |
|---|---|
| `task … start` | branch exists and is checked out, tree clean, the tasks it waits for are finished |
| `check` (any) | branch checked out, tree clean (the result is saved for that commit) |
| `check --quick` | exactly one task in `progress`, not blocked |
| `task … done` | at least one commit, a passing check on this exact commit, evidence recorded, named tests exist |
| `review` | tree clean, every task finished, a **full** check passed on this commit |
| `pr` | the same as `review`, plus a review on a commit still in the branch, and every named test still exists |

A check result belongs to one commit. A new commit (or an amend) makes it stale, so the check runs again.

---

## Planning

### `init <slug>`
Starts a run: creates `runs/<slug>/state.json`.

| Option | Meaning |
|---|---|
| `--title "<text>"` | the feature's title. Needed unless `--issue` gives it |
| `--issue <n>` | the feature's existing GitHub issue. Its title and body are copied to `issue.md` |
| `--request "<text>"` | the user's original words, kept on the card |
| `--grill` | records that the user chose to be grilled first |

- **When:** step 0, once per feature, after `list` shows no run for it.
- **Not when:** the run exists (it refuses: resume with `show` instead). A closed issue is refused too.
- **Prints:** the run folder (`RUN`) and the spec mode: `new` (no issue, write a full spec), `empty` (issue without description, full spec) or `described` (write only clarifications, uncovered points and hidden scenarios).
- **Needs GitHub** only for `--issue`.

### `tasks <slug> <file>`
Loads the task list from JSON, replacing any earlier list. Each task: `title`, `mark` (`tdd`, `no-tdd`, `tests-only`), `criteria` (at least one), optional `description` and `blocked_by` (earlier task numbers only).

- **When:** step 2, after writing `RUN/tasks.json`. Run it again after each change the user asks for.
- **Not when:** the tasks are approved. Use `add-task`.
- **Prints** the numbered list. Sets the stage to "approval".

### `add-task <slug> <file>`
Adds one task or a list after approval. All or nothing: one invalid task stops the whole file.

- **When:** the user asks for changes after the PR is open, or work is found that needs a new task. Write it to `RUN/added-tasks.json`, then steps 4 to 7 again.
- **Effect:** reopens the run (`finished_at` cleared) and comments the new tasks on the issue. The new task also clears the review when it starts.

### `approve <slug>`
Records that the user approved the tasks.

- **When:** only after the user says yes to "OK to start?". Never on the agent's own judgment.
- **Needs:** at least one task. `publish` and `branch` refuse without it.

## Setup

### `publish <slug>`
Puts the spec on the feature's issue. Creates the issue when there is none; writes the spec as its description when the issue is empty; otherwise comments it ("Spec additions"). Creates the GitHub labels, and adds the task list.

- **When:** step 3, once, after `approve`.
- **Does nothing** the second time (`spec_posted`), or when GitHub is off.

### `branch <slug> [--worktree]`
Creates the feature branch `feature/<slug>` from `origin/<base>` (from `<base>` when there is no remote).

| Option | Meaning |
|---|---|
| (none) | switches the main checkout to the branch. Needs a clean tree. Becomes a worktree by itself when another unmerged run already uses the main checkout |
| `--worktree` | makes a separate folder (`<project>-worktrees/<slug>`) and copies the files and folders listed in `config.json`. Use it for a second feature in parallel |

- **When:** step 3, after `publish`. **Prints** the folder to work in: with a worktree, do every edit and command there.
- **Not when:** tasks are not approved. Moves the issue label to "in progress".
- **Automatic worktree:** when another unmerged run has its branch in the main checkout, it uses a worktree for this feature without `--worktree`, and prints a note. The other feature is not disturbed.

## Building

### `task <slug> <n> start|done|block`

| Action | What it does | Needs |
|---|---|---|
| `start` | marks the task `progress`, remembers the start commit, clears any earlier review. After a block, resets its attempts | branch checked out, clean tree, the tasks in `blocked_by` finished |
| `done [--tests "<result>"]` | marks it `review`, records its commits and diff size, `--tests` is the short result shown on the card | a commit, a passing check on this commit, evidence recorded, the named tests exist |
| `block --reason "<why>"` | marks it blocked and moves the issue to "blocked" | `--reason` |

- **When:** `start` and `done` bracket each task in step 4. `block` when the quick check runs out of attempts: then ask the user, and `start` again after their answer.
- **Not when:** `done` right after code changes without a new check (it refuses).

### `check <slug> [--quick]`
Runs the project's checks (from `config.json`) on the committed tree and records pass or fail **for that commit**.

| Option | Meaning |
|---|---|
| `--quick` | the quick check, for the task in progress. Needs exactly one task in `progress`, not blocked |
| (none) | the full check: code style, lint, code smells, architecture rules, tests, compilation |

- **When:** `--quick` after committing a task (step 4); the full check in step 5, and again after any review fix.
- **Counts failures:** the first failure is not a fix attempt, so `max_attempts: 3` means 4 failures. Quick failures count per task; full failures count for the run and reset on a pass. After the limit it refuses: for a task, `block` it and ask the user; for the full check, ask, then `retry`.
- **Prints** how many fix attempts are left and the last 60 log lines. The whole log is in `runs/<slug>/check-<kind>.log`.
- **Not for** the "red" step of `tdd` (a test that must fail): run Gradle directly, or the failure is counted.

### `evidence <slug> <n> <file>`
Records how each acceptance criterion of task `n` was verified. Format in `wflow/evidence.py`:

```json
{"criteria": [{"criterion": "<exact text>", "tests": ["TestClass#test name"], "app": "", "other": ""}],
 "breaks": [{"change": "price > 0 became price >= 0", "failed": "TestClass#test name"}],
 "no_breaks": "<reason>"}
```

- **Checks:** the criteria are the task's, same text and order; each has `tests`, `app` (a step for the user) or `other`; a `tests-only` task has `breaks` or `no_breaks`; every named test exists in the Kotlin test sources.
- **When:** step 4, after the quick check passes and before `task done`. Write the file again for each task. Also again when a review fix renames a test.
- **Feeds** the pull request: the "Check in the app" list, the criteria table and the breaks.

### `bug <slug> --title … --fix … [--task <n>] [--issue <n>] [--test <name> …]`
Records a bug found and fixed while building the feature, for the PR's "Bugs found and fixed" list.

- **When:** after committing the failing test and the fix together. `--test` is repeatable (`TestClass#test name`). `--issue` closes an existing issue after the merge.
- **Not when:** the bug has its own issue and run (reported by QA or users): that is a separate `/run-workflow #<issue>`. A bug found in the feature gets no issue.

### `note <slug> "<text>"`
Sets the "now" line on the dashboard.

- **When:** before a long step (a full check, a review) so the board shows what is happening.

### `retry <slug>`
Resets the failure count of the **full** check.

- **When:** only after the user says to go on, when `check` refused ("still failing after N fixes").
- **Not when:** to get around the limit on your own.

## Finishing

### `review <slug> --found <n> --summary "<line>"`
Records the code review of the branch (`kmp-code-review` ran first).

- **When:** step 6, once the full check passed. Record it **before** fixing anything, with the real number of findings.
- **Needs:** clean tree, every task finished, a full check passed on this commit. `--found` cannot be negative.
- **Later:** commits after it are the review's fixes. A new task clears it, and `pr` then asks for a new review.

### `pr <slug> --body-file <file>`
Pushes the branch and opens the pull request, or updates it when open.

- **When:** step 7, with `RUN/pr.md` written.
- **Needs:** every task finished, a full check passed on this commit, a review whose commit is still in the branch, every named test still existing.
- **Adds** to your text: the evidence sections, "Issues" (`Closes #n`) and "Bugs found and fixed". A closing 🤖 attribution line stays last. Moves the issue to "in review".
- **GitHub off:** nothing is pushed or opened; the stage still moves to "pr".

### `sync [<slug>]`
Looks at the runs whose PR is open. For each merged one: closes its issues, marks its tasks done, deletes the run's working files (keeping `state.json`) and removes its worktree.

- **When:** step 0 of the next run, and after the user says they merged. The dashboard also runs it every minute.
- **Safe to run any time:** it skips runs that are not merged. A worktree with uncommitted work is kept.

## Looking

### `show <slug>`
Prints the whole `state.json`. **Use it to resume** (`--resume <slug>`): it says which tasks are done, what was checked and reviewed.

### `list`
One line per run: slug, stage, finished/total tasks, **where it works** (`main checkout`, a worktree folder, or `-` before the branch exists), the "now" line. **Use it** in step 0 to see whether the feature already has a run, and which other features are unmerged (they are the ones `merged` is not shown for).

---

## Run stages

`planning` → `approval` (tasks loaded) → `building` (branch ready, tasks in progress) → `checks` (full check running) → `pr` (pull request open) → `merged`.

## Adding a command

Write a class that extends `Command` in the module of its phase (`wflow/commands/`) and put `@register` above it. The parser and `--help` are built from the registry. If it reads or changes a gate rule, put the rule in `wflow/gates.py` and add a test in `tests/test_workflow.py`.
