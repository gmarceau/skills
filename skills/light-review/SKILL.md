---
name: light-review
description: Multi-theme code review done in-context (no subagents), then beads for fixes, an ordering plan, serial implementation, and joint review. Lighter sibling of deep-review. Use when asked to light-review a codebase. Optional $ARGS lists extra themes or a scope.
---

# Light review workflow

Same scope and themes as deep-review, but no subagents: you do every step in-context, sequentially. Requires bd (beads) for tracking. Scope comes from `$ARGS` (paths, or a description the user gives). If `$ARGS` names no scope, guess the most likely one and confirm it with the user before starting; the default guess is the repo's new, uncommitted code: `git diff HEAD` (staged or not) plus untracked non-ignored files, skipping obviously-not-code files (notes, scratch). Themes: default six below plus any from `$ARGS`.

## 1. Review — theme by theme, in-context

Default themes:
1. Code quality
2. Functional decomposition including "say what you do; do what you say"
3. Data modeling
4. Docstrings — brief and precise, TLDR-like
5. Mock-based testing strategy
6. Candidate simplifying assumptions, in the spirit of KIS (Keep it Simple)

Work through the themes one at a time, reading the code yourself. Concrete findings only (file:line, why it matters, suggested fix). No edits.

## 2. Review with the user

Present findings grouped by theme; user accepts/rejects each.

## 3. Beads

Create an epic + one child bead per accepted finding (description = finding). Set dependencies from the ordering logic.

## 4. Ordering plan

Order the beads yourself into an implementation order following the dependencies. Save it durably: `bd update <epic> --append-notes="Order: ..."`. Review the plan with the user.

## 5. Implement — one bead at a time

Per bead: `bd update --claim` → implement → gates green (`task check` / tests + linters) → commit explicit paths only (`git add <paths>`, never `-A`; message + `Bead: <id>`; no push) → `bd close`.

## 6. Review together

Independently verify (rerun gates, spot-check diffs, `bd list`). Summarize what landed; user decides on close/push/sync.
