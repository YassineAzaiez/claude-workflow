# Claude workflow

`/run-workflow` for Claude Code: takes a feature from a request to a merged pull request, with a script that refuses each step until its proof exists. Built for a Kotlin Multiplatform app.

**Start here: [the illustrated guide](https://yassineazaiez.github.io/claude-workflow/)**

| Folder | What it holds |
|---|---|
| `project/workflow/` | the workflow: `wf.py`, the dashboard, config, docs, tests. See its [README](project/workflow/README.md) and [every command](project/workflow/COMMANDS.md) |
| `project/skills/` | the project skills, with `run-workflow` and `kmp-code-review` |
| `project/scripts/` | helper scripts, with the backup script |
| `personal-skills/` | the personal skills the workflow uses: `to-spec`, `to-tickets`, `grilling`, `tdd`, `pr` |
| `docs/` | the guide as a web page (GitHub Pages) |

This is a copy. The originals live in the project's `.claude/` folder and in `~/.claude/skills/`; edit those, not these files.

## Update it

From the project folder:

```bash
bash .claude/scripts/backup-workflow.sh --publish "what changed"
```

It copies everything except the private files, stops if a file looks like it holds a secret, then commits and pushes. The website updates a minute later.

## Install it

Run these from the folder of this repository, with `PROJECT` set to your project's folder. `cp` overwrites files with the same name.

```bash
PROJECT=../my-project
mkdir -p "$PROJECT/.claude" ~/.claude/skills
cp -r project/* "$PROJECT/.claude/"
cp -r personal-skills/* ~/.claude/skills/
```

Then install Python 3, git and `gh`, run `gh auth login`, and edit `.claude/workflow/config.json`.

## Credits

The skills in `personal-skills/`, and the base of `kmp-code-review`, come from [mattpocock/skills](https://github.com/mattpocock/skills).
