# Workflow: from a request to a merged pull request

You type one command. Claude does the work in fixed steps. A script (`wf.py`) refuses to let a step happen until its conditions are met, so "done" has to be proven. You are asked only a few times, and you do the final test and the merge.

- Start it with `/run-workflow` (defined in `.claude/skills/run-workflow/SKILL.md`).
- **New here, or back after a break?** See [the illustrated guide](https://yassineazaiez.github.io/claude-workflow/), or open [docs/workflow-guide.html](docs/workflow-guide.html) in a browser.
- Every `wf.py` command is described in [COMMANDS.md](COMMANDS.md).

**Who does what**

| Who | Role |
|---|---|
| **You** | give the request, answer questions, approve the tasks, decide when something is stuck, test in the app, merge |
| **Claude** | reads the code, writes the spec and tasks, writes tests and code, commits, runs the review |
| **`wf.py`** | keeps the state, enforces the gates, runs the checks, talks to GitHub. It cannot be argued with |

---

## 1. The whole workflow in one picture

```
 YOU                          CLAUDE                                  wf.py (the rules)
 ───                          ──────                                  ─────────────────
 /run-workflow <request> ──►  0 PREFLIGHT   find the issue, pick a name ─► sync, list, init
                              1 SPEC        read the code, write spec.md
                              2 TASKS       split into small tasks     ─► tasks
 "OK to start?"  ◄──────────  asks you
 yes             ──────────►                                           ─► approve
                              3 SETUP       issue + feature branch     ─► publish, branch
                              4 BUILD       one task at a time ◄─┐     ─► task, check --quick,
                                            (see picture 2)      │        evidence
                                                 └───────────────┘
                              5 CHECKS      full check on everything   ─► check
                              6 REVIEW      two reviewers read the diff ─► review
                              7 PULL REQUEST write the description     ─► pr
 test in the app ◄──────────  8 REPORT      links, results, app steps
 merge on GitHub ──────────────────────────────────────────────────────► sync (automatic)
```

**The 6 moments where you are asked** (nothing else needs you):

1. Which issue, when several could match.
2. **Grill first, or skip?** Claude asks before it starts the questions. If you say grill, it then asks the questions.
3. The task list: is the size right, are the dependencies right, should any be merged or split, and "OK to start?"
4. A task is **blocked**, or the full checks keep failing.
5. A review fix that is **large** or changes behaviour you would notice.
6. The **merge**.

---

## 2. What you can type

```
/run-workflow [options] <request or #issue>
```

| You type | What it does | Use it when |
|---|---|---|
| `/run-workflow add search to the admin panel` | the normal run, from a description | the feature is clear and not huge |
| `/run-workflow #12` | uses GitHub issue 12 instead of creating one | the feature already has an issue |
| *(nothing to type)* | **by default Claude asks you: "grill you first, or skip to the spec?"** and gives its recommendation | always: you choose each time |
| `/run-workflow --grill-first <request>` | grills without asking | you already know you want the questions |
| `/run-workflow --no-grill <request>` | skips the grill without asking | small, clear features: no question, straight to the spec |
| `/run-workflow --resume <name>` | continues an existing run where it stopped | the session ended, the context was lost, or a blocked task was answered |
| `/run-workflow --dashboard` | only starts the board and gives the link | you want to look at the board |
| `/run-workflow --worktree <request>` | works in a separate folder, not in your checkout | you want a separate folder even though nothing else is running. **You rarely need to type it**: when another feature is unmerged, it is used automatically |

Each option answers a different question, so you can type more than one (most of the time you type one, or none):

| Option | The question it answers |
|---|---|
| `--grill-first` | do we first agree on **what** to build? |
| `--worktree` | **where** is the work done: in a separate folder? |
| `#12` | **which issue** is this feature? |

For example `--grill-first --worktree #12` means: use issue 12, interview me first, and work in a separate folder. This exact combination has not been tried yet.

**What is a worktree?** Normally the workflow switches *your* project folder to the feature branch, and one folder can be on only one branch. `--worktree` makes a second copy of the project in another folder (`../nutriSport-worktrees/<name>`) on its own branch, so a second feature can run while the first one stays untouched in your IDE. The extra folder is deleted after the merge. Leave it out when only one feature runs.

`<name>` is the run's short kebab-case name (the *slug*, for example `admin-list-refresh`). Run `python .claude/workflow/scripts/wf.py list` to see them.

**Not sure which?** Ask yourself:

```
Is it a bug reported by QA or a user?  ──► yes: /run-workflow #<bug issue>        (case G)
        │ no
Does a run for it already exist?       ──► yes: --resume <name>                    (case D)
        │ no
Is another feature running right now?  ──► nothing to type: it gets its own folder    (case F)
        │ no
Is it big, vague or risky?             ──► say "grill" when Claude asks             (case C)
        │ no
Does it have a GitHub issue?           ──► yes: #<number>                          (case B)
        │ no
        └──► /run-workflow <description>                                           (case A)
```

---

## 3. The task loop (step 4): where most of the time goes

Each task is a small slice of the feature that can be tested alone. Claude does these in order, one at a time:

```
 task start ──► load the matching skills ──► write code ──► commit
     ▲            (+ kotlin-solid)            by mark:          │
     │                                        tdd: test first   ▼
     │                                        no-tdd: just code  check --quick
     │                                        tests-only: tests      │
     │                                        of existing code ┌─────┴──────┐
     │                                                       FAIL         PASS
     │                                                         │            │
     │                              fix + amend the commit ◄───┘            ▼
     │                              (3 fixes allowed; then the     tests-only task? break the
     │                               task is BLOCKED and you        code on purpose (1 to 3
     │                               are asked)                     rules) and see a test fail
     │                                                                      │
     │                                                                      ▼
     │                                                          write evidence.json:
     │                                                          each criterion → a test, an
     │                                                          app step, or another proof
     │                                                                      │
     └─────────────── next task ◄──────────────────────────────── task done
                                                         (refused unless: check passed on THIS
                                                          commit + evidence recorded)
```

**The three task types (`mark`)**

| Mark | For | How Claude works |
|---|---|---|
| `tdd` | new logic (ViewModel, mapper, repository, use case) and bug fixes | writes a failing test, then the code, then cleans up |
| `no-tdd` | layout, theme, Gradle, docs | just implements |
| `tests-only` | tests for behaviour that already exists | writes tests, then breaks the code on purpose to prove the tests can fail |

**Quick check vs full check**

| | Quick (`check --quick`) | Full (`check`) |
|---|---|---|
| When | after each task | once, after all tasks, and again after review fixes |
| Runs | compile + Android host tests | code style, lint, code smells, architecture rules, tests, compilation |
| Why | fast feedback on one task | proof that everything works together |

---

## 4. Every case

### A. A clear feature, no issue yet

```
/run-workflow show the product count in the admin panel header
```
```
 init ─► spec.md (full spec) ─► tasks ─► YOU approve ─► publish (creates ONE issue) ─► branch
   ─► build tasks ─► full check ─► review ─► PR ("Closes #new issue") ─► YOU test + merge
```
You are asked once before the work ("OK to start?"), then at the merge.

### B. A feature that already has an issue

```
/run-workflow #12
```
Claude reads the issue and writes **only what the issue leaves open**, so nothing is repeated:

```
 issue #12 has a description ─► spec.md = clarifications, uncovered points,
                                hidden scenarios (errors, empty states, process death…)
                                └─► posted as a COMMENT on #12
 issue #12 has no description ─► spec.md = a full spec ─► becomes the issue's description
 no issue (case A)            ─► a full spec ─► a NEW issue is created
```
There is always **one issue per feature**. Tasks do not get issues. Without `#12`, Claude searches open issues; one clear match is used, several matches means it asks you.

### C. Grill first, or skip (asked every time)

```
/run-workflow offline mode for the product list
```
```
 Claude: "Grill you first, or skip to the spec?"   (with a recommendation:
          grill = large, unclear or risky     skip = small and clear)
              │                      │
           you: grill             you: skip
              │                      │
   Claude asks hard questions,       straight to the spec
   one at a time, until you
   agree on what is being built
              │
              └──────────► the normal flow (spec, tasks, approve, …)
```
Use `--grill-first` or `--no-grill` to answer in advance, so Claude does not ask.

### D. Continue an unfinished run

```
/run-workflow --resume admin-list-refresh
```
```
 show <name> ─► Claude says where it stopped ─► continues from the first unfinished step
                (reuses spec.md, tasks.json, state.json: nothing is redone)
```
Use it after closing the session, after the context filled up, or after you answered a blocked task.

### E. Just look at the board

```
/run-workflow --dashboard
```
Starts the local board and gives the link (`http://127.0.0.1:8787/`). It shows each feature as a card, with its tasks, status, failed checks, review result, tokens and cost. It also checks GitHub every minute and moves merged features to **Done**. Nothing else happens.

### F. Two features at the same time

You do not have to do anything. At the start Claude tells you which other features are not merged yet, and when it creates this feature's branch the script checks the same thing:

```
 feature 1 is unmerged and uses your folder
        │
 you start feature 2   (no --worktree typed)
        │
 wf.py branch: "f is still using the main checkout, so this feature gets its own folder"
        │
 your folder                              ──► feature 1, untouched
 ../nutriSport-worktrees/profile-screen   ──► feature 2, its own folder and branch
```
The first feature keeps your IDE folder. The new folder needs its own first Gradle build, so it starts slower. Pick features in **different modules**: shared files (Koin modules, navigation, `libs.versions.toml`) cause conflicts. Run the full check again after the first merge.

Which runs are active? `python .claude/workflow/scripts/wf.py list`, or the board (`--dashboard`).

### G. A bug reported by QA or a user

```
/run-workflow #87
```
A bug has **its own issue and its own run**, always with `tdd`:

```
 write a test that fails (proves the bug) ─► fix the code ─► test passes ─► PR "Closes #87"
```

### H. A bug found while building a feature

No new issue and no new run. Claude fixes it on the same branch: failing test first, then the fix, committed together, then `wf.py bug` records it. It appears in the PR under **Bugs found and fixed**. If the fix is large or changes visible behaviour, Claude blocks the task and asks you first.

### I. A task is blocked, or the full checks keep failing

```
 check fails ─► fix ─► check fails ─► fix ─► … after 3 fixes:
                                              │
        task (quick check)                    full check
        ─► task BLOCKED, Claude tells you     ─► Claude tells you what fails
        ─► YOU decide: give it hints, change  ─► YOU decide: "go on" ─► retry gives 3 new fixes
           the task, or stop                     (or stop)
        ─► task start gives it 3 new attempts
```
The limit is `max_attempts` in `config.json`. The board shows the number as "Failed checks".

### J. The review finds problems

```
 review (2 reviewers: Standards against the project skills, Spec against the issue)
   ─► WF review --found N        (recorded BEFORE any fix, with the real number)
   ─► each finding is checked against the code
        right  ─► fixed in a new commit (a bug: failing test first)
        wrong  ─► "Left over" in the PR, with the reason
        large or visible change ─► YOU are asked first
   ─► full check again (the review itself does not run again)
```

### K. Changes requested after the PR is open

Just tell Claude. It confirms the new work with you, then:

```
 add-task ─► build each new task (step 4) ─► full check ─► NEW review ─► pr (updates the same PR)
```
Starting a new task clears the old review, so a new one is required.

### L. After you merge

Nothing for you to do. Within a minute (the board) or at the next `sync`:

```
 PR merged ─► issues closed ─► cards move to Done ─► the run's files deleted ─► worktree removed
              (only state.json stays, for the board's history)
```

---

## 5. What the gates refuse

The script stops the flow until the proof exists. The error message says what to do.

| You or Claude try to… | It is refused until… |
|---|---|
| start a task | the tasks it waits for are finished, and the tree is clean |
| mark a task done | the check passed **on that exact commit**, evidence is recorded, and the named tests exist |
| run the review | every task is finished and the **full** check passed on this commit |
| open the PR | the same, plus a review whose commit is still in the branch |

Any new commit makes the last check stale, so the check runs again. Evidence means: every acceptance criterion points to a test that exists, a step for you in the app, or another proof; a `tests-only` task also lists the code that was broken on purpose and the test that caught it.

## 6. What you get in the pull request

- the **What was done** list and the **Review** result
- **Check in the app before merging**: checkboxes, the steps only you can test
- **Acceptance criteria**: a table of criterion → the test that proves it
- **Code broken on purpose to test the tests** (for `tests-only` tasks)
- **Bugs found and fixed**, **Left over**, and the `Closes #…` lines

## 7. Words used

| Word | Meaning |
|---|---|
| **run** / **slug** | one feature going through the workflow, and its short name |
| **task** | a small, testable slice of the feature, with acceptance criteria |
| **mark** | the task type: `tdd`, `no-tdd`, `tests-only` |
| **gate** | a condition `wf.py` checks before allowing a step |
| **evidence** | the proof that each acceptance criterion is met |
| **blocked** | a task that failed its checks too often and waits for your decision |
| **stage** | where the run is: planning, approval, building, checks, pr, merged |

---

# Reference

## Files

```
workflow/
├── config.json         project settings: the only file to change in another project
├── COMMANDS.md         every wf.py command: options, when to use it, which step, which gate
├── scripts/
│   ├── wf.py           entry point of the engine (a few lines)
│   ├── wflow/          the engine, see below
│   ├── dashboard.py    entry point of the board (a few lines)
│   └── wfdash/         the board's server: usage.py (tokens, cost), snapshot.py, server.py
├── dashboard/          the board page: index.html, styles.css, app.js
├── docs/               workflow-guide.html (illustrated guide), and the roadmap (kept private)
├── tests/              test_workflow.py: the gates, end to end, in a throwaway repo
└── runs/               one folder per feature: state.json, issue.md, tasks.json, spec.md, pr.md, check logs
```

## The engine (`scripts/wflow/`)

Each module has one job, and a module imports only from the ones above it.

| Module | Job |
|---|---|
| `errors`, `clock`, `shell` | the one error type, the time, running programs |
| `config` | reads `config.json` |
| `git` | every git call |
| `tracker` | issues and pull requests behind one interface: `GitHubTracker`, or `NoTracker` when `"github": false` |
| `store` | reads and writes `state.json` |
| `tasks`, `evidence`, `gates` | the rules: a valid task, valid evidence, the conditions before each step |
| `checks`, `pr_body`, `cleanup` | running the checks and counting failures, composing the PR text, cleaning up after a merge |
| `context` | builds the pieces once and hands them to a command |
| `commands/` | one class per command, in `plan`, `setup`, `build`, `finish` and `view` (the phases of a run) |
| `cli` | builds the parser from the registered commands and runs one |

How it follows SOLID:

- **Single responsibility:** git, GitHub, state, rules and commands are separate modules. A command only orders steps; the rules live in `gates`, `tasks` and `evidence`.
- **Open/closed:** a new command is a new class with `@register`. `cli.py` and the other commands do not change.
- **Liskov:** `NoTracker` can replace `GitHubTracker` anywhere, so no command asks "is GitHub on?".
- **Interface segregation:** a command declares only its own arguments (`configure`) and one `run`.
- **Dependency inversion:** commands depend on the `Tracker` interface and receive everything through `Context`, not by importing GitHub or reading files themselves.

Run the tests after any change to the engine: `python -m unittest discover -s .claude/workflow/tests` (about 40 seconds; it needs only Python and git).

## GitHub

- One issue per feature. `/run-workflow #12` (or a matching open issue) reuses it; an issue is created only when none exists.
- The spec goes on the issue: as its description when it has none (or when the issue is created), otherwise as a comment.
- Labels move with the run: `workflow: feature`, then `status: in progress`, `in review` or `blocked`.
- After the merge, `wf.py sync` closes the issues and deletes the run's files except `state.json`, and removes its worktree.

## Feedback loops and verification

Six loops tell Claude that something is wrong, from the shortest to the longest: the task's own test, the quick check, breaking the code on purpose (`tests-only` tasks), the full check, the code review, and you trying the app. The two checks stop after 3 failed fixes and ask you.

What gives the signal: compilation, unit tests, ktlint, Android Lint, detekt, the architecture rules and the review. Not checked automatically: real Firebase, the screens, running on iOS, and a clean computer (no CI). The guide has a drawing of both: `docs/workflow-guide.html`.

## Saving changes

The project's git ignores `.claude/`, so the workflow and skills have two repositories of their own, cloned next to this project:

| Repository | What goes there | Command |
|---|---|---|
| private | every change, everything, with the roadmap | automatic; or `bash .claude/scripts/backup-workflow.sh "what changed"` for your own message |
| [claude-workflow](https://github.com/YassineAzaiez/claude-workflow) (**public**) | only what is ready to be seen; also updates the guide's website | `bash .claude/scripts/backup-workflow.sh --publish "what changed"` |

**The automatic save** is a Claude Code `Stop` hook (`.claude/settings.json`, running `scripts/autosave-workflow.sh`). Each time Claude finishes a reply, it compares the workflow, the skills and the scripts with the private repository, and pushes when something differs. It says so in one line, and stays silent when nothing changed. When a save fails (no network, a secret in a file), it shows the reason and tries again after the next reply. It never publishes: `--publish` is always your decision. `/hooks` shows it, and removing it from `settings.json` turns it off.

`bash .claude/scripts/backup-workflow.sh --check` tells whether anything is unsaved. Changes you make by hand are saved after Claude's next reply in this project.

What must never be public is listed in `PRIVATE_FILES` in the script: the roadmap, the run history and `settings.json`.

## Reusing it in another project

Copy `workflow/` (without `runs/`; `tests/` is optional), `skills/run-workflow/` and `skills/kmp-code-review/`, then edit `config.json` and the skill table in `kmp-code-review`. It also uses five personal skills from `~/.claude/skills/`, which must be installed: `grilling` and `to-spec` (step 1), `to-tickets` (step 2), `tdd` (step 4) and `pr` (step 7). It needs Python 3, git, and an authenticated `gh` when `github` is on.
