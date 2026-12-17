# eca-herdr

ECA chats as herdr-core terminals: agents in the ECA harness run, steer, wait
on and read each other through the normal `hc` CLI, with the herdr skill set,
without running inside herdr-core. `hcs` becomes unnecessary.

## Pieces

- `hc` (this folder) is an interposer for the `hc` CLI. A terminal name found
  in `~/.cache/eca-herdr/registry.json` is served against ECA chats through
  `emacsclient`; every other name and verb is exec'd against the real hc
  unchanged. Real terminals and ECA chats mix in one CLI.
- `subagent-eca.md` is the subagent template (same protocol as hc-subagents'
  `subagent.md`), linked into `~/.config/herdr-core/templates/` by install.
- `eca-herdr.el` lives in the eca-emacs repo: it owns the registry, creates
  the chats, and submits/reads/statuses them.

## Install

    skills/eca-herdr/hc install

That symlinks this script as `~/.local/bin/hc`, records the real hc's path in
`~/.config/eca-herdr/real-hc` (it refuses to overwrite a non-symlink `hc`;
herdr-core's own `~/.local/bin/hc` link is recorded by its target and kept in
`~/.config/eca-herdr/replaced-link`), and links the template. `hc uninstall`
undoes all three and puts herdr-core's link back. Herdr's `hc update` may
re-point `~/.local/bin/hc` and so silently uninstall the shim: re-run install. eca-emacs must load
`eca-herdr.el` (it is part of the package; the shim also `(require`s it).

## Use

    hc run --bg --name w1 --cwd <repo> subagent-eca '<bead>: <title>'
    hc wait w1          # returns at the turn's end
    hc read w1          # the chat's transcript
    hc send w1 'follow-up ...'
    hc get w1; hc label w1 hcs.seen=1; hc kill w1; hc rm w1

A worker is an ECA chat: it opens invisibly in Emacs (see `eca-chat-select`),
gets the protocol as its first prompt, and can itself `hc run` ECA children.
`hc wait` returns when the chat stops loading (eca-chat sets loading before
`hc send` returns, and keeps it set across a queued prompt, so a wait after a
send waits for that send's turn), or when it blocks on an approval or a
question. `--output X` returns when X shows anew after the wait started.

## Notes and limits

- One Emacs, the default server socket. No `--on` machines for ECA runs.
- `hc send` while the chat is busy queues the text (like a paste); it goes
  out when the turn ends.
- `hc kill` closes the chat buffer; the chat stays server-side and resumable
  (re-register with `M-x eca-herdr-attach-current-chat`).
- Labels (`hcs.seen`, `hcs.hold`, `run --label`) live in
  `~/.cache/eca-herdr/labels.json`, shim-owned; a new run of a name starts
  with only its `--label`s. `hc ls` merges ECA terminals with the real core's.
- A killed (finished) terminal's chat buffer is gone: `hc read` returns empty
  text with `complete: false`.
- `hc send --wait/--if/--force`, `hc wait --children`, attach/keys/interrupt
  go to the real hc, which does not know ECA names (`not_found`).
- Registry misses pass through, so the Herdr app, VMs, templates and every
  other hc feature keep working exactly as before.

## Troubleshooting

- `unavailable` errors: Emacs not running, or `eca-herdr.el` not in
  load-path. Check `emacsclient -e "(require 'eca-herdr)"`.
- A chat died but the terminal says live: its registry entry only flips to
  finished when the buffer dies; `hc get <name>` live-queries the buffer.
- The shim shadowed `hc` somewhere it shouldn't: `HC_REAL_HC` is honored by
  install; bypass with the recorded real path in
  `~/.config/eca-herdr/real-hc`.
