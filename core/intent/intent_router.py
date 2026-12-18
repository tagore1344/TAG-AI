# core/intent/intent_router.py — Rule-based intent detection
import re
from core.constants import INTENT_CHAT


class IntentRouter:
    """Detects user intent from text using keyword matching."""

    def __init__(self):
        self.intent_map = {
            "app.open": ["open", "launch", "start", "run"],
            "app.close": ["close", "quit", "exit", "stop"],
            "web.search": ["search", "google", "find"],
            "youtube.search": ["youtube", "play on youtube"],
            "system.volume_up": ["volume up", "increase volume", "raise volume"],
            "system.volume_down": ["volume down", "decrease volume", "lower volume"],
            "system.brightness_up": ["brightness up", "increase brightness", "raise brightness"],
            "system.brightness_down": ["brightness down", "decrease brightness", "lower brightness"],
            "system.screenshot": ["screenshot", "capture screen", "take screenshot"],
            "system.screen_read": ["read screen", "read the screen", "what is on screen", "what's on screen"],
            "system.time": ["what time", "current time", "time now"],
            "system.date": ["what date", "what day", "today date"],
            "system.battery": ["battery", "battery level", "battery percent"],
            "system.info": ["system info", "cpu usage", "ram usage", "system status"],
        }

    def clean_text(self, text):
        remove_words = [
            "please",
            "can you",
            "could you",
            "tag",
            "hey",
            "ok",
            "would you",
            "for me",
        ]

        text = text.lower()
        for word in remove_words:
            text = text.replace(word, "")

        return text.strip()

    def detect(self, text):
        cleaned_text = self.clean_text(text)

        # 1. Match compound pattern: "open <app> and send a message to <recipient> as <message>"
        compound_pattern = re.compile(
            r"^(?:open|launch|start|run)\s+([a-zA-Z0-9 _.-]+?)\s+and\s+send\s+a\s+message\s+to\s+([a-zA-Z0-9 _.-]+?)\s+as\s+(.+)$",
            re.IGNORECASE
        )
        match = compound_pattern.match(cleaned_text)
        if match:
            app_target = match.group(1).lower().strip()
            recipient = match.group(2).strip()
            message = match.group(3).strip()

            return {
                "intent": "composite",
                "actions": [
                    {"intent": "app.open", "target": app_target, "raw_text": f"open {app_target}"},
                    {"intent": "app.send_message", "recipient": recipient, "message": message, "app": app_target, "raw_text": f"send a message to {recipient} as {message}"}
                ],
                "raw_text": cleaned_text
            }

        # 2. Match direct pattern: "send a message to <recipient> as <message>"
        send_direct_pattern = re.compile(
            r"^send\s+a\s+message\s+to\s+([a-zA-Z0-9 _.-]+?)\s+as\s+(.+)$",
            re.IGNORECASE
        )
        match_direct = send_direct_pattern.match(cleaned_text)
        if match_direct:
            recipient = match_direct.group(1).strip()
            message = match_direct.group(2).strip()
            return {
                "intent": "app.send_message",
                "recipient": recipient,
                "message": message,
                "app": "whatsapp",
                "raw_text": cleaned_text
            }

        # 3. Explicit desktop interaction requests go through Freefall.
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
            "computer use",
            "interact with the screen",
            "interact with screen",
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
            "scroll ",
            "drag ",
            "move the mouse",
        )
        if any(trigger in cleaned_text for trigger in computer_use_triggers) or re.search(r"\b(?:open|close)\b[\w\s-]{0,40}\b(?:window|dialog|menu|tab|file|folder)\b", cleaned_text):
            return {
                "intent": "computer.use",
                "target": cleaned_text,
                "mode": "dry-run",
                "raw_text": cleaned_text,
            }

        # 3. Standard rule-based keyword triggers
        for intent, keywords in self.intent_map.items():
            for keyword in keywords:
                if keyword in cleaned_text:
                    target = cleaned_text.replace(keyword, "").strip()
                    return {
                        "intent": intent,
                        "target": target,
                        "raw_text": cleaned_text,
                    }

        return {
            "intent": INTENT_CHAT,
            "target": cleaned_text,
            "raw_text": cleaned_text,
        }
