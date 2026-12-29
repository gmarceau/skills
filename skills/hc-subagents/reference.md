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
- `subagent-opencode.md` is the same protocol for `hcs launch --agent
  opencode`, with command `opencode --auto` (auto-approves permissions that
  aren't explicitly denied, like Claude's auto mode). Keep its body identical to
  `subagent.md`'s. Interactive opencode has no `--model` flag (only `opencode
  run` does), so the model comes from `"model": "inco/glm-5.3-flash:fast"` in
  `~/.config/opencode/opencode.jsonc`; the tab's bottom bar shows
  `GLM-5.3-Flash`. Never use glm-5.3 or glm-5.3:fast (gone), nor
  `anthropic/*` (opencode can't use the Claude Max subscription since March
  2026). If hc reports the first message unsent, `hcs launch` waits for
  opencode's `Ask anything` prompt and sends the body plus the bead id and
  title itself (the same message hc sends the other agents).
- `subagent-eca.md` lives in the `eca-herdr` skill, beside its body-less
  protocol `subagent-eca-protocol.md` and the `goatbetween` script.
  `hcs launch --agent eca` links that template, starts it without a task,
  then sends the protocol plus the bead line in one `hc send`, retrying
  once a second (up to 15 s) while hc says the tab's output has not
  settled. It refuses `--on`: a goatbetween needs the host's Emacs.
- With `$HC_TERMINAL_ID` set, `hcs launch` appends to every non-ECA task
  `. Also send your REPORT line with: hc send <you> 'REPORT: done — <one-line
  summary>'` (the ECA protocol already says so). The placeholder is the one
  the screen parser skips, so the echoed task never reads as a report.
- `hcs` is symlinked as `~/.local/bin/hcs`. It wraps `hc run`, `ls`, `wait`,
  `read`, `get`, `label`, `kill` and `rm`, and adds `hold` and
  `resume` (see below). It isn't called `sa`, because that
  name would shadow `/usr/sbin/sa`.

## Why it is done this way

- **Interactive, never `claude -p`.** Print mode shows nothing until it exits,
  so the tab stays blank and the user can't steer the agent.
- **A visible tab, in the project's space.** `hcs launch` (and `resume`)
  labels each terminal `herdr.space=<space>` and `herdr.tab=tab-<bead>`,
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
- **The wait runs in the foreground.** In ECA, a background job's completion is
  only reported when the user next sends a message.
- **No `--rm`.** The tab would vanish on kill, before its output could be read.
- **The user reads a report right when it lands, sometimes.** Reading is the
  exception, so `hcs done` still closes by default, but first sleeps
  `REPORT_GRACE` (10 s) once so the user can see a report and react, then
  skips a tab labelled `hcs.hold=1` and the tab focused in *the visible Herdr
  window* (`view.json`: `spaces[active]` is the window, its `focused`
  `adopt:p:<terminal>` the pane; VM tabs show in the same view, their ids
  prefixed `<machine>/` per Herdr's docs — unverified with a VM up). A bare
  `hcs hold` run inside a child's tab (`HC_TERMINAL_ID` names a tab with a
  name, e.g. the user's `! hcs hold` there) labels that tab; elsewhere it
  labels the focused tab, refusing the caller's own. A skipped
  tab stays until the user closes it. `--force` drops the grace and the focus
  skip but never the hold: the hold is the user's own word, the rest guesses. The timing knobs come
  from `hcs.json` beside the script (lowercase constant names; a wrong type
  or an unknown key warns and is ignored).
- **`hc wait` handles turns.** A template launch counts as working until the
  turn advances past the task's delivery. After an `hc send` from the same
  caller, `hc wait` waits for the turn that send started. Both were tested from
  ECA, so no turn-counting loop is needed. `hc send --wait <t> '<text>'` sends
  and waits in one call.
- **`hcs wait` waits for a report, not a turn end.** It loops `hc wait
  --timeout 60` plus `hc get`, and reads the screen after each for a real
  `REPORT: done — …` line (at line start, behind an indent or bullet, e.g.
  Claude's `⏺` or opencode's `┃`). The protocol's own example line, with its
  `<one-line summary>` placeholder, doesn't match, and neither does a stray
  `REPORT: stuck` or `REPORT: question`. Stuck children are the user's to
  handle, in the tab. Whether a report is new is counted, not matched by
  text: the tab's `hcs.seen` label (`hc label`) holds how many of the
  screen's reports `hcs wait` has returned. It is set only after the
  report's line is printed and flushed, so a wait killed by a caller's
  timeout never marks a report seen that the caller didn't get; at worst a
  rerun prints it again. A summary Claude or opencode hard-wrapped onto
  further screen lines (same indent or `┃` bar, up to a blank line or the
  next block) is joined back into one line. hcs keeps no files: the tab is
  found by its name (the bead), its `hc get` template picks the check-in,
  and the label lives and dies with the terminal, so a relaunched tab starts
  at 0. So a child that finished before the wait began still returns, and an
  old report doesn't satisfy a wait after `hc send`. Only `hc get` decides
  `tab closed`: state `finished`, or `not_found` once removed. `hc wait`'s
  `reason: exit` alone doesn't close a tab, because it can show up for a
  live child right after launch. A killed tab still returns promptly,
  because `hc wait` comes back at once and `hc get` then says `finished`. For a plain program (no turns) a report is noticed
  at the next 60 s check-in (10 s for an opencode child).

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
  `read`, `label`, `kill` and `rm`. So `hcs wait` and `hcs done` take the same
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
add it to `TEMPLATES` in `hcs` (plus `READY` if hc can't deliver its first
message).

## Failures

- `task NOT sent` at launch: run `hc read <bead>`. A trust dialog may need
  `hc keys <bead> down enter`. Send the task only after reading the screen,
  because it may have arrived anyway.
- `blocked` on stderr: the child is waiting on a permission dialog the user
  should answer in its tab. `hcs wait` keeps waiting.
- `tab closed`: the user closed the child's tab, or it exited or was removed.
  Read the bead status and notes on that line before relaunching. A bead with
  no tab at all gets 5 s of grace, re-checked every second (one `no tab yet`
  note on stderr) before this line: the wait may have run before or beside
  its launch.

## Resuming a closed child

Use this when `hcs wait` printed `tab closed` and the child's bead isn't
finished, or you have a follow-up for a child whose tab is gone. The user
sometimes closes a tab by hand; one that vanishes after the `REPORT:` is on the
bead needs nothing (`bd show <bead>`). `hc send` can't reach a gone terminal,
so resume the agent's own session in a new tab:

```sh
hcs resume [--on <machine>] [--cwd <repo>] [--agent claude|claude-opus|claude-opus-medium|claude-sonnet|claude-fable-high|claude-fable-medium|claude-fable-low|opencode] [--session <id>] <bead>
hc send <bead> 'Resumed after your tab closed. <what to do>. Then end your
message with a new line: REPORT: done — <summary>'   # in a VM: <machine>/<bead>
hcs wait [--on <machine>] <bead>
```

`hcs resume` does what the steps below do by hand. It takes one bead, with the
same `--cwd` (default: the current directory) and `--agent` (default claude;
`claude-opus` for a child from `subagent-opus`) as its launch. It refuses when
the old terminal is still live, removes a finished one, finds the session,
and starts `<the template's command> --resume|--session <id>` in a tab
labelled like `launch`'s. It prints one line and exits 1 on failure; when it
finds no session, pass `--session`. It sends nothing: the protocol isn't
resent on resume, so restate what matters in the follow-up, including the new
REPORT line.

1. **Free the name.** `hc get <bead>`; if the old terminal is still listed
   (state `finished`), `hc rm <bead>`. In a VM, address it `<machine>/<bead>`
   and add `--on <machine>` to the `hc run` below.
2. **Find the session id.** Work from the repo the child ran in (its `--cwd`).
   - claude: sessions are `<session-id>.jsonl` files in
     `~/.claude/projects/<cwd with every non-alphanumeric replaced by ->/`.
     The right one's first user message is the protocol followed by the bead
     id on its own line (`<bead>` or `<bead>: <title>`); other sessions in
     that folder may mention the bead without being its child. Newest match.
     The id is the filename without `.jsonl`.
   - opencode: `opencode session list` in the repo (newest first; id `ses_…`).
     The title is model-written and mentions the bead (`Bead sk-nje subagent
     task`, `sk-4kh bead task`); `hcs resume` takes the newest title that
     names the bead, as a whole word.
   In a VM, `hcs resume` runs the search there with `hc exec --on` (claude's
   needs `python3` on the machine).
3. **Relaunch in a visible tab**, with the template's own flags plus the
   resume flag:

   ```sh
   hc run --bg --name <bead> --cwd <repo> \
     --label herdr.space=<space> --label herdr.tab=tab-<bead> \
     claude --permission-mode auto --resume <session-id>
   # opencode instead: opencode --auto --session <ses_…>
   ```

   `<space>` is the project's space, as in "Why it is done this way". Add `--model opus` if the child came from `subagent-opus`.
   `claude --continue` / `opencode --continue` (`-c`) pick the directory's
   most recent session instead of an id; use them only when no other session
   ran there since. Don't fork (`--fork-session`, `--fork`): that starts a new
   session.
4. **Send the follow-up and wait**, as above. The relaunched tab's
   `hcs.seen` label starts at 0 and the resumed screen may still show the old
   `REPORT: done`, so `hcs wait` can return at once on it. Check with `hc read
   <bead>` that the report is the new one.

## Planner inside herdr-core

If `$HC_TERMINAL_ID` is set, children are this terminal's children, and hc
types a note into the parent when a child's turn ends. Use
`hc wait --children any`. A wake-up with `reason: message` is news from a
child; `reason: timeout` is only a check-in. `hcs wait` also works there.
