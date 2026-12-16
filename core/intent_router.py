# intent_router.py
import re

class IntentRouter:

    def __init__(self):

        self.intent_map = {
            "app.open": ["open", "launch", "start", "run"],
            "app.close": ["close", "quit", "exit", "stop"],
            "web.search": ["search", "google", "find"],
            "youtube.search": ["youtube", "play on youtube"],
            "system.volume_up": ["volume up", "increase volume", "raise volume"],
            "system.volume_down": ["volume down", "decrease volume", "lower volume"],
            "system.screenshot": ["screenshot", "capture screen", "take screenshot"],
            "system.time": ["what time", "current time", "time now"],
            "system.date": ["what date", "what day", "today date"]
        }

    def clean_text(self, text):
        remove_words = [
            "please",
            "can you",
            "could you",
            "tag",  # Swapped from jarvis
            "hey",
            "ok",
            "would you",
            "for me"
        ]

        text = text.lower()
        for word in remove_words:
            text = text.replace(word, "")

        return text.strip()

    def detect(self, text):
        text = self.clean_text(text)

        # Desktop screen-inspection and computer-use requests are handled by Freefall.
        computer_use_triggers = (
            "use my screen",
            "use the screen",
            "open the window",
            "open the dialog",
            "open the menu",
            "open the tab",
            "open the file",
            "open the folder",
            "close the window",
            "close the dialog",
            "close the tab",
            "move the cursor",
            "inspect my screen",
            "inspect the screen",
            "inspect the current window",
            "describe my screen",
            "describe the screen",
            "describe the visible windows",
            "look at my screen",
            "look at the screen",
            "analyze my screen",
            "analyse my screen",
            "what windows are open",
            "visible windows",
            "interact with the screen",
            "control my computer",
            "operate my computer",
            "click ",
            "double click ",
            "type ",
            "press ",
            "hold ",
            "release ",
            "select ",
            "submit ",
            "paste ",
            "copy ",
            "delete ",
            "send ",
            "scroll ",
            "drag ",
            "move the mouse",
        )
        if any(trigger in text for trigger in computer_use_triggers) or re.search(r"\b(?:open|close)\b[\w\s-]{0,40}\b(?:window|dialog|menu|tab|file|folder)\b", text):
            return {
                "intent": "computer.use",
                "target": text,
                "raw_text": text,
            }

        for intent, keywords in self.intent_map.items():
            for keyword in keywords:
                if keyword in text:
                    target = text.replace(keyword, "").strip()
                    return {
                        "intent": intent,
                        "target": target,
                        "raw_text": text
                    }

        return {
            "intent": "chat",
            "target": text,
            "raw_text": text
        }