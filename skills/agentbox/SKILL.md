---
name: agentbox
description: Use when driving a GUI app on this machine — clicking, typing, or screenshotting a real desktop app to test or demonstrate it — so the input lands in a nested session instead of the user's live desktop.
---

# Driving GUI apps with agentbox

`agentbox` (this skill's `bin/agentbox`, on `PATH` once `scripts/install.sh` has
run) starts a throwaway nested Hyprland session and injects input into it
through the compositor's own protocols (`wtype`, `wlrctl`, `hyprctl`), scoped to
that session's `WAYLAND_DISPLAY`. The user keeps their keyboard, mouse and
screen while the box is driven. Every input subcommand refuses to run when no
box is up, so it can never leak onto the real desktop.

It needs a Hyprland host session with `wtype`, `wlrctl` and `grim` installed,
plus the window rule named under **Facts that bite**.

`agentbox -h` is the command list. What follows is how to use it well.

## The loop

1. **Start**: `agentbox start [-s WxH] [cmd...]`, then `agentbox run <cmd...>`
   for more apps.
2. **Wait for the window**: poll `agentbox windows` until the app's class shows
   up. GUI apps take seconds, and acting before the window exists clicks on
   nothing.
3. **Read the geometry**: `agentbox windows` gives each window's `at:` and
   `size:`; `agentbox geometry` gives the output size. Derive every coordinate
   from these.
4. **Look**: `agentbox shot <file.png>`, then read the PNG. Screenshot pixels
   are box coordinates 1:1, so locate the target in the image and click those
   numbers.
5. **Act**: `agentbox at <x> <y>` (move + click), `agentbox type <text>`,
   `agentbox key <key>`.
6. **Verify**: another `shot`, plus whatever the app changed on disk or in a
   process.
7. **Stop**: `agentbox stop`. A forgotten box leaves a compositor and its apps
   running.

## Facts that bite

- **Focus follows the cursor** inside the box, so a `move` or `at` changes which
  window receives the next `type`. Point at the window you mean to type into.
- **`key` takes xkb keysym names**: `Return`, `Tab`, `Escape`, `BackSpace`, and
  `mod+key` forms like `ctrl+c` or `ctrl+shift+t`. `type` is for literal text.
- **Clicks cannot hold.** `wlrctl` pairs press and release in one event, so
  drag-and-drop is unavailable; report that rather than approximating it with
  moves.
- **`-s` is a request.** The box renders into a host window whose size sets the
  resolution; `agentbox geometry` after start is the truth.
- **XWayland works**: the box runs its own X server, and `agentbox env` exports
  its `DISPLAY`, so `xdotool` and other X tools act on the box. Without that env
  they act on the real desktop.
- **Any Wayland tool can join the box** with `eval "$(agentbox env)"` — `grim`,
  `wl-copy`, `wtype`, `wlrctl`.
- **A hidden box still renders**, via the `class:aquamarine` rule in
  `~/.config/hypr/windowrules.lua`. If `shot` reports no frame, that rule went
  missing.

## Scope

Keep GUI work in the box. Driving the real session takes the user's cursor and
keyboard away mid-task, so ask first and say what will be unusable while it
runs.
