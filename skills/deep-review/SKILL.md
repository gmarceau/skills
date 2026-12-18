---
name: deep-review
description: Deep multi-theme code review via parallel subagents, then beads for fixes, an ordering plan, parallel dispatch, and joint review. Use when asked to deep-review a codebase or run the review-epic workflow. Optional $ARGS lists extra themes or a scope.
---

# Deep review workflow

Requires bd (beads) for tracking. Scope comes from `$ARGS` (paths, or a description the user gives). If `$ARGS` names no scope, guess the most likely one and confirm it with the user before starting; the default guess is the repo's new, uncommitted code: `git diff HEAD` (staged or not) plus untracked non-ignored files, skipping obviously-not-code files (notes, scratch). Themes: default six below plus any from `$ARGS`.

## 1. Review — one subagent per theme, in parallel

Default themes:
1. Code quality
2. Functional decomposition including "say what you do; do what you say"
3. Data modeling
4. Docstrings — brief and precise, TLDR-like
5. Mock-based testing strategy
6. Candidate simplifying assumptions, in the spirit of KIS (Keep it Simple)

Each subagent: read the code, return concrete findings only (file:line, why it matters, suggested fix). No edits.

## 2. Review with the user

Present findings grouped by theme; user accepts/rejects each.

## 3. Beads

Create an epic + one child bead per accepted finding (description = finding). Set dependencies from the ordering logic.

## 4. Ordering plan — one subagent

Produces implementation order with parallelism (phases; parallel only where file-disjoint). Save it durably: `bd update <epic> --append-notes="Order: ..."`. Review the plan with the user.

## 5. Dispatch — waves of subagents

- One wave = all file-disjoint beads in parallel; same-file beads stay serial in one subagent.
- Per bead: `bd update --claim` → implement → gates green (`task check` / tests + linters) → commit explicit paths only (`git add <paths>`, never `-A`; message + `Bead: <id>`; no push) → `bd close`.
- Models: default to glm-5.3-flash:fast. Reach to Claude Opus or glm-5.3 for extra hard tasks
- If a subagent dies: resume via its `chat_id` with a state recap, don't restart.
- Append progress notes to the epic per phase.

## 6. Review together

Independently verify (rerun gates, spot-check diffs, `bd list`). Summarize what landed; user decides on close/push/sync.
