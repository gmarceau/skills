---
name: common-conventions
description: Everyday conventions for coding work — bd (beads) for task tracking, low-surprise work in any project.
---

## Task tracking: bd (beads)

- Track all work with `bd`; no markdown TODO lists or ad hoc memory files.
- `bd prime` loads the full workflow. `bd ready` finds work, `bd show <id>`
  inspects it, `bd update <id> --claim` claims it, `bd close <id>` finishes it.
- Write bead text with a heredoc in the shell command itself, so the user can
  read it there: `bd note <id> --stdin <<'EOF'`, or `--body-file - <<'EOF'` for
  `bd create` and `bd update`. Don't repeat the text in chat.
- At handoff: close finished beads, file new beads for follow-ups, report what
  changed and what was verified.

## Verify before handoff

- The gate is the project's tests and type checks — `task check` when a
  Taskfile exists, otherwise rstest + mypy --strict or similar
- Say what you verified and what you did not. Passing only existing tests shows
  old behavior still works; it does not show the new requirement is met.

## Smallest change

- Make the smallest change that fully satisfies the request. No refactors,
  renames, or reformats outside the lines the task requires.
- When a better design shows up, mention it in the final summary instead of
  doing it.

## Python stack

- uv project, `src/` layout, pytest in `tests/`, mypy --strict, plumbum +
  pydash + pydantic v2, go-task as a one-command runner (`task check`).
- Full detail lives in the `python-stack` skill.
