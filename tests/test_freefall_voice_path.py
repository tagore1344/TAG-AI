"""Tests for Freefall routing from the legacy desktop voice application."""
from __future__ import annotations

from types import SimpleNamespace

from core.intent_router import IntentRouter
from tool_registry import ToolRegistry


def test_legacy_router_detects_screen_inspection_request():
    result = IntentRouter().detect(
        "Inspect my screen and describe the visible windows. Do not interact with anything."
    )
    assert result["intent"] == "computer.use"
    assert "inspect my screen" in result["target"]


def test_legacy_router_routes_window_and_key_actions_to_freefall():
    router = IntentRouter()
    assert router.detect("Open the Save dialog")["intent"] == "computer.use"
    assert router.detect("Press Enter")["intent"] == "computer.use"
    assert router.detect("Open the Save dialog")["intent"] == "computer.use"
    assert ToolRegistry._requires_live_control("Open the Save dialog") is True


def test_live_action_detection_respects_a_but_clause():
    assert ToolRegistry._requires_live_control("Do not click the button, but press Enter") is True


def test_legacy_tool_registry_calls_freefall_in_dry_run_and_speaks_result(monkeypatch):
    calls = []
    spoken = []

    class FakeBridge:
        def __init__(self):
            pass

        async def run_task(self, target, mode="dry-run", *, approval=None, confirm_action=None):
            calls.append((target, mode, approval, confirm_action))
            return {
                "ok": True,
                "status": "done",
                "completed": True,
                "mode": mode,
                "output": '[  1.000] say: "Screen inspection complete."',
            }

    import core.tools.freefall_bridge as bridge_module
    monkeypatch.setattr(bridge_module, "FreefallBridge", FakeBridge)

    jarvis = SimpleNamespace(speech=SimpleNamespace(speak=spoken.append), overlay=None)
    registry = ToolRegistry(jarvis)
    handled = registry.execute("computer.use", "inspect the screen")

    assert handled is True
    assert calls == [("inspect the screen", "dry-run", None, None)]
    assert spoken == ["Screen inspection complete."]


def test_legacy_tool_registry_runs_routine_actions_without_task_popup(monkeypatch):
    calls = []
    spoken = []

    class FakeOverlay:
        def confirm_freefall_action(self, prompt):
            return False

    class FakeBridge:
        def __init__(self):
            pass

        async def run_task(self, target, mode="dry-run", *, approval=None, confirm_action=None):
            calls.append((target, mode, approval, confirm_action))
            assert confirm_action("click the Chrome tab") is True
            assert confirm_action("click Send message") is False
            return {
                "ok": True,
                "status": "done",
                "completed": True,
                "mode": mode,
                "output": '[  1.000] say: "Task completed."',
            }

    import core.tools.freefall_bridge as bridge_module
    monkeypatch.setattr(bridge_module, "FreefallBridge", FakeBridge)

    overlay = FakeOverlay()
    jarvis = SimpleNamespace(speech=SimpleNamespace(speak=spoken.append), overlay=overlay)
    registry = ToolRegistry(jarvis)

    handled = registry.execute("computer.use", "open WhatsApp and send a message")

    assert handled is True
    assert calls[0][0] == "open WhatsApp and send a message"
    assert calls[0][1] == "live"
    assert calls[0][2] is not None
    assert calls[0][3] is not None
    assert spoken == ["Task completed."]


def test_sensitive_final_action_requires_confirmation_but_navigation_does_not():
    assert ToolRegistry._requires_final_confirmation("click the WhatsApp chat") is False
    assert ToolRegistry._requires_final_confirmation("click Send") is True
    assert ToolRegistry._requires_final_confirmation("delete this file") is True


def test_legacy_tool_registry_stays_dry_run_without_desktop_approval_ui(monkeypatch):
    calls = []
    spoken = []

    class FakeBridge:
        def __init__(self):
            pass

        async def run_task(self, target, mode="dry-run", *, approval=None, confirm_action=None):
            calls.append((target, mode, approval, confirm_action))
            return {
                "ok": True,
                "status": "done",
                "completed": True,
                "mode": mode,
                "output": "",
            }

    import core.tools.freefall_bridge as bridge_module
    monkeypatch.setattr(bridge_module, "FreefallBridge", FakeBridge)

    jarvis = SimpleNamespace(speech=SimpleNamespace(speak=spoken.append), overlay=None)
    registry = ToolRegistry(jarvis)
    registry.execute("computer.use", "click Save button")

    assert calls == [("click Save button", "dry-run", None, None)]
    assert spoken == ["I prepared a dry-run plan. No desktop actions were sent."]


def test_legacy_tool_registry_treats_negated_actions_as_observation_only():
    task = "Do not click, type, or move the mouse. Only describe the screen."
    assert ToolRegistry._requires_live_control(task) is False
    assert ToolRegistry._requires_live_control("Click Save") is True
