"""Receive provider events without returning decisions or recording conversation content."""

import json
import os
import shlex
import sys
from pathlib import Path

import session as s

# An empty matcher covers all tools. PostToolUse only touches state after a prompt.
COMMON = {
    "SessionStart": None,
    "UserPromptSubmit": None,
    "PermissionRequest": None,
    "PostToolUse": None,
    "Stop": None,
    "Interrupt": None,
    "SessionEnd": None,
}
EVENTS = {
    "codex": COMMON,
    "claude": {
        **COMMON,
        "PreToolUse": "^AskUserQuestion$",
        "PostToolUseFailure": None,
        "StopFailure": None,
        "Notification": "^(permission_prompt|elicitation_dialog)$",
    },
}
TERMINAL = {"Finished", "Interrupted", "Failed", "Ended"}
STATES = {
    "SessionStart": "Ready",
    "UserPromptSubmit": "Working",
    "PermissionRequest": "Attention",
    "Notification": "Attention",
    "PreToolUse": "Attention",
    "PostToolUse": "Working",
    "PostToolUseFailure": "Working",
    "Stop": "Finished",
    "StopFailure": "Failed",
    "Interrupt": "Interrupted",
    "SessionEnd": "Ended",
}


def record(provider, data):
    if not isinstance(data, dict) or data.get("agent_id"):
        return False
    event = data.get("hook_event_name")
    if event not in EVENTS[provider] or (
        event == "SessionStart" and data.get("source") == "compact"
    ):
        return False
    name = s.checked(data["session_id"])
    path = s.directory(name) / "lifecycle.json"
    with s.locked(path.parent, name=".lifecycle.lock"):
        old = s.read(path)
        # A late event from the previous turn must not finish the next one.
        turn = data.get("turn_id")
        if (
            event not in ("SessionStart", "UserPromptSubmit", "SessionEnd")
            and turn
            and old.get("turn")
            and turn != old["turn"]
        ):
            return False
        if event in ("PostToolUse", "PostToolUseFailure"):
            if old.get("state") != "Attention":
                return False
            if old.get("toolId") and data.get("tool_use_id") != old["toolId"]:
                return False
        if event in ("SessionEnd", "Notification") and old.get("state") in TERMINAL:
            return False
        cwd = Path(data.get("cwd") or Path.cwd())
        if not cwd.is_absolute():
            return False
        row = s.owner(provider.title())
        row.update(
            providerSession=name,
            cwd=str(cwd),
            project=cwd.name or "/",
            state=STATES[event],
            turn=turn
            or (
                None
                if event in ("SessionStart", "UserPromptSubmit")
                else old.get("turn")
            ),
        )
        if row["state"] == "Attention":
            row["toolId"] = data.get("tool_use_id") or old.get("toolId")
            row["message"] = f"Input needed in {provider.title()}"
        if event == "UserPromptSubmit":
            row["submitted"] = row["updated"]
        elif event != "SessionStart":
            row["submitted"] = old.get("submitted", 0)
        s.write(path, row)
    return True


def receive(provider):
    # Provider stdout is a control channel. Never print on this path, even on failure.
    try:
        if record(provider, json.load(sys.stdin)):
            s.refresh()
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        return


def merge(row, lifecycle, activity):
    """Keep explicit desk updates for this turn unless the provider needs input or stops."""
    if not lifecycle:
        return
    manual = activity.get("updated", 0)
    state = lifecycle["state"]
    row.update(lifecycle)
    if manual > lifecycle["updated"] or (
        state == "Working" and manual > lifecycle.get("submitted", lifecycle["updated"])
    ):
        row.update(activity)
    else:
        row["progress"] = None
        row["message"] = lifecycle.get("message", "")
        if (
            state == "Finished"
            and activity.get("state") == "Finished"
            and manual > lifecycle.get("submitted", 0)
        ):
            row["message"] = activity["message"]


def configure(action, provider):
    """Merge only our handlers. An uninstall leaves other commands and groups intact."""
    if provider == "codex":
        path = Path(os.environ.get("CODEX_HOME") or s.HOME / ".codex") / "hooks.json"
    else:
        path = (
            Path(os.environ.get("CLAUDE_CONFIG_DIR") or s.HOME / ".claude")
            / "settings.json"
        )
    path = path.resolve()
    original = path.read_bytes() if path.exists() else None
    data = json.loads(original) if original is not None else {}
    hooks = data.setdefault("hooks", {})
    command = shlex.join([str(s.HOME / ".local/bin/agentctl"), "hook", provider])
    installed = []
    for event, matcher in EVENTS[provider].items():
        groups = hooks.get(event, [])
        found = False
        for group in groups.copy():
            handlers = group["hooks"]
            owned = [
                h
                for h in handlers
                if h.get("type") == "command" and h.get("command") == command
            ]
            if owned:
                found = True
                if action == "remove":
                    group["hooks"] = [h for h in handlers if h not in owned]
                    if not group["hooks"]:
                        groups.remove(group)
        if found and action == "remove":
            if not groups:
                del hooks[event]
        elif found:
            installed.append(event)
        elif action == "install":
            new = {"hooks": [{"type": "command", "command": command, "timeout": 2}]}
            if matcher:
                new["matcher"] = matcher
            hooks.setdefault(event, []).append(new)
            installed.append(event)
    if action != "status":
        if not hooks:
            data.pop("hooks", None)
        if data != (json.loads(original) if original is not None else {}):
            path.parent.mkdir(parents=True, exist_ok=True)
            if (path.read_bytes() if path.exists() else None) != original:
                raise RuntimeError(f"{path} changed while merging hooks. Retry.")
            s.write(path, data, pretty=True)
    return {
        "path": str(path),
        "configured": installed,
        "disabled": bool(data.get("disableAllHooks")),
    }
