---
name: bead-draft
description: Draft a project as a bullet list of beads (bd issues). Use when asked to draft a bead list or plan work. $SCOPE describes the project or scope.
---

# Draft a bead list

`$SCOPE` = the project or scope; if empty and unclear, ask what to build. Skim
the repo, `bd list` and `bd memories`.

1. Settle the design with the user first, ask questions as needed. If helpful,
   offer to build a throwaway prototype as plan of the plan.
2. Pick a testing strategy: test layers, mock seams, and the per-bead gate.
3. Make a plan in strategy order: scaffolding + gate, non-walking skeleton
   (types, stubs, docstrings) for the user's review, walking skeleton, then
   vertical slices where appropriate. Horizontal only for shared layers, and
   even then first look for a vertical approach. Each bullet: what it delivers
   and the tests that must pass.
4. Provide a draft plan as a bullet list, titles in bold, each with a very
   concise description.
5. Docs land inside each code bead. Only use dedicated documentation bead if
   there is a good reason, but ask first. Include beads for heavy integration
   tests, and manual integration tests, as appropriate, if helpful.
6. Offer a subagent plan review: testing strategy, verticality, possible
   simplifying assumption, bead size, parallelism
7. Present the list for review; on approval, create the beads with bd — epic +
   children, dependencies from the draft. The user's rulings go in the epic; each
   bead must make sense to an agent that has not seen the chat.
