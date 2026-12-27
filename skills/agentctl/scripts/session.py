"""Private, ephemeral state shared by agentctl, agentbox and desk."""

import argparse
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

os.umask(0o077)
runtime = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"))
ROOT = runtime / "agent-center"
CGROUP = Path("/sys/fs/cgroup")
HOME = Path.home()


class HelpFormatter(argparse.HelpFormatter):
    def add_usage(self, usage, actions, groups, prefix=None):
        super().add_usage(usage, actions, groups, prefix or "Usage: ")


def checked(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,95}", name):
        raise ValueError("invalid session or request name")
    return name


def provider_name():
    if os.getenv("CLAUDE_CODE_SESSION_ID"):
        return "Claude"
    if os.getenv("CODEX_THREAD_ID"):
        return "Codex"
    return "Local"


def nested_provider(provider, scope):
    # A CLI started from another provider can inherit its T3 thread and scope.
    return (provider == "Claude" and scope.name.startswith("t3code-codex-")) or (
        provider == "Codex" and scope.name.startswith("t3code-claude-")
    )


def identity():
    for key in (
        "AGENTBOX_NAME",
        "T3CODE_THREAD_ID",
        "CLAUDE_CODE_SESSION_ID",
        "CODEX_THREAD_ID",
    ):
        if key == "T3CODE_THREAD_ID" and nested_provider(provider_name(), group()):
            continue
        if value := os.getenv(key):
            return checked(value)
    return "default"


def directory(name):
    path = ROOT / checked(name)
    for folder in (ROOT, path):
        folder.mkdir(exist_ok=True, mode=0o700)
        if (
            folder.is_symlink()
            or folder.stat().st_uid != os.getuid()
            or folder.stat().st_mode & 0o077
        ):
            raise ValueError(f"unsafe runtime directory {folder}")
    return path


@contextlib.contextmanager
def locked(path, name=".lock"):
    with (path / name).open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def read(path):
    try:
        return json.loads(path.read_text())
    except FileNotFoundError:
        return {}


def write(path, data, *, pretty=False):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as tmp:
        json.dump(data, tmp, indent=2 if pretty else None, ensure_ascii=False)
        if pretty:
            tmp.write("\n")
    os.replace(tmp.name, path)


def query(*args):
    return subprocess.check_output(
        args, timeout=5, text=True, stderr=subprocess.DEVNULL
    ).strip()


def refresh():
    try:
        subprocess.run(
            ["qs", "-c", "skill", "ipc", "call", "agents", "refresh"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=0.5,
        )
    except (OSError, subprocess.SubprocessError):
        pass


def group():
    return CGROUP / Path("/proc/self/cgroup").read_text().strip().split(":", 2)[
        2
    ].lstrip("/")


def owner(provider=None):
    provider = provider or provider_name()
    scope = group()
    nested = nested_provider(provider, scope)
    return {
        "t3Thread": None if nested else os.getenv("T3CODE_THREAD_ID"),
        "providerSession": os.getenv("CLAUDE_CODE_SESSION_ID")
        or os.getenv("CODEX_THREAD_ID"),
        "project": Path.cwd().name,
        "cwd": str(Path.cwd()),
        "provider": provider,
        "scope": str(scope) if not nested and scope.name.startswith("t3code-") else "",
        "ownerProcess": agent_process(),
        "updated": time.time(),
    }


def agent_process():
    """Track an ancestor, since children in the same scope can outlive the agent."""
    pid = os.getppid()
    while pid > 1:
        try:
            proc = Path("/proc") / str(pid)
            fields = (proc / "stat").read_text().rsplit(")", 1)[1].split()
            if (proc / "comm").read_text().strip() in (
                "codex",
                "claude",
                "cursor-agent",
            ):
                return {"pid": pid, "started": fields[19]}
            pid = int(fields[1])
        except OSError:
            break
    return None


def alive(box):
    try:
        stat = Path(f"/proc/{box['pid']}/stat").read_text().rsplit(")", 1)[1].split()
        return stat[0] != "Z" and stat[19] == box["started"]
    except (KeyError, FileNotFoundError, ProcessLookupError):
        return False


def running(row):
    """Terminal sessions have no scope of their own, so fall back to the process."""
    scope = row.get("scope")
    return bool(scope and Path(scope).is_dir()) or alive(row.get("ownerProcess") or {})


def main(run):
    # Errors exit 2, since 1 is an answer: desk ask cancelled, doctor not ok.
    try:
        run()
    except KeyboardInterrupt:
        sys.exit(130)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        if isinstance(error, subprocess.CalledProcessError):
            error = f"{error.cmd[0]} failed with exit status {error.returncode}"
        elif isinstance(error, subprocess.TimeoutExpired):
            error = f"{error.cmd[0]} timed out after {error.timeout:g}s"
        print(f"{Path(sys.argv[0]).stem}: {error}", file=sys.stderr)
        sys.exit(2)
