# hc-subagents: reference

Read this when something in the happy path of `SKILL.md` fails, or to do
something `hcs` doesn't cover.

## Pieces

- `subagent.md` is the hc template. `hcs launch` symlinks it as
  `~/.config/herdr-core/templates/subagent.md` when the link is missing. Its command is
  `claude --permission-mode auto`. Its body is the protocol: claim the bead, do
  it, close it or add notes, end with a `REPORT:` line. hc sends the body plus
  the task (the bead id) as the first message, once the agent is ready.
- `hcs` is symlinked as `~/.local/bin/hcs`. It wraps `hc run`, `wait`, `read`,
  `get`, `kill` and `rm`, plus `bd show`. It isn't called `sa`, because that
  name would shadow `/usr/sbin/sa`.

## Why it is done this way

- **Interactive, never `claude -p`.** Print mode shows nothing until it exits,
  so the tab stays blank and the user can't steer the agent.
- **A visible tab.** `hcs launch` labels each terminal `herdr.space=<active
  space from ~/.config/herdr-app/view.json>` and `herdr.tab=tab-<bead>`. An
  unknown tab id becomes a new tab. Launched from an editor without these
  labels, the agent would be invisible.
- **The task lives in the bead.** The bead is the only record. The user and
  later agents read it with `bd show`, and it can't drift from what the child
  was told.
- **The wait runs in the foreground.** In ECA, a background job's completion is
  only reported when the user next sends a message.
- **No `--rm`.** The tab would vanish on kill, before its output could be read.
- **`hc wait` handles turns.** A template launch counts as working until the
  turn advances past the task's delivery. After an `hc send` from the same
  caller, `hc wait` waits for the turn that send started. Both were tested from
  ECA, so no turn-counting loop is needed. `hc send --wait <t> '<text>'` sends
  and waits in one call.
- **`hcs wait` waits for a report, not a turn end.** It loops `hc wait
  --timeout 60` plus `hc get`, and reads the screen after each for a real
  `REPORT: done|stuck|question — …` line (at line start, after Claude's `⏺`
  and indent; the protocol's own example line doesn't match). A report counts
  only if it comes after the last one `hcs wait` returned for that terminal,
  kept in `~/.cache/hcs/<bead>.json` (reset by `hcs launch`, removed by
  `hcs done`), so a child that finished before the wait began still returns,
  and an old report doesn't satisfy a wait after `hc send`. A finished or
  missing terminal returns `tab closed`: `hc wait` returns at once with
  `reason: exit` on a killed terminal and `not_found` on a removed one, so no
  extra polling is needed. For a plain program (no turns) a report is noticed
  at the next 60 s check-in.

## Raw hc, when `hcs` doesn't fit

```sh
hc run --bg --name <bead> --cwd <repo> \
  --label herdr.space=<space> --label herdr.tab=tab-<bead> subagent <bead>
hc wait <bead> --timeout 300        # ended:false means a check-in; wait again
hc read --lines 60 <bead>
hc kill <bead>; hc rm <bead>
```

A different agent CLI or model: copy `subagent.md` to a new template with
another `command:`, keeping it interactive (for example `opencode`; Codex
needs `--no-daemon`).

## Failures

- `task NOT sent` at launch: run `hc read <bead>`. A trust dialog may need
  `hc keys <bead> down enter`. Send the task only after reading the screen,
  because it may have arrived anyway.
- `blocked` on stderr: the child is waiting on a permission dialog the user
  should answer in its tab. `hcs wait` keeps waiting.
- `tab closed`: the user closed the child's tab, or it exited or was removed.
  Read the bead status and notes on that line before relaunching.

## Planner inside herdr-core

If `$HC_TERMINAL_ID` is set, children are this terminal's children, and hc
types a note into the parent when a child's turn ends. Use
`hc wait --children any`. A wake-up with `reason: message` is news from a
child; `reason: timeout` is only a check-in. `hcs wait` also works there.
