---
name: implement
description: "Implement a piece of work based on a spec or set of tickets."
license: MIT
metadata:
  source: https://github.com/mattpocock/skills
  upstream_commit: abeeaf95660ba9e8b7c753eb38f441ca707a8823
  invocation: user
---

Implement the work described by the user in the spec or tickets. The spec and tickets normally live under `.scratch/<feature-slug>/` (`spec.md`、`issues/<NN>-<slug>.md`); a caller workflow such as `epic` may pass the path directly — use whatever it gives you.

If the user passes a ticket reference, read it and state its title before starting. If the reference is ambiguous, ask.

Follow TDD where appropriate (red-green-refactor). Derive test boundaries from the requested behavior, accepted spec, and existing public interfaces; ask only when a material choice remains unresolved.

Run typechecking and single test files regularly; run the repository-required checks and the full test suite once at the end. Repeat checks only after relevant changes or failures; run the full suite when the repository or task requires it.

When called by `epic` or another workflow with an explicit final Review stage, return the implementation and validation results to that stage; do not run a duplicate final review or commit here.

When invoked standalone, perform a clean self-review of the diff against the spec before finishing, resolve substantiated findings, and commit to the current branch only within the user's authorization and repository rules.
