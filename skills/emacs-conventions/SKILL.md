---
name: emacs-conventions
description: Emacs config code conventions and ECA chat conventions — emacsclient, markdown output (wide tables read badly). Use for files under dotfiles/emacs/
---

# Emacs config conventions (gmarceau/dotfiles)

Applies to `~/dotfiles/emacs/**` and machine-specific `~/dotfiles/<name>/init.el`.
Full reference: `~/dotfiles/emacs/README.md` (largely a changelog after the
Nov 2026 modernization) and the dotfiles top-level `README.md`.

## File roles

| File | Role |
|---|---|
| `core.el` | Package machinery, defaults, perspective; loads the topic files |
| `editing.el` | Navigation/editing commands, global keys, `C-c` personal map |
| `review.el` | Reviewing agent changes (diff-hl, hunk-notes) |
| `dev-tools.el` | compile, apheleia formatting, flycheck, coverage, magit |
| `languages.el` | file types, per-language settings |
| `treesit-lsp.el` | treesit grammars, lsp-mode |
| `agents.el` | Claude Code, ECA, agent-shell |
| `custom.el` | **Owned by Customize** (variables, theme, faces, safe locals), except the settings of the bagatelle packages and their companions: those are `:custom`/`:custom-face` in their `use-package` block |
| `~/dotfiles/<name>/init.el` | Machine-specific, loaded **last** (work laptop, home machine…) |

## Hard rules

- **custom.el is Customize's, except for the bagatelle packages.** Change
  other user options with `M-x customize-variable` (or inside a
  machine-specific `init.el`). Never `setopt` or `use-package :custom` for
  them in shared topic files — Customize writes duplicates back into
  `custom.el`.
- **Bagatelle packages set their options and faces in their `use-package`
  block**, with `:custom` and `:custom-face`: the same lines as the Install
  block of the package's README (personal values aside, such as the lieer
  directory). The block sits between a "verbatim, keep identical" comment and
  `;; End of the Install block.` Change the README and the block together;
  `~/dotfiles/bin/check-bagatelle-readmes` compares them.
- **Add a package** ⇒ add `(use-package NAME :defer t …)` next to its topic
  config. `M-x package-install` alone lets the next `package-autoremove`
  delete it. **Remove** ⇒ delete the form, restart, `M-x package-autoremove`.
- Built-in libraries get `:ensure nil`.
- Machine `init.el` makes its own `use-package` declarations too (before
  running autoremove there); non-ELPA libraries are vendored under
  `~/dotfiles/lisp/`.
- `compile-command` is gone from shared `custom.el`; the work laptop sets
  `(setq-default compile-command "tg plan")` in its machine `init.el`.

## Navigation & search habits

- `M-.` = `xref-find-definitions` (LSP in TS buffers, Lisp backend in elisp,
  TAGS elsewhere), `M-,` go back. `M-]`/`M-[` are unbound.
- Project search: `C-x p g` and friends use **ag**, not grep — write `\b` for
  word boundaries (`\<` `\>` silently match nothing), and beware file names
  containing `:` (skipped, or mask first matches).
- Project files: `C-c f z f` (fzf). Full-text: `C-c f a` (ag). No projectile,
  swiper, or full-ack — they were removed; `C-s` / `M-'` cover buffers.
- Magit diffs structurally with **difftastic** (`difft` on PATH): `M-d` /
  `M-c` in the diff menu, `M-RET` in blame.

## Verification when touching this config

- `M-x byte-compile-file` (or restart) on elisp edits; watch for
  "function unused" warnings in topic files.
- After touching a bagatelle `use-package` block or a README Install block, run
  `~/dotfiles/bin/check-bagatelle-readmes` (it reads each README from
  `~/code/<repo>/README.md`, from the branch checked out there).
- Typescript/TSX and Python rely on the treesit modes — grammar pins live in
  `treesit-lsp.el`; flycheck has all current checkers (ruff, mypy, …).

## Showing results to the user (ECA specifics)

- `emacsclient` is available: when the user asks, or when it genuinely helps,
  send changes to the user by opening them in Emacs. `emacsclient -n <path>`
  pops a buffer (a full file, a diff file, a scratch of notes) — use it for
  things a chat excerpt wouldn't carry well; without `-n` the call blocks
  until the user closes the buffer.
- In ECA the agent's output appears in markdown-mode which doesn't flow the
  cells automatically. Flow them to avoid tables rendering super wide.
