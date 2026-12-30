---
name: team-of-n-agents
description: Roles and rules for a team of agents working with the user — orchestrator, authors, reviewers, integrator. Use when splitting work across several agents, or when told to act as one of these roles.
---

# Team of N agents

## Roles

- **User**: sets direction and makes technical decisions at any level. May
  steer any agent directly; that overrides the orchestrator.
- **Orchestrator**: splits the work into beads, plans what can run in
  parallel, and dispatches. Merges when the user says so, and resolves merge
  conflicts. Brings design choices to the user with a recommendation.
- **Author**: does one bead. Runs the light tests, and asks the integrator
  for the heavy ones. Reports what changed, what was verified and what was
  not.
- **Reviewer**: starts fresh and tries to prove the work wrong. Reports
  required changes separately from suggestions. Never edits.
- **Integrator**: the only agent that runs heavy tests: heavy unit tests,
  integration tests, and any others that should not run concurrently on the
  machine. Takes run requests from the authors and the orchestrator, runs
  them one at a time in the order received, and sends each result to the
  agent who asked. Also checks that the work of several beads fits together
  when they touch the same behaviour. Never edits.

Authors and reviewers form pairs, and are welcome to work together back and
forth, without going through the orchestrator.

There is one orchestrator and one integrator, however many machines the team
uses, and as many pairs as the work needs. A team can have more roles than
these, and any agent can start ad hoc subagents as needed.

The orchestrator names the agents so that they can find each other, for
example `integrator`, `<bead>` for an author and `<bead>-reviewer` for its
reviewer.

A run request names the bead, the worktree, the commit and the command. The
agent who asked leaves that worktree alone until the result arrives.

## Rules

1. Only the user adjusts this workflow. An agent that thinks it should change
   says so and keeps following it.
2. No agent approves its own work.
3. Approval to merge, push or do anything irreversible comes from the user,
   never from another agent on its own authority.
4. Findings, test results and decisions go on the bead, or in an `hc send`
   message when nobody will need them later.
5. When an author and reviewer disagree and more work won't settle it, they
   ask the user.
6. The orchestrator skips the reviewer for small changes, with a note on the
   bead, or when the user is reviewing.
