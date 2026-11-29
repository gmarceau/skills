---
name: emacs-conventions
description: How Guillaume's Emacs config (gmarceau/dotfiles, Emacs 31) is organized and edited — topic-file layout, Customize-owned custom.el, use-package add/remove discipline, xref/ag/fzf navigation, review/dev-tools. Use when reading, fixing, or extending any file under dotfiles/emacs/ or machine init.el.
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
| `custom.el` | **Owned entirely by Customize** (variables, theme, faces, safe locals) |
| `~/dotfiles/<name>/init.el` | Machine-specific, loaded **last** (work laptop, home machine…) |

## Hard rules

- **custom.el is Customize's.** Change user options with
  `M-x customize-variable` (or inside a machine-specific `init.el`). Never
  `setopt` or `use-package :custom` in shared topic files — Customize writes
  duplicates back into `custom.el`.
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
- Typescript/TSX and Python rely on the treesit modes — grammar pins live in
  `treesit-lsp.el`; flycheck has all current checkers (ruff, mypy, …).
