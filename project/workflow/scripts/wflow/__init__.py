"""The engine behind `wf.py`: state, gates, git, GitHub and the commands.

Layers, from the bottom (a module imports only from modules above it in this list):

  errors, clock, shell      tiny helpers with no project knowledge
  config                    reads config.json
  git                       every git call
  tracker                   the issue tracker and pull requests (GitHub, or nothing)
  store                     reads and writes runs/<slug>/state.json
  tasks, evidence, gates    the rules: what a valid task, evidence and next step are
  checks, pr_body           running the project checks, composing the pull request text
  context                   wires the pieces above together
  commands/                 one class per `wf.py` command
  cli                       parses arguments and runs the chosen command
"""
