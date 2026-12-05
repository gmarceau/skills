---
name: hc-subagents
description: Launch and steer interactive AI subagents through Herdr (`hc`) — one visible tab per bead, launched, collected and closed with the `hcs` helper. Use whenever spawning subagents (planning, review waves, parallel implementation) instead of in-process or -p mode agents; assumes the user watches each subagent tab. If `hc machine ls` shows a VM (herdr-smolvm), subagents must run in it, never on the host.
---

# Subagents run through Herdr's `hc` and the subagent utility `hcs`, one per bead

The user watches each subagent in its own Herdr tab, answers its questions and
steers it. So never spawn subagents invisibly in-process (for example with a
harness's native spawn tool). If something fails, or you need to do something
`hcs` doesn't cover, read `reference.md`.

If `hcs` is not on PATH, run `ln -sf <this skill's base dir>/hcs ~/.local/bin/hcs`.

## A VM is up: subagents MUST run in it

**Before launching anything, run `hc machine ls`.** A machine there is a VM that
`bin/herdr-smolvm` booted and registered. A VM is up only because the user
is working on something sensitive and wants agents confined to it. So when
one is up for this project, every subagent runs in it, with `--on <machine>`
on **every subcommand** that touches tabs — `launch`, `wait`, `resume`,
`hold`, `release` and `done` (hc finds a machine's terminals only as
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
   `inco/glm-5.3-flash:fast` with `--agent opencode`). Each one is named after
   its bead, gets its own tab, and receives the protocol through the
   `subagent` (or `subagent-opencode`) template: claim the bead and do it. When
   stuck or with a question, it asks the user in its tab and keeps going. When
   done, it closes the bead and ends with a `REPORT: done — …` line.
3. **Wait:** `hcs wait [--on <machine>] <bead>...`. Run it in the **foreground**, with a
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
   removes it). Run it in the **foreground**, with a shell timeout above `focus_wait_max`
   (`timeout: 600000` under ECA): a reported tab is protected — it first gets `report_grace`
   (10 s) to be noticed, a held one (`hcs hold <bead>...`, set any time; a bare `hcs hold`
   holds every reported host tab) is skipped — a `<bead>: held (the user is reading it);
   skipped` line is not an error — and a pane focused in the visible Herdr window is waited
   out, at most `focus_wait_max` (5 min) for the whole call. The user closes a held tab when
   done reading; `hcs release <bead>` unholds; when they say "wait, I'm reading" in the chat,
   run `hcs hold <bead>` yourself (with `--on` in a VM: VM tabs get no focus protection).
   While `hcs done` runs, a planner can't hold anything: the protections it sees are only the
   focus wait, the user's own shell `hcs hold`, and (`prompt_hold: true`) a typed hold — and a
   `hcs done` killed by the caller's timeout leaves the tab standing, so hold it, then rerun.
   With `prompt_hold: true` in hcs.json (off by default), typing `hold` unsent in a tab's
   input area holds it the same way; Esc (backspace under opencode) clears it. Never rerun `hcs done --force` to clear
   a held tab: that kills it under their eyes. Tabs that never reported skip
   the grace but keep the same protections.

## Steering

To send a child more work, its tab must still be open, either mid-task or
after its report but before `hcs done`. Send the follow-up, then wait as
usual:

```sh
hc send <bead> 'Follow-up from the orchestrator: <what to do>. Then end your
message with a new line: REPORT: done — <summary>'    # in a VM: <machine>/<bead>
hcs wait <bead>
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
(`claude --resume`, `opencode --session`) in a new tab. Then `hc send` the
follow-up, asking for a new REPORT line, and `hcs wait`. Details, and doing
it by hand: "Resuming a closed child" in `reference.md`.
