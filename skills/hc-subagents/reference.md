# hc-subagents: reference

Read this when something in the happy path of `SKILL.md` fails, or to do
something `hcs` doesn't cover.

## Pieces

- `subagent.md` is the hc template. `hcs launch` symlinks it as
  `~/.config/herdr-core/templates/subagent.md` when the link is missing. Its command is
  `claude --permission-mode auto`. Its body is the protocol: claim the bead, do
  it, ask the user in the tab when stuck or with a question, and only once the
  bead is closed end with a `REPORT: done — …` line. hc sends the body plus
  the task (the bead id: its title) as the first message, once the agent is
  ready.
- `subagent-eca.md` lives in the `eca-herdr` skill, beside the
  `goatbetween` script. `hcs launch --agent eca` links that template and
  runs it with the task, as for Claude: the goatbetween reports no status
  until it has its chat, and hc holds the first message until then (60 s
  at most; `first_message.sent` false means it was not sent). It refuses
  `--on`: a goatbetween needs the host's Emacs.
- `hcs launch` appends to every non-ECA task `. Also send your REPORT line
  with: hc send <you> 'REPORT: done — <one-line summary>'` (the ECA protocol
  already says so). `<you>` is `$HC_TERMINAL_ID`; without it `hcs launch`
  starts nothing and exits 1, since no one could collect the report.
- `hcs` is symlinked as `~/.local/bin/hcs`. It wraps `hc run`, `get`, `kill`
  and `rm`. It isn't called `sa`, because that name would shadow
  `/usr/sbin/sa`.

## Why it is done this way

- **Interactive, never `claude -p`.** Print mode shows nothing until it exits,
  so the tab stays blank and the user can't steer the agent.
- **A visible tab, in the project's space.** `hcs launch` labels each terminal `herdr.space=<space>` and `herdr.tab=tab-<bead>`,
  whichever space the user is looking at. `<space>` is the first space, in
  Herdr's order, whose first terminal is now (`hc get`: `foreground.cwd`,
  else `cwd`) in the same project as `--cwd`; a project is a git root, else
  the folder itself. hcs reads the spaces from the machine's `herdr-app`
  document (`doc.get` over `hc connect`, read only) and stops with an error
  when it can't. No such space: `hcs-<hash of the project>`, an id Herdr
  doesn't know, so it makes a new space under that id and the next child of
  the project finds it. Unknown tab ids become new tabs. Launched from an
  editor without these labels, the agent would be invisible.
- **The task lives in the bead.** The bead is the only record. The user and
  later agents read it with `bd show`, and it can't drift from what the child
  was told.
- **No `--rm`.** The tab would vanish on kill, before its output could be read.
- **The user reads a report right when it lands, sometimes.** Reading is the
  exception, so `hcs done` still closes by default, but skips the tab
  focused in *the visible Herdr window* (`view.json`: `spaces[active]` is the window, its `focused`
  `adopt:p:<terminal>` the pane; VM tabs show in the same view, their ids
  prefixed `<machine>/` per Herdr's docs — unverified with a VM up). A
  skipped tab stays until the user closes it. `--force` closes it too.
- **`hc wait` handles turns.** A template launch counts as working until the
  turn advances past the task's delivery. After an `hc send` from the same
  caller, `hc wait` waits for the turn that send started. Both were tested from
  ECA, so no turn-counting loop is needed. `hc send --wait <t> '<text>'` sends
  and waits in one call.
## Machines (`--on`)

`hcs launch --on <machine>` runs the children on another hc machine, such as a
herdr-smolvm VM. Checked against hc 0.1.22 and a live VM:

- **The machine's own core resolves templates.** A template that exists only
  on the host fails there with `spawn_failed`. So `launch --on` copies the
  template with `hc file write --on <machine> .config/herdr-core/templates/<name>.md`
  (a path relative to the machine's home) on every launch, overwriting.
  Nothing is linked on the host for it.
- **Bare names don't resolve.** `hc get <bead>` says `not_found` for a bead
  that runs on a machine; `hc get <machine>/<bead>` works, as do `wait`,
  `read`, `label`, `kill` and `rm`. So `hcs done` takes the same
  `--on` and use that address, and print it too (`<machine>/<bead>: …`).
- **Paths.** `--cwd` is looked up on the machine. herdr-smolvm mounts the
  folder at the same path as the host, so `hcs`'s default (the host's current
  directory) works.
- **The child's agent must be logged in inside the VM.** A tab that shows
  `Not logged in · Please run /login` is waiting for the user.
- The machine has its own spaces: `<space>` comes from that machine's
  `herdr-app` document and its terminals, and the git root of `--cwd` is
  found there (`hc exec --on`); unverified with a VM up. The machine adds
  its own `where` label.

## Raw hc, when `hcs` doesn't fit

```sh
hc run --bg --name <bead> --cwd <repo> \
  --label herdr.space=<space> --label herdr.tab=tab-<bead> \
  subagent '<bead>: <title>'
hc wait <bead> --timeout 300        # ended:false means a check-in; wait again
hc read --lines 60 <bead>
hc kill <bead>; hc rm <bead>
```

A different agent CLI or model: copy `subagent.md` to a new template with
another `command:`, keeping it interactive (Codex needs `--no-daemon`), and
add it to `TEMPLATES` in `hcs`. hcs never sends a first message itself: the
agent must be one hc can deliver to.

## Failures

- `task NOT sent` at launch: run `hc read <bead>`. A trust dialog may need
  `hc keys <bead> down enter`. Send the task only after reading the screen,
  because it may have arrived anyway.
- `blocked` (`hc get`): the child is waiting on a permission dialog the user
  should answer in its tab. Leave it.
- A child's tab is gone: the user closed it, or it exited or was removed.
  Read the bead status and notes before relaunching; to go on with an
  unfinished bead, `hcs launch` a new child on it.

## Planner inside herdr-core

If `$HC_TERMINAL_ID` is set, children are this terminal's children, and hc
types a note into the parent when a child's turn ends. Use
`hc wait --children any`. A wake-up with `reason: message` is news from a
child; `reason: timeout` is only a check-in.
