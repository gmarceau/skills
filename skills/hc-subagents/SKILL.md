---
name: hc-subagents
description: Launch and steer interactive AI subagents through Herdr (`hc`) — background runs with named tabs, wait/read collection, REPORT line verification, and steering/interruption. Use whenever spawning subagents (planning, review waves, parallel implementation) instead of in-process or -p mode agents; assumes the user watches each subagent tab.
---

# Subagents run through `hc` (Herdr desktop app)

Launch subagents with `hc`, so they appear in the Herdr desktop app. Never
spawn them invisibly in-process (e.g. harness-native spawn tools): the user
watches each subagent in its tab, answers its questions, and steers it.
Everything below serves that.

## 1. Launch

```sh
hc run --bg --name <name> \
  --label herdr.space=<space-id> --label herdr.tab=<fresh-tab-id> \
  -- claude --permission-mode auto '<task>'
```

- **Interactive, never `claude -p`.** Print mode (`-p`) shows nothing until it
  exits, so the tab stays blank and the agent can't be steered. Other agent
  CLIs (e.g. `opencode`) are fine, in their interactive mode.
- **Prompt last, no `--allowedTools`.** That flag takes several values and
  swallows a prompt placed after it.
- **Labels give the agent its own tab.** `<space-id>` is the `active` value in
  `~/.config/herdr-app/view.json`; any tab id Herdr doesn't know becomes a new
  tab. Launched from inside a Herdr terminal, the labels are optional — the
  agent already shows in the parent tab. Launched from an editor, it is
  invisible without them.

## 2. Write the task

Every task says:

- The **user is watching** and may steer you.
- The **scope**: the bead to work on, which files are yours, what not to touch.
- When done or stuck, end your final message with one line:
  `REPORT: done|stuck|question — <one-line summary>`,
  and put the details in the bead (`bd close --reason …`, or
  `bd update --notes …` when stuck).
- Only if the planner runs inside hc (`$HC_TERMINAL_ID` is set): then run
  `hc send <planner-id> "<the REPORT line>"`. Write the actual id into the
  task, so the child never has to look it up.

## 3. Wait and collect

An interactive agent doesn't exit when done. `hc wait` returns when its turn
ends — either finished or waiting on the user.

- **In an editor session:** run `hc wait <name> --timeout 3600` as a
  background job, and keep working or talking with the user meanwhile.
- **In herdr-core:** `hc wait --children any`. A wake-up with
  `reason: message` is a child's report arriving; `reason: timeout` is just a
  check-in, so wait again.

Then `hc read --lines 60 <name>` and look for the REPORT line:

- **Found:** confirm it against the bead.
- **Missing:** the child is mid-conversation with the user; leave it be.

Steer with `hc send <name> '<text>'` or interrupt with `hc interrupt <name>`.

## 4. Close

Once the work is done and you have read the output: `hc kill <name>`, then
`hc rm <name>`. Don't launch with `--rm` — the tab would vanish on kill,
before you could read it.

Leave a tab open only when the user asks.
