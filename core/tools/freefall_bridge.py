"""Safe adapter for the Freefall computer-use CLI."""
from __future__ import annotations

import asyncio
import os
import re
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Callable

from core.tools.freefall_approval import ApprovalGrant


class FreefallBridge:
    """Invoke Freefall without a shell; live input requires a one-use task grant."""

    def __init__(
        self,
        executable: str | None = None,
        provider: str | None = None,
        decider: str | None = None,
        timeout: int | None = None,
        runner: Callable[..., Any] = subprocess.run,
        popen: Callable[..., Any] = subprocess.Popen,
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
        self.popen = popen

    @staticmethod
    def _project_root() -> Path:
        return Path(__file__).resolve().parents[2]

    def resolve_executable(self) -> str | None:
        """Find Freefall in the vendored checkout, an explicit path, or PATH."""
        candidates: list[Path] = []
        if self.executable:
            configured = Path(self.executable).expanduser()
            if configured.is_file():
                return str(configured.resolve())
            return shutil.which(self.executable)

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

    def _run_live_interactive(
        self, command: list[str], confirm_action: Callable[[str], bool]
    ) -> subprocess.CompletedProcess:
        """Run Freefall and forward its built-in safety prompts to the desktop UI.

        The task-level approval happens before this method. Freefall still owns
        its risk assessment and kill switch. Each `[confirm]` prompt is shown
        to the user individually; a missing or failed UI decision is a no.
        """
        process = self.popen(
            command,
            cwd=str(self._project_root()),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        if process.stdout is None or process.stdin is None:
            process.kill()
            raise OSError("Could not open Freefall confirmation streams.")

        output_tail: deque[str] = deque(maxlen=20000)
        scan = ""
        prompt_suffix = "Run it? [y/N] "
        reader_error: list[BaseException] = []

        def read_output() -> None:
            nonlocal scan
            try:
                while True:
                    char = process.stdout.read(1)
                    if not char:
                        break
                    output_tail.append(char)
                    scan = (scan + char)[-4096:]
                    if scan.endswith(prompt_suffix):
                        marker = scan.rfind("[confirm]")
                        prompt = (
                            scan[marker:].removesuffix(prompt_suffix).strip()
                            if marker >= 0
                            else "Freefall requests confirmation."
                        )
                        try:
                            approved = bool(confirm_action(prompt))
                        except Exception:
                            approved = False
                        process.stdin.write("y\\n" if approved else "n\\n")
                        process.stdin.flush()
                        scan = ""
            except Exception as exc:
                reader_error.append(exc)

        reader = threading.Thread(
            target=read_output, name="freefall-output-reader", daemon=True
        )
        reader.start()
        deadline = time.monotonic() + self.timeout
        timed_out = False
        while process.poll() is None:
            if time.monotonic() >= deadline:
                timed_out = True
                process.kill()
                break
            time.sleep(0.05)
        try:
            returncode = process.wait(timeout=2.0)
        except subprocess.TimeoutExpired:
            process.kill()
            returncode = process.wait(timeout=2.0)
            timed_out = True
        if timed_out:
            raise subprocess.TimeoutExpired(command, self.timeout, output="".join(output_tail))
        reader.join(timeout=1.0)
        if reader_error and returncode == 0:
            raise OSError(f"Could not process Freefall confirmation output: {reader_error[0]}")
        return subprocess.CompletedProcess(
            command, returncode, stdout="".join(output_tail), stderr=""
        )

    async def run_task(
        self,
        text: str,
        mode: str = "dry-run",
        *,
        approval: ApprovalGrant | None = None,
        confirm_action: Callable[[str], bool] | None = None,
    ) -> dict[str, Any]:
        """Run a bounded dry-run or a task-approved live run."""
        task = str(text or "").strip()
        if not task:
            return {"ok": False, "mode": "dry-run", "error": "Computer-use task cannot be empty."}
        if mode not in {"dry-run", "live"}:
            return {"ok": False, "mode": "dry-run", "error": "Unsupported Freefall execution mode."}
        if mode == "live":
            if not isinstance(approval, ApprovalGrant):
                return {
                    "ok": False,
                    "mode": "dry-run",
                    "error": "Live mode requires a valid approval for this exact task.",
                }
            if confirm_action is None:
                return {
                    "ok": False,
                    "mode": "dry-run",
                    "error": "Live mode requires a UI callback for every Freefall safety-gate confirmation.",
                }
            if not approval.consume(task):
                return {
                    "ok": False,
                    "mode": "dry-run",
                    "error": "Approval is expired, already used, or does not match this exact task.",
                }

        executable = self.resolve_executable()
        if not executable:
            return {
                "ok": False,
                "mode": "dry-run",
                "error": (
                    "Freefall CLI was not found. Set TAG_AI_FREEFALL_EXECUTABLE or install it at "
                    "third_party/freefall/.venv/Scripts/freefall.exe."
                ),
            }

        mode_flags = ["--live", "--yes-live"] if mode == "live" else ["--dry-run"]
        command = [
            executable,
            "run",
            "--provider",
            self.provider,
            "--decider",
            self.decider,
            *mode_flags,
            "--max-turns",
            "8",
            "--text",
            task,
        ]
        try:
            if mode == "live":
                completed = await asyncio.to_thread(
                    self._run_live_interactive, command, confirm_action
                )
            else:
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
                "mode": mode,
                "error": f"Freefall exceeded its {self.timeout}-second timeout.",
            }
        except OSError as exc:
            return {"ok": False, "mode": mode, "error": f"Could not start Freefall: {exc}"}

        stdout = (completed.stdout or "").strip()
        stderr = (completed.stderr or "").strip()
        output = "\\n".join(part for part in (stdout, stderr) if part)
        status_match = re.search(
            r"^\\[\\s*\\d+\\.\\d{3}\\]\\s+result:\\s+"
            r"(done|asked|unverified|max_turns|timeout|stopped|stuck|error)\\s+after\\b",
            output,
            re.MULTILINE,
        )
        run_status = status_match.group(1) if status_match else "unknown"
        return {
            "ok": completed.returncode == 0,
            "completed": completed.returncode == 0 and run_status == "done",
            "status": run_status,
            "mode": mode,
            "exit_code": completed.returncode,
            "provider": self.provider,
            "output": output[-20000:],
        }
