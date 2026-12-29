---
name: debloat
description: Simplify code and verification after experiments, redesigns, or changed requirements. Use when the user wants to retire old paths, prune low-value tests, or prepare a refactor around the chosen design.
---

# Debloat

What would we build if we knew today's requirements from the start? Use that
design to decide what can go. Work within the requested feature or change. For
an audit, report the proposed changes and supporting evidence without editing
files.

## Establish what still matters

Start with the user's latest decisions. Trace the affected flows from entry
points to observable outcomes. Use callers, docs, tests, and history to recover
constraints and explain why competing paths exist.

Separate behavior to preserve, behavior to change, and behavior deliberately
retired. Tie each proposed removal to evidence. A lack of local callers can miss
external consumers, dynamic registration, or stored data. Check those where
relevant. If a product decision is genuinely unclear, preserve the disputed
behavior, ask a focused question, and continue independent work.

## Sketch the simpler design

Describe the surviving flow in concrete terms. Where does each decision live?
Who owns the state? What does a caller need to know? Compare this with the
current code and name the pieces that can disappear. Collapse layers that only
forward calls or select between abandoned alternatives. Keep boundaries that
hide real complexity or isolate a dependency.

## Update verification first

Run the relevant checks before editing and record existing failures. For each
test, fixture, snapshot, or manual check in scope, ask what regression it would
catch under today's requirements.

- Keep checks that protect distinct risks, including edge cases and failures.
- Replace assertions about internal steps with checks at the nearest stable
  interface. For example, when retiring a retry helper, preserve the guarantee
  that a retried order is charged only once.
- Consolidate duplicates only when they catch the same failures. Remove checks
  specific to retired behavior and any fixtures they alone need.
- Cover gaps, including any required response to formerly valid input.

Run the revised checks against the existing implementation. Preserved behavior
should pass. For a missing requirement, confirm the new check fails for the
expected reason. If the user asked only to prepare the refactor, stop here and
give the ordered code changes and any expected failures.

## Simplify and verify

For a cleanup request, carry the refactor through in small steps. Migrate
callers, delete obsolete paths, then follow their dependencies into flags,
configuration, packages, and docs. Remove leftovers once their last use is gone.
Run focused checks after each step. Investigate unexpected failures before
changing expectations.

Search for stale references and run the project's broader checks. Summarize what
disappeared, how the remaining design works, what verified it, and any legacy
behavior retained and why.
