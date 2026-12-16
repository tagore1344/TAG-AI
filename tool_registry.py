# tool_registry.py — Tag AI runtime bridge
import asyncio

class ToolRegistry:
    """Synchronous legacy tool registry used by assistant_with_brain.py."""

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

    def computer_use(self, target):
        """Run Freefall in safe dry-run mode from the legacy desktop voice path."""
        from core.tools.freefall_bridge import FreefallBridge

        try:
            result = asyncio.run(FreefallBridge().run_task(target, mode="dry-run"))
        except Exception as exc:
            print(f"[FREEFALL ERROR] {exc}")
            self.jarvis.speech.speak("I could not start the computer-use service.")
            return True  # The request was handled; do not send it to general chat.

        output = result.get("output", "")
        print("[FREEFALL] " + str(result.get("status", "unknown")))
        if output:
            print(output)

        if result.get("ok"):
            spoken = ""
            for line in output.splitlines():
                marker = "] say: "
                if marker in line:
                    spoken = line.split(marker, 1)[1].strip().strip("\\\"")
            if spoken:
                self.jarvis.speech.speak(spoken)
            else:
                self.jarvis.speech.speak("The screen inspection finished. The result is available in the Tag AI console.")
        else:
            error = result.get("error", "Freefall could not complete the screen inspection.")
            self.jarvis.speech.speak(str(error))
        return True  # Avoid falling through to the general chat model.
