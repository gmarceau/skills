---
name: dotfiles-common
description: Everyday conventions from gmarceau/dotfiles — bd (beads) for task tracking, verify before handoff, non-interactive shell commands, smallest-change scope, and a Python-stack summary. Low-surprise work in any project.
---

# Everyday conventions

The common layer of [gmarceau/dotfiles](https://github.com/gmarceau/dotfiles):
the habits that hold in every project, not just one stack.

## Task tracking: bd (beads)

- Track all work with `bd`; no markdown TODO lists or ad hoc memory files.
- `bd prime` loads the full workflow. `bd ready` finds work, `bd show <id>`
  inspects it, `bd update <id> --claim` claims it, `bd close <id>` finishes it.
- At handoff: close finished beads, file new beads for follow-ups, report what
  changed and what was verified.

## Verify before handoff

- The gate is the project's tests and type checks — `task check` when a
  Taskfile exists, otherwise pytest + mypy --strict.
- Say what you verified and what you did not. Passing only existing tests shows
  old behavior still works; it does not show the new requirement is met.
- Do not edit tests or special-case code just to make tests pass.

## Non-interactive shell

- `cp`, `mv`, and `rm` may be aliased to prompt: use `cp -f`, `mv -f`, `rm -rf`.
- Fail instead of waiting: `ssh`/`scp` with `-o BatchMode=yes`, `apt-get -y`,
  `brew` with `HOMEBREW_NO_AUTO_UPDATE=1`.

## Smallest change

- Make the smallest change that fully satisfies the request. No refactors,
  renames, or reformats outside the lines the task requires.
- When a better design shows up, mention it in the final summary instead of
  doing it.

## Python (when the stack is his)

- uv project, `src/` layout, pytest in `tests/`, mypy --strict, plumbum +
  pydash + pydantic v2, go-task as a one-command runner (`task check`).
- Full detail lives in the `python-stack` skill.
