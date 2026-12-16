# tool_registry.py — Tag AI runtime bridge
import asyncio
import re


class ToolRegistry:
    """Synchronous legacy tool registry used by assistant_with_brain.py."""

    LIVE_ACTION_RE = re.compile(
        r"\b(?:click|double[- ]click|type|scroll|drag|press|hold|release|paste|copy|send|delete|submit|select)\b"
        r"|\bmove\s+(?:the\s+)?(?:mouse|cursor|pointer)\b"
        r"|\b(?:open|close)\b[\w\s-]{0,40}\b(?:window|dialog|menu|tab|file|folder)\b"
        r"|\bsave\s+(?:(?:the\s+)?current|the|this)\s+(?:file|document)\b",
        re.IGNORECASE,
    )
    NEGATED_ACTION_RE = re.compile(
        r"\b(?:do not|don't|never|without)(?:[\s,]+\w+){0,6}[\s,]*$",
        re.IGNORECASE,
    )

    def __init__(self, jarvis):
        self.jarvis = jarvis
        self.tools = {
            "app.open": self.open_app,
            "app.close": self.close_app,
            "web.search": self.google_search,
            "youtube.search": self.youtube_search,
            "system.volume_up": self.volume_up,
            "system.volume_down": self.volume_down,
            "system.screenshot": self.screenshot,
            "system.time": self.time,
            "system.date": self.date,
            "computer.use": self.computer_use,
        }

    def execute(self, intent, target):
        tool = self.tools.get(intent)
        if tool is None:
            return False
        try:
            tool(target)
            return True
        except Exception as exc:
            print(f"[TOOL ERROR] {intent}: {exc}")
            return False

    def open_app(self, target):
        return self.jarvis.apps.open_app(target)

    def close_app(self, target):
        return self.jarvis.apps.close_app(target)

    def google_search(self, target):
        return self.jarvis.system.google_search(target)

    def youtube_search(self, target):
        return self.jarvis.system.youtube_search(target)

    def volume_up(self, target):
        return self.jarvis.system.volume_up()

    def volume_down(self, target):
        return self.jarvis.system.volume_down()

    def screenshot(self, target):
        return self.jarvis.apps.take_screenshot()

    def time(self, target):
        return self.jarvis.system.get_time()

    def date(self, target):
        return self.jarvis.system.get_date()

    @classmethod
    def _requires_live_control(cls, task: str) -> bool:
        """Require explicit UI approval only when the request asks for an action."""
        text = str(task or "").lower()
        for match in cls.LIVE_ACTION_RE.finditer(text):
            sentence_prefix = text[:match.start()].rsplit(".", 1)[-1]
            sentence_prefix = sentence_prefix.rsplit(" but ", 1)[-1]
            # Ignore an action explicitly negated in the same clause; this keeps
            # "do not click, type, or move the mouse" observational.
            if cls.NEGATED_ACTION_RE.search(sentence_prefix):
                continue
            return True
        return False

    def computer_use(self, target):
        """Inspect in dry-run; require task and per-action approvals for live control."""
        from core.tools.freefall_bridge import FreefallBridge

        overlay = getattr(self.jarvis, "overlay", None)
        mode = "dry-run"
        approval = None
        confirm_action = None

        if self._requires_live_control(target):
            if overlay is None:
                print("[FREEFALL] Approval UI unavailable; remaining in dry-run mode.")
            else:
                approval = overlay.request_freefall_task_approval(target)
                if approval is None:
                    self.jarvis.speech.speak("Desktop control was not approved. No action was performed.")
                    return True
                mode = "live"
                confirm_action = overlay.confirm_freefall_action

        try:
            result = asyncio.run(
                FreefallBridge().run_task(
                    target,
                    mode=mode,
                    approval=approval,
                    confirm_action=confirm_action,
                )
            )
        except Exception as exc:
            print(f"[FREEFALL ERROR] {exc}")
            self.jarvis.speech.speak("I could not start the computer-use service.")
            return True

        output = result.get("output", "")
        print(f"[FREEFALL] mode={result.get('mode', mode)} status={result.get('status', 'unknown')}")
        if output:
            print(output)

        if result.get("ok"):
            spoken = ""
            for line in output.splitlines():
                marker = "] say: "
                if marker in line:
                    spoken = line.split(marker, 1)[1].strip().strip('"')
            if spoken:
                self.jarvis.speech.speak(spoken)
            elif result.get("mode") == "dry-run" and self._requires_live_control(target):
                self.jarvis.speech.speak("I prepared a dry-run plan. No desktop actions were sent.")
            else:
                self.jarvis.speech.speak("The computer-use request finished. The result is available in the Tag AI console.")
        else:
            error = result.get("error", "Freefall could not complete the computer-use request.")
            self.jarvis.speech.speak(str(error))
        return True
