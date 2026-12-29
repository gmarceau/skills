---
name: hc-subagents
description: Launch and steer interactive AI subagents through Herdr (`hc`) — one visible tab per bead, launched, collected and closed with the `hcs` helper. Use whenever spawning subagents (planning, review waves, parallel implementation) instead of in-process or -p mode agents; assumes the user watches each subagent tab. If `hc machine ls` shows a VM (herdr-smolvm), subagents must run in it, never on the host.
---

# Subagents run through Herdr's `hc` and the subagent utility `hcs`, one per bead

The user watches each subagent in its own Herdr tab, answers its questions and
steers it. So never spawn subagents invisibly in-process (for example with a
harness's native spawn tool). If something fails, or you need to do something
`hcs` doesn't cover, read `reference.md`.

`hcs` does mechanically what the `eca-herdr` skill does with raw `hc`
(labels, the REPORT-by-`hc send` task line, the two-step start of ECA and
opencode children, the polite close, resume, the VM template copy). That
skill explains the model: children are herdr-core terminals and send their
report to you with `hc send`. Read it once; use `hcs` to make fewer mistakes.

If `hcs` is not on PATH, run `ln -sf <this skill's base dir>/hcs ~/.local/bin/hcs`.
This text is also what `hcs --skill` prints; `reference.md` and the
`eca-herdr` skill (`../eca-herdr/SKILL.md`) sit beside `hcs`'s real file.
For `hc` itself, run `hc --skill`.

## Rules agents got wrong

- **Check your address first.** `$HC_TERMINAL_ID` is the address children
  `hc send` their report to. It is set in a herdr tab; an ECA chat needs a
  goatbetween tab first (the `eca-herdr` skill). Without it, `hcs launch`
  warns, children report on screen only, and an ECA child can't report at all.
- **`hcs launch` exits 1 when a tab did not start or did not get its task**
  (a `launch failed` or `task NOT sent` line). Don't relaunch or resend
  blindly: `hc read <bead>` first, since the task may have arrived anyway.
  The same goes for any `hc send`: when you are unsure that it arrived, read
  the screen instead of sending again.
- **An ECA child is ready when its tab has its chat** (the `eca.chat` label
  in `hc get <bead>`), not when its tab is idle: a send before that reaches
  the chat without your address. `hcs launch --agent eca` waits for it; do
  the same when you send by hand.
- **Children report to you with `hc send`: don't poll or sleep.** Wait with
  `hc wait --children any` (in an ECA chat, end your turn), not with `sleep`
  loops or repeated `hc read` or `hc ls`.
- **An ECA tab has no transcript.** `hc read` shows only its status line and
  `hcs wait` errors on it. Look at the chat in Emacs, or ask the child to
  `hc send` you what you need.
- **`blocked` means the user is being asked** something in the child's tab
  (a permission dialog). Leave it to them: don't answer it with `hc keys`,
  interrupt it or kill it.
- **Close only what you started.** `hc ls` lists the user's other terminals
  too; run `hcs done` (or `hc kill`, `hc rm`) only on your own children.

## A VM is up: subagents MUST run in it

**Before launching anything, run `hc machine ls`.** A machine there is a VM that
`bin/herdr-smolvm` booted and registered. A VM is up only because the user
is working on something sensitive and wants agents confined to it. So when
one is up for this project, every subagent runs in it, with `--on <machine>`
on **every subcommand** that touches tabs — `launch`, `wait`, `resume`,
`hold` and `done` (hc finds a machine's terminals only as
`<machine>/<bead>`, never by bare name). Never launch on the host instead:

- **Not even when it is easier or a VM launch fails.** If the VM child can't
  start or is stuck (for example claude shows `Not logged in`), tell the user
  and stop; don't retry on the host.
- **Which machine.** If there is one, use it. With several, use the one
  named after the project folder (herdr-smolvm names a VM
  `<folder>-<8 hex chars>`). If that doesn't settle it, ask the user.
- **No machine listed** means no VM is up: launch as usual, without `--on`.

```sh
hcs launch --on <machine> [--cwd <repo>] <bead>...
hcs wait   --on <machine> <bead>...
hcs done   --on <machine> <bead>...
```

`--cwd` is a path in the VM; herdr-smolvm mounts the project at the same path
as on the host, so the default (the current directory) is right, as long as it
is inside the mounted project. The VM sees the project's beads, so the bead
works the same. Raw `hc` calls on those children (`hc send`, `hc read`,
`hc interrupt`) need the `<machine>/<bead>` address too.

Everything below is the same with `--on <machine>` added.

## Happy path

1. **Write the task into a bead.** The child receives the bead id and its
   title, so the bead must hold everything:
   - the goal and the context the child needs;
   - its scope: which files are its own, and what not to touch;
   - the acceptance criteria and how to verify them;
   - what to deliver.

   Use `bd create … --description` for a new bead, or `bd update <id>
   --description` for an existing one.
2. **Launch:** `hcs launch [--on <machine>] [--cwd <repo>] [--agent opencode] <bead>...`. This
   starts one interactive Claude per bead (or opencode on
   `inco/glm-5.3-flash:fast` with `--agent opencode`, or a new ECA chat in
   a goatbetween tab with `--agent eca`, never with `--on`). Each one is named after
   its bead, gets its own tab, and receives the protocol through the
   `subagent` (or `subagent-opencode`) template: claim the bead and do it. When
   stuck or with a question, it asks the user in its tab and keeps going. When
   done, it does the ending the bead's dispatch notes set — close the bead, or
   stay open and add a `REPORT: done — …` note — and always ends that final
   message with an on-screen `REPORT: done — …` line, which `hcs wait` returns
   on. When `$HC_TERMINAL_ID` is set (you run in a herdr tab or a chat with a
   goatbetween tab), the task also asks the child to `hc send` that line to
   you; without it, `hcs launch` warns, and an ECA child can't report at all.
3. **Collect.** With `$HC_TERMINAL_ID` set, prefer `hc wait --children any`
   (next child's news) or `--children all`, one call per tool call in the
   foreground: a report arrives as a message to you, `<hc from="t7
   <bead>">REPORT: done — …</hc>`, and `reason: timeout` is only a check-in
   (details in the `eca-herdr` skill, step 3). In an ECA chat, end your turn
   instead: each report arrives as a new prompt. `hcs wait` below reads the
   children's screens instead; it still works for Claude and opencode
   children, but an ECA tab has no transcript, so it errors on one.

   **Wait on screens:** `hcs wait [--on <machine>] <bead>...`. Run it in the **foreground**, with a
   long shell-tool timeout (`timeout: 1800000`). It waits the beads serially,
   in the order given, printing one line per child —
   `<bead>: <hc status|idle> | <report>` on a new `REPORT: done` line,
   `<bead>: tab closed[ | <report>]` when the tab closed, or
   `<bead>: hc error: <message>` on hc trouble. A bead with no tab at all
   gets 5 s of grace, re-checked every second, before `tab closed` (one
   `no tab yet` note on stderr), in case the wait ran before its launch.
   Everything else (questions to the user, idle turns) keeps it waiting; a
   permission dialog prints one `blocked` note on stderr and keeps waiting.
   **If your shell tool caps its timeout** (ECA's stops at 600 s), the wait
   may be killed before every child reports. A rerun is safe, because each
   line is printed and flushed before its report counts as returned. But
   rerun it with **only the beads that haven't printed a line yet**: a bead
   whose report you already got waits for a *new* report, and since the wait
   is serial, it would block the beads after it.
   You never handle a stuck child: the user answers it in its tab, or closes
   the tab if it gives up. The report carries no bead fields: confirm the
   line against the bead with `bd show`.
4. **Close:** `hcs done [--on <machine>] [--force] <bead>...` (this kills the terminal and
   removes it). It first waits up to `report_grace` (10 s, `hcs.json`; less once the user
   has closed every live tab) so the user can see a report, then skips a held tab and the tab focused in the visible Herdr window: the user
   is reading it. A `<bead>: held …; skipped` or `focused …; skipped` line is not an error;
   the user closes that tab. When they say "wait, I'm reading", run `hcs hold <bead>`
   (a bare `hcs hold` holds the focused tab; typed in a child's tab, that tab). Never use `--force` on a skipped tab: that
   kills it under their eyes (`--force` drops the grace and the focus skip; a held tab
   stays even then, and only the user closes it).

## Steering

To send a child more work, its tab must still be open, either mid-task or
after its report but before `hcs done`. Send the follow-up, then wait as
usual:

```sh
hc send <bead> 'Follow-up from the orchestrator: <what to do>. When done, send
me a new REPORT line: hc send '"$HC_TERMINAL_ID"' "REPORT: done — <summary>"'
                                                     # in a VM: <machine>/<bead>
hc wait --children any        # or: hcs wait <bead> (not for an ECA child)
```

- **Always ask for a new REPORT line.** A child writes `REPORT: done` only when
  its bead is finished. After its first report, the bead is already closed, so
  without that request it never writes another one and `hcs wait` blocks.
- `hcs wait` returns only on a report it hasn't returned before. It counts the
  reports already returned in the tab's `hcs.seen` label, so the old report
  still on screen doesn't count. It returns on the child's next `REPORT: done`
  line, not when the turn ends. To wait for just the turn your send started,
  run `hc wait <bead>` yourself.
- Several children at once: send each its follow-up first, then a single
  `hcs wait <bead>...` collects them in order.
- If the task changes, update the bead, then
  `hc send <bead> 'bead <id> was updated; re-read it'`.
- To stop the current turn: `hc interrupt <bead>`.

## After `tab closed`

The user sometimes closes a tab by hand, so a tab that disappears with the
`REPORT:` already on the bead is not a mystery: `bd show <bead>`, and if the
bead is finished, you are done. To continue a child whose tab is gone (`hc
send` can't reach it), run `hcs resume [--on <machine>] [--agent opencode]
<bead>` in the repo the child ran in: it reopens the agent's own session
(`claude --resume`, `opencode --session`) in a new tab. For an ECA child,
reopen the chat in Emacs, then `hcs resume --agent eca --session '<chat id or
title>' <bead>` gives it a goatbetween tab again. Then `hc send` the
follow-up, asking for a new REPORT line, and `hcs wait`. Details, and doing
it by hand: "Resuming a closed child" in `reference.md`.
