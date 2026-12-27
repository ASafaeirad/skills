---
name: agentctl
description: Discover this Arch desktop, agent sessions, resource limits, tool paths and Quickshell IPC. Use for desktop integration, environment drift, or diagnosing missing tools and build resource limits.
---

# Agent environment

Run `agentctl context --json` in the relevant worktree. Check the branch,
session, XDG paths, available memory and shared cgroup limits before an
expensive build. Treat context as local data and avoid publishing it.

- `agentctl capabilities --json` lists installed tools and available IPC
  targets.
- `agentctl doctor` detects missing desktop tools, disconnected IPC and
  differences between shell and systemd user paths. Inspect differences before
  editing files.
- `agentctl list` shows session summaries. Running means a scope or box exists.
  Ready, Working, Attention, Finished, Interrupted, Failed and Ended come from
  provider hooks. Finished means the turn stopped, without a guarantee of
  success. JSON includes local review content and is intended for Agent Center.
- `agentctl center` toggles the panel on the live desktop. Open it on user
  request.

## Lifecycle hooks

Use `agentctl hooks status` for registrations. To set up or remove them on
request, use `agentctl hooks install` or `agentctl hooks remove`, optionally
followed by `claude` or `codex`. Existing unrelated hooks are preserved. Codex
requires the user to review new entries in `/hooks`. Check a fresh session after
a change. Status shows configuration only, not trust.

Provider events update Agent Center without storing prompts, responses or tool
arguments. Permission requests stay in the provider. The panel only flags them
for attention. Use `desk progress` for a specific task and percentage.

Use the agentbox skill for GUI tests and desk for desktop communication.
