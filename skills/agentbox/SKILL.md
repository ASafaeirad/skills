---
name: agentbox
description: Drive, test, or screenshot GUI apps on this Hyprland machine in a disposable desktop per agent. Use for native apps or a browser the user wants to watch.
---

# Drive a private desktop

Use `agentbox status`, then `agentbox start -s 1280x800` if needed. Sessions
default to AGENTBOX_NAME, T3CODE_THREAD_ID, CLAUDE_CODE_SESSION_ID,
CODEX_THREAD_ID, then default. For concurrent work without unique IDs, use
`agentbox -n NAME COMMAND` consistently. `agentbox list` shows existing boxes.

1. Launch with `agentbox run COMMAND ...` or `agentbox browser URL` (disposable
   Chromium profile). Avoid apps that forward to an existing host instance.
2. Wait for the app in `agentbox windows`. Read `agentbox geometry` for actual
   dimensions. Inspect `agentbox shot` using the printed PNG path.
3. Use `agentbox at X Y`, `agentbox type TEXT`, `agentbox key ctrl+s` or
   `agentbox scroll DY`. Focus follows the pointer. Drag is unavailable.
4. Verify with a new shot, app output or `agentbox logs`. Stop your own box with
   `agentbox stop` after the test unless the user is reviewing it. Closing the
   box ends its GUI apps. Stop servers and other windowless commands yourself.

## Human handoff

Boxes start hidden. The user can watch from Super+A, take over for login, then
release. During takeover wait for release before interacting. Do not release on
the user's behalf. Automatic cleanup runs about 30 minutes after the owning
agent exits, or after inactivity if ownership is unknown. Manual control
suspends cleanup.

Input and screens are separated. Files, credentials, the session bus and host
permissions still belong to the same user. Keep private data out of screenshots.
For another Wayland tool use
`exports=$(agentbox env) && (eval "$exports" && COMMAND)`. Never fall back to
driving the real desktop without explicit permission.
