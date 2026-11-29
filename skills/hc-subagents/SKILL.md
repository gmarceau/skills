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
  -- claude --permission-mode auto '<prompt>'
```

`<prompt>` is the short prompt from step 2, not the task itself.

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

## 2. Put the task in the bead, keep the prompt short

The bead is the single record of the task. Write the task there **before**
launching, and never repeat it in the prompt. The user and later agents can
then read it with `bd show`, and it can't drift from what the child was told.

**The bead** (`bd create … --description`, or `bd update <id> --description`
if the bead already exists) holds the whole task:

- the goal and the context the child needs (decisions, prior beads, facts);
- the **scope**: which files are the child's, and what not to touch;
- the acceptance criteria, and how to verify them;
- what to deliver, and where (code, `bd update --notes`, `bd close --reason`).

**The prompt** holds only the protocol, and points at the bead:

```text
You are a subagent. The user is watching this tab and may steer you.
Your task is bead <id>: run `bd show <id>`, claim it with
`bd update <id> --claim`, and do what it says.
When done or stuck, put the details in the bead (`bd close <id> --reason …`,
or `bd update <id> --notes …` when stuck), then end your final message with
one line: REPORT: done|stuck|question — <one-line summary>
```

Only if the planner runs inside hc (`$HC_TERMINAL_ID` is set), add a line to
the prompt: `then run hc send <planner-id> "<the REPORT line>"`. Write the
actual id into it, so the child never has to look it up.

If the task changes mid-run, update the bead, then point the child at it with
`hc send <name> 'bead <id> was updated; re-read it'`.

## 3. Wait and collect

An interactive agent doesn't exit when done. `hc wait` returns when its turn
ends — either finished or waiting on the user.

- **In an editor session (e.g. ECA):** wait in the **foreground**, as a
  blocking shell call with a long tool timeout. Don't use a background job:
  the editor only reports its completion when the user next sends a message,
  so you wake up late or not at all. While you wait, the user can still steer
  the child in its tab, or interrupt you to talk.

  `hc wait` returns at once if the child's *previous* turn is still marked
  done, for example right after you `hc send` it a new instruction. So loop
  until the turn number has advanced past the one you sent from:

  ```sh
  t0=<turn before launch/send, 0 for a fresh launch>
  while :; do
    hc wait <name> --timeout 300 >/dev/null
    read st turn < <(hc get <name> | python3 -c 'import json,sys
  d=json.load(sys.stdin); print((d.get("status") or {}).get("state"), d["turn"])')
    [ "$st" != working ] && [ "$turn" -gt "$t0" ] && break
  done
  ```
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
