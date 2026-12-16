"""Safe adapter for the Freefall computer-use CLI.

The first Tag AI integration deliberately runs Freefall in dry-run mode. This
lets the planner inspect the real desktop and validate its command plan without
injecting mouse or keyboard input. Live execution needs a separate approval UI.
"""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any, Callable


class FreefallBridge:
    """Invoke the separately installed Freefall CLI without using a shell."""

    def __init__(
        self,
        executable: str | None = None,
        provider: str | None = None,
        decider: str | None = None,
        timeout: int | None = None,
        runner: Callable[..., Any] = subprocess.run,
    ) -> None:
        self.executable = executable or os.getenv("TAG_AI_FREEFALL_EXECUTABLE")
        self.provider = provider or os.getenv(
            "TAG_AI_FREEFALL_PROVIDER", "ollama:qwen3-vl:4b-instruct"
        )
        self.decider = decider or os.getenv("TAG_AI_FREEFALL_DECIDER", "local")
        self.timeout = max(
            10, min(int(timeout or os.getenv("TAG_AI_FREEFALL_TIMEOUT", "180")), 600)
        )
        self.runner = runner

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[2]

    def resolve_executable(self) -> str | None:
        """Find the Freefall CLI from config, the vendored checkout, or PATH."""
        candidates: list[Path] = []
        if self.executable:
            configured = Path(self.executable).expanduser()
            if configured.is_file():
                return str(configured.resolve())
            # A bare command name may be available on PATH.
            found = shutil.which(self.executable)
            if found:
                return found
            return None

        root = self._project_root()
        candidates.extend(
            [
                root / "third_party" / "freefall" / ".venv" / "Scripts" / "freefall.exe",
                root / "third_party" / "freefall" / ".venv" / "bin" / "freefall",
                root / ".venv" / "Scripts" / "freefall.exe",
                root / ".venv" / "bin" / "freefall",
            ]
        )
        for candidate in candidates:
            if candidate.is_file():
                return str(candidate.resolve())
        return shutil.which("freefall")

    async def run_task(self, text: str, mode: str = "dry-run") -> dict[str, Any]:
        """Run a bounded Freefall task. Live input is intentionally not enabled."""
        task = str(text or "").strip()
        if not task:
            return {"ok": False, "error": "Computer-use task cannot be empty."}
        if mode != "dry-run":
            return {
                "ok": False,
                "mode": "dry-run",
                "error": (
                    "Live computer control is not enabled in this integration. "
                    "A user-facing approval flow must be added before live input is allowed."
                ),
            }

        executable = self.resolve_executable()
        if not executable:
            return {
                "ok": False,
                "mode": "dry-run",
                "error": (
                    "Freefall CLI was not found. Set TAG_AI_FREEFALL_EXECUTABLE or "
                    "install it at third_party/freefall/.venv/Scripts/freefall.exe."
                ),
            }

        command = [
            executable,
            "run",
            "--provider",
            self.provider,
            "--decider",
            self.decider,
            "--dry-run",
            "--max-turns",
            "8",
            "--text",
            task,
        ]
        try:
            completed = await asyncio.to_thread(
                self.runner,
                command,
                cwd=str(self._project_root()),
                capture_output=True,
                text=True,
                timeout=self.timeout,
                stdin=subprocess.DEVNULL,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {
                "ok": False,
                "mode": "dry-run",
                "error": f"Freefall exceeded its {self.timeout}-second timeout.",
            }
        except OSError as exc:
            return {"ok": False, "mode": "dry-run", "error": f"Could not start Freefall: {exc}"}

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        output = "\n".join(part for part in (stdout, stderr) if part)
        status_match = re.search(
            r"^\[\s*\d+\.\d{3}\]\s+result:\s+"
            r"(done|asked|unverified|max_turns|timeout|stopped|stuck|error)\s+after\b",
            output,
            re.MULTILINE,
        )
        run_status = status_match.group(1) if status_match else "unknown"
        return {
            # ok means the CLI process ran successfully; completed means
            # Freefall itself finalized the requested task.
            "ok": completed.returncode == 0,
            "completed": completed.returncode == 0 and run_status == "done",
            "status": run_status,
            "mode": "dry-run",
            "exit_code": completed.returncode,
            "provider": self.provider,
            "output": output[-20000:],
        }
