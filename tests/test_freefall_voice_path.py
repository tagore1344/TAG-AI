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


def test_legacy_tool_registry_calls_freefall_and_speaks_result(monkeypatch):
    calls = []
    spoken = []

    class FakeBridge:
        def __init__(self):
            pass

        async def run_task(self, target, mode="dry-run"):
            calls.append((target, mode))
            return {
                "ok": True,
                "status": "done",
                "completed": True,
                "output": '[  1.000] say: "Screen inspection complete."',
            }

    import core.tools.freefall_bridge as bridge_module
    monkeypatch.setattr(bridge_module, "FreefallBridge", FakeBridge)

    jarvis = SimpleNamespace(speech=SimpleNamespace(speak=spoken.append))
    registry = ToolRegistry(jarvis)

    handled = registry.execute("computer.use", "inspect the screen")

    assert handled is True
    assert calls == [("inspect the screen", "dry-run")]
    assert spoken == ["Screen inspection complete."]


def test_legacy_tool_registry_handles_bridge_failure_without_chat_fallback(monkeypatch):
    spoken = []

    class FakeBridge:
        async def run_task(self, target, mode="dry-run"):
            return {"ok": False, "error": "Freefall CLI was not found."}

    import core.tools.freefall_bridge as bridge_module
    monkeypatch.setattr(bridge_module, "FreefallBridge", FakeBridge)

    jarvis = SimpleNamespace(speech=SimpleNamespace(speak=spoken.append))
    registry = ToolRegistry(jarvis)

    handled = registry.execute("computer.use", "inspect the screen")

    assert handled is True
    assert spoken == ["Freefall CLI was not found."]
