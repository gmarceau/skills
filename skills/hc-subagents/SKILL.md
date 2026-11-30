---
name: hc-subagents
description: Launch and steer interactive AI subagents through Herdr (`hc`) — one visible tab per bead, launched, collected and closed with the `hcs` helper. Use whenever spawning subagents (planning, review waves, parallel implementation) instead of in-process or -p mode agents; assumes the user watches each subagent tab.
---

# Subagents run through Herdr's `hc` and the subagent utility `hcs`, one per bead

The user watches each subagent in its own Herdr tab, answers its questions and
steers it. So never spawn subagents invisibly in-process (for example with a
harness's native spawn tool). If something fails, or you need to do something
`hcs` doesn't cover, read `reference.md`.

If `hcs` is not on PATH, run `ln -sf <this skill's base dir>/hcs ~/.local/bin/hcs`.

## Happy path

1. **Write the task into a bead.** The child receives only the bead id, so the
   bead must hold everything:
   - the goal and the context the child needs;
   - its scope: which files are its own, and what not to touch;
   - the acceptance criteria and how to verify them;
   - what to deliver.

   Use `bd create … --description` for a new bead, or `bd update <id>
   --description` for an existing one.
2. **Launch:** `hcs launch [--cwd <repo>] <bead>...`. This starts one
   interactive Claude per bead. Each one is named after its bead, gets its own
   tab, and receives the protocol through the `subagent` template: claim the
   bead, do it, close it or add notes, end with a `REPORT:` line.
3. **Wait:** `hcs wait [--any] <bead>...`. Run it in the **foreground**, with a
   long shell-tool timeout (`timeout: 1800000`). It prints one line per child,
   for example:
   `<bead>: idle | bead=closed | REPORT: done — … | reason: …`.
   It returns only when the child posts a new `REPORT:` line, its tab is
   closed (`<bead>: tab closed | bead=…`), or hc errors. A turn that ends
   without a report (the child talking with the user, idle) keeps it waiting;
   a permission dialog prints one `blocked` note on stderr and keeps waiting.
   Confirm the line against the bead.
4. **Close:** `hcs done <bead>...` (this kills the terminal and removes it).
   Leave a tab open only if the user asks.

## Steering

- `hc send <bead> '<text>'`, then `hcs wait <bead>`. This waits for the turn
  your send started.
- If the task changes, update the bead, then
  `hc send <bead> 'bead <id> was updated; re-read it'`.
- To stop the current turn: `hc interrupt <bead>`.
