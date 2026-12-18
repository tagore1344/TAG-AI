"""Tests for the safe Freefall CLI bridge and task-bound live approval."""
from __future__ import annotations

import asyncio
import io
import subprocess
from types import SimpleNamespace

from core.intent.intent_router import IntentRouter
from core.tools.freefall_approval import ApprovalGrant
from core.tools.freefall_bridge import FreefallBridge


def test_intent_router_sends_explicit_screen_actions_to_freefall():
    result = IntentRouter().detect("Please click the Save button on my screen")
    assert result["intent"] == "computer.use"
    assert result["mode"] == "dry-run"
    assert "click the save button" in result["target"]


def test_intent_router_sends_screen_inspection_requests_to_freefall():
    result = IntentRouter().detect(
        "Inspect my screen and describe the visible windows. Do not interact with anything."
    )
    assert result["intent"] == "computer.use"
    assert result["mode"] == "dry-run"
    assert "inspect my screen" in result["target"]


def test_intent_router_preserves_existing_read_screen_intent():
    result = IntentRouter().detect("Read the screen")
    assert result["intent"] == "system.screen_read"


def test_intent_router_keeps_simple_app_launch_on_existing_path():
    result = IntentRouter().detect("open Chrome")
    assert result["intent"] == "app.open"


def test_bridge_refuses_live_mode_without_task_approval():
    result = asyncio.run(
        FreefallBridge(executable="freefall").run_task("click Save", mode="live")
    )
    assert result["ok"] is False
    assert "valid approval" in result["error"]


def test_bridge_rejects_empty_task():
    result = asyncio.run(FreefallBridge(executable="freefall").run_task("   "))
    assert result["ok"] is False
    assert "cannot be empty" in result["error"]


def test_bridge_invokes_cli_in_dry_run_without_shell():
    calls = []

    def fake_runner(command, **kwargs):
        calls.append((command, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout="[  1.000] result: done after 1 turn(s), 2 command(s): summary",
            stderr="",
        )

    bridge = FreefallBridge(
        executable="freefall",
        provider="ollama:qwen3-vl:4b-instruct",
        decider="local",
        runner=fake_runner,
    )
    bridge.resolve_executable = lambda: "freefall"
    result = asyncio.run(bridge.run_task("inspect the current screen"))

    command, kwargs = calls[0]
    assert result["ok"] is True
    assert result["mode"] == "dry-run"
    assert result["status"] == "done"
    assert result["completed"] is True
    assert "--dry-run" in command
    assert "--live" not in command
    assert kwargs.get("shell", False) is False
    assert kwargs["stdin"] == subprocess.DEVNULL
    assert "result: done after" in result["output"]


def test_bridge_reports_timeout():
    def timeout_runner(*args, **kwargs):
        raise subprocess.TimeoutExpired(args[0], kwargs["timeout"])

    bridge = FreefallBridge(executable="freefall", runner=timeout_runner)
    bridge.resolve_executable = lambda: "freefall"
    result = asyncio.run(bridge.run_task("inspect the screen"))
    assert result["ok"] is False
    assert "timeout" in result["error"]


def test_bridge_distinguishes_answer_from_completed_task():
    def asked_runner(command, **kwargs):
        return SimpleNamespace(
            returncode=0,
            stdout="[  1.000] result: asked after 1 turn(s), 1 command(s): screen description",
            stderr="",
        )

    bridge = FreefallBridge(executable="freefall", runner=asked_runner)
    bridge.resolve_executable = lambda: "freefall"
    result = asyncio.run(bridge.run_task("describe the screen"))

    assert result["ok"] is True
    assert result["status"] == "asked"
    assert result["completed"] is False


def test_bridge_live_mode_requires_per_action_confirmation_callback():
    bridge = FreefallBridge(executable="freefall")
    result = asyncio.run(
        bridge.run_task(
            "click Save",
            mode="live",
            approval=ApprovalGrant("click Save"),
        )
    )
    assert result["ok"] is False
    assert "UI callback" in result["error"]


def test_bridge_live_mode_uses_one_time_approval_and_keeps_freefall_gate():
    commands = []
    grant = ApprovalGrant("click Save")

    def fake_live(command, confirm_action):
        commands.append((command, confirm_action))
        return subprocess.CompletedProcess(
            command,
            0,
            stdout="[  1.000] result: done after 1 turn(s), 1 command(s): saved",
            stderr="",
        )

    bridge = FreefallBridge(executable="freefall")
    bridge.resolve_executable = lambda: "freefall"
    bridge._run_live_interactive = fake_live
    confirm = lambda prompt: True

    result = asyncio.run(
        bridge.run_task(
            "click Save",
            mode="live",
            approval=grant,
            confirm_action=confirm,
        )
    )

    command, callback = commands[0]
    assert result["ok"] is True
    assert result["completed"] is True
    assert result["mode"] == "live"
    assert "--live" in command
    assert "--yes-live" in command
    assert "--no-confirm" not in command
    assert callback is confirm

    # The same grant cannot authorize a second process.
    second = asyncio.run(
        bridge.run_task(
            "click Save",
            mode="live",
            approval=grant,
            confirm_action=confirm,
        )
    )
    assert second["ok"] is False
    assert "already used" in second["error"]
    assert len(commands) == 1


def test_bridge_live_approval_is_bound_to_exact_task():
    commands = []
    bridge = FreefallBridge(executable="freefall")
    bridge.resolve_executable = lambda: "freefall"
    bridge._run_live_interactive = lambda command, confirm: commands.append(command)

    result = asyncio.run(
        bridge.run_task(
            "click Delete",
            mode="live",
            approval=ApprovalGrant("click Save"),
            confirm_action=lambda prompt: True,
        )
    )
    assert result["ok"] is False
    assert "does not match" in result["error"]
    assert commands == []


def test_live_runner_forwards_freefall_confirm_prompt_to_ui():
    prompt_seen = []
    output = (
        "[  1.000] cmd: click Save\n"
        "[confirm] click Save  (risk 0.90 >= 0.60). Run it? [y/N] "
    )

    class FakeProcess:
        def __init__(self):
            self.stdout = io.StringIO(output)
            self.stdin = io.StringIO()

        def poll(self):
            return 0

        def wait(self, timeout=None):
            return 0

        def kill(self):
            pass

    process = FakeProcess()
    bridge = FreefallBridge(executable="freefall", popen=lambda *args, **kwargs: process)

    completed = bridge._run_live_interactive(
        ["freefall", "run", "--live"],
        lambda prompt: prompt_seen.append(prompt) or True,
    )

    assert completed.returncode == 0
    assert prompt_seen and "click Save" in prompt_seen[0]
    assert process.stdin.getvalue() == "y\n"
