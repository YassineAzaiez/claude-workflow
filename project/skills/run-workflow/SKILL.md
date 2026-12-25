---
name: run-workflow
description: Take one feature from request to pull request, with GitHub issues, a feature branch, checks and a live dashboard.
argument-hint: "[--grill-first | --no-grill] [--worktree] <feature | #issue>  |  --resume <slug>  |  --dashboard"
disable-model-invocation: true
---

# Run Workflow

Arguments: $ARGUMENTS

`WF` below means `python .claude/workflow/scripts/wf.py` (`python3` where `python` is missing). Run it from the checkout you are working in. It owns the state, the gates and GitHub; change them only through it. When it refuses, fix the cause it names.

Every command, its options, and when to use it: `.claude/workflow/COMMANDS.md`.

Project values (base branch, check commands, prices) are in `.claude/workflow/config.json` of the main checkout. Runs live in `.claude/workflow/runs/`.

The user is asked at exactly these points: which issue, when several could match; whether to grill first, and the grill questions; approval of the tasks; a blocked task, or full checks that keep failing; a review fix that is large or changes behaviour; and the merge. Do everything else without asking.

- `--dashboard`: start the dashboard (step 0.2) and stop there.
- `--resume <slug>`: run `WF show <slug>`, say where it stopped, and continue from the first unfinished step. Reuse what is on disk.
- Grilling is on by default, but the user chooses: step 0.4 asks "grill first, or skip?". `--grill-first` grills without asking; `--no-grill` skips without asking.
- Another feature may be running: step 0.1 tells the user, and `WF branch` gives this one its own folder.

## 0. Preflight

1. `WF sync` (moves merged runs to Done and closes their issues), then `WF list`. If a run for this feature exists, resume it instead of starting another. If other runs are not merged yet, say which, and that this feature will work in its own folder (`WF branch` does that by itself when the main checkout is taken). Check `git status` is clean, and `gh auth status` when `github` is on.
2. Start `python .claude/workflow/scripts/dashboard.py` in the background with a 7200000 ms timeout, and give the user the URL.
3. Find the feature's issue. There is one issue per feature, and a new one is created only when none exists.
   - The request names an issue (`#12` or a link): use it.
   - Otherwise search the open issues: `gh issue list --state open --search "<key words>" --json number,title,body`. One clear match: use it and say which. Several possible matches: ask the user which one, or none. No match: there is no issue yet.
4. Decide on grilling, unless the user gave `--grill-first` or `--no-grill`. Ask: "Grill you about this feature first (questions until we agree on what to build), or skip to the spec?" Give your recommendation: grill when the feature is large, unclear or risky, skip when it is small and clear. Wait for the answer.
5. Pick a short kebab-case slug, then `WF init <slug> --issue <n>` when there is an issue, or `WF init <slug> --title "<title>"` when there is none. Add `--request "<request>"`, and `--grill` when the user chose to be grilled. It prints the run folder (`RUN` below) and the spec mode.

Done when the run folder exists and the user has the URL.

## 1. Spec (always)

If the user chose to be grilled, first call the Skill tool with `grilling` on the feature and wait until the user confirms a shared understanding. Either way, read the code the feature touches.

Every run writes `RUN/spec.md`, and the user reviews it together with the tasks. What it holds depends on the spec mode `WF init` printed:

- **No issue, or an issue without a description:** a full spec. Read `~/.claude/skills/to-spec/SKILL.md` and use its template. `WF publish` creates the issue from it, or puts it on the empty issue.
- **An issue with a description** (`RUN/issue.md`): take the issue as given and do not repeat it. Write only what it leaves open:
  - **Clarifications**: each vague point, and the reading you chose.
  - **Uncovered points**: behaviour, states or layers the issue does not mention.
  - **Hidden scenarios**: edge cases, errors, empty and loading states, concurrency, process death, platform differences.
  - **Out of scope**, when the issue could be read more widely.

  `WF publish` posts it as a comment on the issue.

## 2. Tasks

Read `~/.claude/skills/to-tickets/SKILL.md` and follow its steps 1 to 4 on `RUN/spec.md` (and `RUN/issue.md` when it exists); its "tickets" are the tasks here. Only these points differ:

- **Skip its step 5 and its templates.** Nothing is published per task: the feature has one issue, and the tasks go in `RUN/tasks.json`. Ignore its tracker, triage labels and `/setup-matt-pocock-skills`.
- **Blocking edges:** list direct blockers only; drop an edge that another blocker already implies.
- **Wide refactors:** no integration branch. Every task must pass the checks alone, so merge batches that cannot into one task.
- **Each task also gets a `mark`:** `tdd` for new logic (ViewModel, mapper, repository, use case) and bug fixes; `no-tdd` for layout, theming, Gradle and docs; `tests-only` for tests of behaviour that already exists.
- **Each of its `criteria`** is a single behaviour that a test, or a step in the app, can confirm.

`RUN/tasks.json` is a list in dependency order (blockers first) of

```json
{"title": "", "description": "what it delivers, from the user's view", "mark": "tdd", "criteria": [""], "blocked_by": []}
```

Load it with `WF tasks <slug> RUN/tasks.json` before the skill's quiz (step 4). In the quiz, also give the path of `RUN/spec.md`, show each task's mark and criteria, and end with "OK to start?". Apply changes and reload until the user approves, then `WF approve <slug>`.

## 3. Setup

`WF publish <slug>` (the one feature issue; tasks get no issues of their own), then `WF branch <slug>` (add `--worktree` with the flag; it is used automatically when another unmerged feature has the main checkout). It prints the work folder; with a worktree, do all edits and commands there.

## 4. Build, one task at a time

For each task, in order:

1. `WF task <slug> <n> start`.
2. Load the project skills that match what you will touch, plus `kotlin-solid`.
3. By mark:
   - `tdd`: call the Skill tool with `tdd`. The acceptance criteria are the agreed behaviour to test.
   - `no-tdd`: implement.
   - `tests-only`: test the current behaviour.

   A bug found while working on the feature is fixed in the same feature, in any mark, `tests-only` included. It gets no issue of its own. Keep the test with the correct expectation and see it fail, then fix the production code until it passes; commit the test and the fix together (`fix(<scope>): ...`). Then `WF bug <slug> --title "<what was wrong>" --fix "<what changed>" --task <n> --test "<TestClass>#<test name>"`, so the pull request lists it. Add `--issue <n>` when the bug already has an issue: it is closed after the merge. When the fix is large or changes behaviour the user would notice, block the task and ask first.

   Bugs reported by QA or users are not part of a feature: each has its own issue, and its own run (`/run-workflow #<bug issue>`, `tdd`).
4. Commit with the `git-commit` skill's message rules, on the feature branch. Stop there: pushing happens in step 7.
5. `WF check <slug> --quick`. It runs on the commit and counts its own failures, so run the red step of `tdd` with Gradle directly. On failure: fix the cause, amend the task's own last commit (it is not pushed yet), and check again. When no attempts are left: `WF task <slug> <n> block --reason "..."`, then ask the user. After their answer, `WF task <slug> <n> start` gives new attempts.
6. `tests-only` tasks: test the tests. These tests passed the first time, so nothing has shown yet that they can fail. For the one to three most important rules of the task:
   1. Change the production code so the rule is wrong (flip a condition, move a limit, skip a call).
   2. Run that test class with Gradle. A test must fail because of the rule; a compile error does not count.
   3. `git restore` the file.

   When nothing fails, the rule is not protected: add the missing test, amend the commit, and repeat step 5. Never commit a broken version.
7. Write `RUN/evidence.json` (replace its content for each task), then `WF evidence <slug> <n> RUN/evidence.json`:

   ```json
   {"criteria": [{"criterion": "<exact text from the task>", "tests": ["TestClass#test name"], "app": "", "other": ""}],
    "breaks": [{"change": "price > 0 became price >= 0", "failed": "TestClass#test name"}]}
   ```

   Every criterion needs at least one of:
   - `tests`: the tests that would fail if the criterion were broken. Prefer this.
   - `app`: one step for the user to do in the app and what they should see, for what unit tests cannot show (layout, real Firebase, platform behaviour). It becomes a checkbox in the pull request.
   - `other`: how it was verified, for Gradle and docs work.

   A criterion that logic could cover but has no test: write the test, do not move it to `app`. `breaks` is for `tests-only` tasks, with only the breaks you really ran; when there is no rule to break (moving tests, for example), use `"no_breaks": "<reason>"` instead.
8. `WF task <slug> <n> done --tests "<result>"`. It refuses until the checks have passed on this commit and the evidence is recorded.

Done when every task is in review. Use `WF note <slug> "..."` before any long step so the dashboard shows what is happening.

## 5. Checks

`WF check <slug>` (full: code style, lint, code smells, architecture rules, tests, compilation). Fix every failure, commit, and run it again. It counts the failed rounds; when it refuses, ask the user, and run `WF retry <slug>` only if they say to go on.

## 6. Code review

One review per set of tasks, on the commit that passed step 5.

1. Call the Skill tool with `kmp-code-review`, and give it:
   - the fixed point: `origin/<base branch>`;
   - the spec: `RUN/spec.md` and `RUN/tasks.json`, plus `RUN/added-tasks.json` and `RUN/issue.md` when they exist.
2. `WF review <slug> --found <number of findings> --summary "<one line>"`. Record it before fixing anything, with the real number.
3. Check each finding against the code. Fix the ones that are right, bugs the way step 4 describes (failing test first, `WF bug`), and commit as new commits. Findings you do not fix go under **Left over** in the pull request, each with the reason. A fix that is large or changes behaviour the user would notice: ask first.
4. If anything was committed, run step 5 again, but not the review: the checks cover the fixes. Starting a new task later does need a new review, and `WF pr` asks for it.

## 7. Pull request

Write `RUN/pr.md` using the `pr` skill's template, plus a **What was done** list (one line per task), **Review** (number of findings, how many were fixed), **Bugs fixed** (a sentence pointing to the list below; do not repeat it) and **Left over** (known limits, follow-ups). Every claim of evidence comes from a command you ran. `WF pr` adds the feature issue a **Bugs found and fixed** list from `WF bug`, and from the evidence a **Check in the app before merging** list, an **Acceptance criteria** table and the breaks; do not write those yourself. When a review fix renamed a test, record that task's evidence again. `WF pr <slug> --body-file RUN/pr.md`. It opens only with every task finished, the full checks passed on this commit, and a review recorded.

## 8. Report

Give the PR link, the tasks done, the check results, the review findings, the bugs fixed, the steps to check in the app, and anything left over. The user checks the app and merges. Within a minute of the merge the dashboard (or `WF sync`) moves the cards to Done, closes the issues, and deletes the run's working files (spec, PR text, task list, logs) and its worktree; their content is already on GitHub. Only `state.json` stays, for the dashboard.

Requested changes after the PR is open: confirm the new work with the user, write it to `RUN/added-tasks.json` (a list, in the `tasks.json` format; `blocked_by` may name any earlier task), run `WF add-task <slug> RUN/added-tasks.json`, then steps 4 to 7 again. Use that one file each time; replace its content for the next batch.
