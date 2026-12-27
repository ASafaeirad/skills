"""CLI integration tests using an isolated runtime and no desktop IPC."""

import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path
from unittest.mock import patch

SKILLS = Path(__file__).resolve().parents[1] / "skills"
loader = SourceFileLoader("agentbox", str(SKILLS / "agentbox/bin/agentbox"))
agentbox = module_from_spec(spec_from_loader(loader.name, loader))
loader.exec_module(agentbox)


# Pin the cgroup, or results depend on which agent's scope the tests run in.
RUNNER = """
import runpy, sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import session
session.group = lambda: Path("/sys/fs/cgroup/test.scope")
sys.argv = sys.argv[2:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def command(name, *args):
    scripts, entry = SKILLS / "agentctl/scripts", SKILLS / name / "bin" / name
    return [sys.executable, "-IBc", RUNNER, scripts, entry, *args]


class Desktop(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.env = dict(
            os.environ,
            XDG_RUNTIME_DIR=temp.name,
            PATH="/usr/bin",
            T3CODE_THREAD_ID="thread-a",
        )
        self.env.pop("AGENTBOX_NAME", None)
        self.env.pop("CLAUDE_CODE_SESSION_ID", None)
        self.env.update(
            CODEX_THREAD_ID="native",
            CODEX_HOME=str(self.root / "codex"),
            CLAUDE_CONFIG_DIR=str(self.root / "claude"),
        )
        # Intercept refreshes even on hosts where qs is installed.
        fake = self.root / "qs"
        fake.write_text("#!/bin/sh\nexit 0\n")
        fake.chmod(0o700)
        self.env["PATH"] = f"{self.root}:/usr/bin"

    def cli(self, name, *args, check=True, payload=None):
        return subprocess.run(
            command(name, *args),
            env=self.env,
            check=check,
            input=payload,
            timeout=5,
            capture_output=True,
            text=True,
        )

    def question(self, name, *args):
        proc = subprocess.Popen(
            command("desk", "-n", name, *args),
            env=self.env,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.addCleanup(proc.communicate, timeout=3)
        self.addCleanup(proc.terminate)
        return proc

    def hook(self, event, provider="codex", **kwargs):
        data = dict(
            session_id="native",
            cwd="/tmp/example",
            hook_event_name=event,
            prompt="private text",
            **kwargs,
        )
        result = self.cli("agentctl", "hook", provider, payload=json.dumps(data))
        self.assertEqual((result.stdout, result.stderr), ("", ""))

    def rows(self):
        return [
            r
            for r in json.loads(self.cli("agentctl", "list", "--json").stdout)
            if r["name"] in ("native", "thread-a")
        ]

    def test_codex_lifecycle_and_desk(self):
        self.hook("SessionStart")
        self.assertEqual(self.rows()[0]["state"], "Ready")
        self.hook("UserPromptSubmit", turn_id="one")
        self.cli("desk", "progress", "20", "Testing")
        self.hook("PermissionRequest", tool_use_id="approval", turn_id="one")
        self.hook("PostToolUse", tool_use_id="other")
        [row] = self.rows()
        self.assertEqual((row["name"], row["state"]), ("thread-a", "Attention"))
        self.hook("PostToolUse", tool_use_id="approval")
        [row] = self.rows()
        self.assertEqual((row["state"], row["progress"]), ("Working", 20))
        self.hook("Stop", turn_id="one", last_assistant_message="private response")
        self.assertEqual(self.rows()[0]["state"], "Finished")
        self.hook("UserPromptSubmit", turn_id="two")
        self.hook("Stop", turn_id="one")
        self.hook("SessionStart", source="compact")
        [row] = self.rows()
        self.assertEqual((row["state"], row["progress"]), ("Working", None))
        self.hook("Interrupt", turn_id="two")
        self.hook("SessionEnd")
        self.assertEqual(self.rows()[0]["state"], "Interrupted")
        self.assertNotIn(
            "private", (self.root / "agent-center/native/lifecycle.json").read_text()
        )

    def test_nested_claude_keeps_codex_scope_separate(self):
        scope = Path("/sys/fs/cgroup/t3code-codex-test.scope")
        with (
            patch.object(agentbox.s, "group", return_value=scope),
            patch.dict(os.environ, self.env, clear=True),
        ):
            self.assertEqual(agentbox.s.owner("Codex")["scope"], str(scope))
            os.environ["CLAUDE_CODE_SESSION_ID"] = "child"
            self.assertEqual(agentbox.s.owner("Claude")["scope"], "")
            self.assertEqual(agentbox.s.identity(), "child")

    def test_claude_lifecycle(self):
        self.hook("SessionStart", "claude")
        self.hook("UserPromptSubmit", "claude")
        self.hook("PermissionRequest", "claude", agent_id="child")
        self.assertEqual(self.rows()[0]["state"], "Working")
        self.hook("PreToolUse", "claude", tool_name="AskUserQuestion")
        self.assertEqual(self.rows()[0]["state"], "Attention")
        self.hook("PostToolUseFailure", "claude")
        self.assertEqual(self.rows()[0]["state"], "Working")
        self.hook("StopFailure", "claude")
        self.hook("SessionEnd", "claude")
        [row] = self.rows()
        self.assertEqual(
            (row["provider"], row["project"], row["state"]),
            ("Claude", "example", "Failed"),
        )
        self.hook("SessionStart", "claude", source="resume")
        self.hook("SessionEnd", "claude")
        self.assertEqual(self.rows()[0]["state"], "Ended")

    def test_hooks_fail_open(self):
        for text in (
            "not json",
            "{}",
            '{"session_id":"../bad","hook_event_name":"Stop"}',
        ):
            result = self.cli("agentctl", "hook", "codex", payload=text)
            self.assertEqual((result.stdout, result.stderr), ("", ""))
        self.assertEqual(self.rows(), [])

    def test_hook_install_and_remove(self):
        settings = self.root / "claude/settings.json"
        existing = {
            "model": "unchanged",
            "hooks": {
                "PreToolUse": [
                    {
                        "matcher": "Bash",
                        "hooks": [{"type": "command", "command": "rtk hook claude"}],
                    }
                ]
            },
        }
        settings.parent.mkdir()
        settings.write_text(json.dumps(existing))
        self.cli("agentctl", "hooks", "install")
        self.cli("agentctl", "hooks", "install")
        config = json.loads(settings.read_text())
        self.assertEqual(len(config["hooks"]["PreToolUse"]), 2)
        self.assertEqual(len(config["hooks"]["Stop"]), 1)
        hooks = json.loads((self.root / "codex/hooks.json").read_text())["hooks"]
        self.assertNotIn("StopFailure", hooks)
        self.assertIn("SessionEnd", hooks)
        self.cli("agentctl", "hooks", "remove")
        self.assertEqual(json.loads(settings.read_text()), existing)
        self.assertEqual(json.loads((self.root / "codex/hooks.json").read_text()), {})

    def test_questions_are_independent(self):
        a = self.question("alpha", "ask", "Choose", "Blue", "Green")
        b = self.question("beta", "ask", "Choose", "Square", "Circle")
        for _ in range(50):
            rows = json.loads(self.cli("agentctl", "list", "--json").stdout)
            requests = {
                row["name"]: row["requests"][0]["id"] for row in rows if row["requests"]
            }
            if len(requests) == 2:
                break
            time.sleep(0.02)
        self.assertNotEqual(requests["alpha"], requests["beta"])
        self.assertNotEqual(
            self.cli(
                "desk", "-n", "alpha", "respond", requests["beta"], "0", check=False
            ).returncode,
            0,
        )
        self.cli("desk", "-n", "beta", "respond", requests["beta"], "-1")
        self.cli("desk", "-n", "alpha", "respond", requests["alpha"], "1")
        self.assertEqual(a.communicate(timeout=3)[0], "Green\n")
        b.wait(timeout=3)
        self.assertEqual(b.returncode, 1)
        self.assertFalse(list(self.root.rglob("request-*")))

    def test_timeout_and_progress(self):
        self.assertEqual(
            self.cli(
                "desk", "ask", "--timeout", "1", "Continue?", "Yes", check=False
            ).returncode,
            124,
        )
        self.assertFalse(list(self.root.rglob("request-*")))
        self.cli("desk", "progress", "45", "Building")
        data = self.root / "agent-center/thread-a/activity.json"
        self.assertEqual(json.loads(data.read_text())["progress"], 45)
        self.assertEqual(data.stat().st_mode & 0o077, 0)
        self.cli("desk", "clear")
        self.assertFalse(data.exists())

    def test_refuses_missing_box_and_bad_name(self):
        result = self.cli("agentbox", "key", "Escape", check=False)
        self.assertIn("no live box", result.stderr)
        self.assertNotEqual(
            self.cli(
                "desk", "-n", "../outside", "attention", "test", check=False
            ).returncode,
            0,
        )

    def test_manual_control_and_owner_lifetime(self):
        box = {"takeover": True, "ownerProcess": {"pid": 123}, "updated": 0}
        with (
            patch.object(agentbox.s, "alive", return_value=True),
            patch.object(agentbox, "stop") as stop,
        ):
            self.assertFalse(agentbox.expire(self.root, box))
            box["takeover"] = False
            self.assertFalse(agentbox.expire(self.root, box))
            stop.assert_not_called()
        with (
            patch.object(agentbox.s, "alive", side_effect=lambda proc: proc is box),
            patch.object(agentbox, "stop") as stop,
        ):
            self.assertFalse(agentbox.expire(self.root, box))
            box["ended"] -= 1801
            self.assertTrue(agentbox.expire(self.root, box))
            stop.assert_called_once()

    def test_terminal_session_outlives_quiet_period(self):
        self.hook("UserPromptSubmit")
        path = self.root / "agent-center/native/lifecycle.json"
        row = json.loads(path.read_text())
        fields = Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()
        me = {"pid": os.getpid(), "started": fields[19]}
        for process, visible in ((me, 1), (dict(me, started="0"), 0), (None, 0)):
            row.update(updated=time.time() - 3600, ownerProcess=process)
            path.write_text(json.dumps(row))
            self.assertEqual(len(self.rows()), visible)

    def test_pointer_arguments(self):
        for cmd, args, expected in (
            ("move", ["1", "2"], ([1, 2], "left")),
            ("at", ["1", "2", "right"], ([1, 2], "right")),
            ("click", [], ([], "left")),
            ("scroll", ["-5"], ([-5], "left")),
        ):
            self.assertEqual(agentbox.pointer_args(cmd, args), expected)
        for cmd, args in (
            ("move", ["1", "2", "3"]),
            ("at", ["1"]),
            ("at", ["1", "2", "nope"]),
            ("click", ["100", "200"]),
            ("scroll", ["down"]),
        ):
            with self.assertRaisesRegex(ValueError, f"usage: {cmd}"):
                agentbox.pointer_args(cmd, args)

    def test_stop_kills_a_stuck_compositor(self):
        proc = subprocess.Popen(
            ["sh", "-c", "trap '' TERM; echo; while :; do sleep 0.1; done"],
            stdout=subprocess.PIPE,
        )
        self.addCleanup(proc.communicate)
        self.addCleanup(proc.kill)
        proc.stdout.readline()
        fields = Path(f"/proc/{proc.pid}/stat").read_text().rsplit(")", 1)[1].split()
        with patch.object(agentbox, "check"):
            agentbox.stop(self.root, {"pid": proc.pid, "started": fields[19]})
        self.assertEqual(proc.wait(timeout=1), -9)

    def test_failed_expiry_is_retried(self):
        box = {"pid": 1, "started": "0"}
        folder = self.root / "box"
        folder.mkdir()
        (folder / "box.json").write_text(json.dumps(box))
        with (
            patch.object(agentbox.s, "ROOT", self.root),
            patch.object(agentbox, "expire", side_effect=RuntimeError),
            patch.object(agentbox, "schedule") as schedule,
            patch.object(sys, "argv", ["agentbox", "-n", "box", "_expire", "1", "0"]),
            self.assertRaises(RuntimeError),
        ):
            self.root.chmod(0o700)
            agentbox.run()
        schedule.assert_called_once()

    def test_display_reuse_is_rejected(self):
        box = {"pid": 99, "signature": "original", "wayland": "wayland-7"}
        with (
            patch.object(agentbox.s, "alive", return_value=True),
            patch.object(
                agentbox,
                "instance",
                return_value={"instance": "changed", "wl_socket": "wayland-7"},
            ),
            self.assertRaises(RuntimeError),
        ):
            agentbox.check(box)


if __name__ == "__main__":
    unittest.main()
