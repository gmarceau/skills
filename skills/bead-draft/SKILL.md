---
name: bead-draft
description: Draft a project as a bullet list of beads (bd issues) that follows a testing strategy, vertical slices where appropriate. Use when asked to draft a bead list or plan work as beads. $ARGS describes the project or scope.
---

# Draft a bead list

`$ARGS` = the project or scope; if empty and unclear, ask what to build. Skim
the repo and `bd memories` when one exists.

1. Pick a testing strategy: test layers, mock seams, and the per-bead gate.
2. Make a plan in strategy order: scaffolding + gate, walking skeleton, then
   vertical slices where appropriate (horizontal only for shared layers). Each
   bullet: what it delivers and the tests that must pass.
3. Provide a draft plan as a bullet list, titles in bold, each with a very
   concise description.
4. Include beads that update the documentation alongside the code work, to avoid
   accumulating a backlog of doc work. Include beads for manual integration tests,
   where appropriate.
5. Present the list for review; on approval, create the beads with bd — epic +
   children, dependencies from the draft.
