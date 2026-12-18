# ai_brain_advanced.py — Tony Stark AI Brain
import ollama
import json
import os
from core.utils import adopt_legacy_path
import time
from datetime import datetime
from config import CONFIG

class AIBrain:
    def __init__(self):
        self.conversation = []
        self.memory = self._load_memory()
        # A 4B model fits this 8 GB GPU much more comfortably than the 14B model.
        self.model = CONFIG.get("ollama_model", "qwen3-vl:4b-instruct")
        self.max_tokens = min(int(CONFIG.get("ollama_max_tokens", 128)), 128)
        self.temperature = float(CONFIG.get("ollama_temperature", 0.6))
        self.context_size = 4096
        self.stream_callback = None
        self._check_ollama()
        self.tony_stark_mode = True  # Enable Tony Stark personality

    def set_stream_callback(self, callback):
        """Set an optional callback for live partial responses in the desktop HUD."""
        self.stream_callback = callback if callable(callback) else None

    def _publish_partial_response(self, text: str):
        if self.stream_callback:
            try:
                self.stream_callback(text)
            except Exception as exc:
                print(f"[BRAIN] Stream display update skipped: {exc}")

    def _check_ollama(self):
        try:
            ollama.list()
            print("[BRAIN] ✅ Ollama connected")
        except:
            print("[BRAIN] ❌ Ollama not running. Start with: ollama serve")
            print("[BRAIN]    Running in fallback mode")

    def _load_memory(self):
        # Tag AI memory with one-time migration from the legacy jarvis_memory.json
        mem_file = adopt_legacy_path("tag_ai_memory.json")
        legacy_file = "jarvis_memory.json"
        if os.path.exists(mem_file):
            try:
                with open(mem_file, "r") as f:
                    return json.load(f)
            except:
                pass
        if os.path.exists(legacy_file):
            try:
                with open(legacy_file, "r") as f:
                    legacy = json.load(f)
                self._migrate_legacy_memory = True
                return legacy
            except:
                pass
        return {"facts": [], "preferences": {}}

    def _save_memory(self):
        mem_file = "tag_ai_memory.json"
        try:
            with open(mem_file, "w") as f:
                json.dump(self.memory, f, indent=2)
        except:
            pass

    def remember(self, fact: str):
        self.memory["facts"].append({
            "fact": fact,
            "time": datetime.now().isoformat()
        })
        self._save_memory()
        print(f"[BRAIN] Remembered: {fact}")

    def get_memory_context(self):
        facts = self.memory.get("facts", [])
        if not facts:
            return ""
        lines = [f"- {f['fact']}" for f in facts[-10:]]
        return "Things you know about the user:\n" + "\n".join(lines)

    def _is_telugu(self, text: str) -> bool:
        """Check if text contains Telugu characters (Unicode range: 0C00-0C7F)"""
        for char in text:
            if '\u0C00' <= char <= '\u0C7F':
                return True
        return False

    def think(self, user_input: str) -> str:
        """Process user input with Tony Stark AI personality"""
        try:
            is_telugu = self._is_telugu(user_input)
            now = datetime.now().strftime("%A %B %d %Y, %I:%M %p")
            memory_context = self.get_memory_context()

            if is_telugu:
                system_prompt = f"""You are Tag AI, an advanced personal AI assistant.
Current time: {now}
Date: {datetime.now().strftime('%A, %B %d, %Y')}

{memory_context}

You are:
- Warm, witty, and slightly sarcastic
- Highly intelligent and knowledgeable
- You understand Telugu and can respond in Telugu
- Protective of your user
- Concise but not robotic
- A trusted AI companion, not just a tool

Keep responses to 1-2 sentences unless asked for detail. Be direct and avoid filler.
Never say you are a language model or AI. You are Tag AI.
The user is speaking Telugu. Respond in Telugu.
"""
            else:
                system_prompt = f"""You are Tag AI, an advanced personal AI assistant.
Current time: {now}
Date: {datetime.now().strftime('%A, %B %d, %Y')}

{memory_context}

You are:
- Warm, witty, and slightly sarcastic
- Highly intelligent and knowledgeable
- You understand Telugu and can respond in Telugu if the user speaks Telugu
- Protective of your user
- Concise but not robotic
- A trusted AI companion, not just a tool

Keep responses to 2-4 sentences unless asked for more.
Never say you are a language model or AI. You are Tag AI.
The user is speaking English. Respond in English.
"""

            messages = [{"role": "system", "content": system_prompt}]
            messages.extend(self.conversation[-10:])
            messages.append({"role": "user", "content": user_input})

            print(f"[BRAIN] Thinking with Tony Stark AI ({self.model})...")
            start = time.time()
            options = {
                "temperature": self.temperature,
                "num_predict": self.max_tokens,
                "num_ctx": self.context_size,
            }

            # Stream tokens so the HUD starts showing the answer immediately.
            # think=False skips optional reasoning on Qwen3-family models.
            try:
                response_stream = ollama.chat(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    think=False,
                    keep_alive="30m",
                    options=options,
                )
            except TypeError:
                # Compatibility with older ollama-python clients without think=.
                response_stream = ollama.chat(
                    model=self.model,
                    messages=messages,
                    stream=True,
                    keep_alive="30m",
                    options=options,
                )

            parts = []
            for chunk in response_stream:
                if isinstance(chunk, dict):
                    message = chunk.get("message", {})
                    token = message.get("content", "") if isinstance(message, dict) else getattr(message, "content", "")
                else:
                    message = getattr(chunk, "message", None)
                    token = getattr(message, "content", "") if message is not None else ""
                if token:
                    parts.append(token)
                    self._publish_partial_response("".join(parts))

            reply = "".join(parts).strip()
            if not reply:
                raise RuntimeError("Ollama returned an empty response.")

            elapsed = time.time() - start
            print(f"[BRAIN] Reply in {elapsed:.2f}s")
            self.conversation.append({"role": "user", "content": user_input})
            self.conversation.append({"role": "assistant", "content": reply})
            self._auto_remember(user_input)
            return reply

        except Exception as e:
            print(f"[BRAIN] Error: {e}")
            return "I'm having trouble connecting to my brain, sir. Give me a moment to reboot."

    def _auto_remember(self, text: str):
        triggers = [
            "my name is", "i am", "i live in",
            "i like", "i love", "i hate",
            "remember that", "don't forget",
            "my favorite", "my birthday"
        ]
        for t in triggers:
            if t in text.lower():
                self.remember(text)
                break

    def clear_conversation(self):
        self.conversation = []
        print("[BRAIN] Conversation cleared")

    def get_conversation_history(self):
        return self.conversation
