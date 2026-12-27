---
name: desk
description: Send desktop progress, local notifications, or queued decisions to the user on their Quickshell desktop. Use for explicit desktop communication or a long-running task the user wants to monitor.
---

# Desktop communication

Use `desk progress 25 "Running tests"`,
`desk attention "Sign in to the test browser"` and `desk done "Tests passed"` to
update the same card. `desk clear` removes the update. Automatic provider state
stays visible. `desk notify "Build finished"` sends a normal notification.

For a non-sensitive local choice, run
`desk ask --timeout 600 "Which layout?" Compact Wide`. The user opens Agent
Center with Super+A. The command blocks until then, so run it in the background
or give your shell tool a longer timeout than `--timeout`. The choice arrives on
stdout. Exit 1 means cancelled, 124 means timeout and 2 means the command
failed. None of them grants approval. Never answer your own request. Use the
host approval flow for privileged actions and secrets. Keep ordinary chat
questions in chat.

`desk review ./changes.diff` presents a local UTF-8 text file up to 32 KiB and
returns Reviewed or Needs changes. Check for private content before showing it.
Use `desk -n NAME ...` across commands when the shell lacks a thread ID.
