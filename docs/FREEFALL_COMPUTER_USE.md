# Freefall computer-use integration

Tag AI can delegate explicit desktop-interaction requests to the Freefall CLI.

## Safety and approval boundary

Screen-inspection requests run in **dry-run mode** and never inject input.

In the desktop voice application, an explicit computer-use action (for example,
clicking, typing, scrolling, dragging, pressing a key, or opening a screen
dialog) first displays a task-specific approval dialog. The approval is bound
to the exact request, expires after 30 seconds, and can be used only once.
Without the running desktop overlay, action requests remain dry-run.

After task approval, Freefall runs with `--live --yes-live`. The latter skips
only Freefall's initial terminal-mode prompt because the same task was just
approved in the Tag AI dialog. It does **not** disable the safety gate.
Freefall's individual `[confirm]` prompts are forwarded to separate
Approve/Deny dialogs; timeout or UI failure is treated as Deny. The bridge
never passes `--no-confirm`. Freefall's Esc-twice kill switch remains enabled.

Live control is currently wired only through the legacy desktop voice path
(`run_tag_ai.py` → `assistant_with_brain.py` → root `tool_registry.py`).
The newer asynchronous `core.tools.ToolRegistry` path remains dry-run only
until it receives an equivalent UI approval broker. The live path still needs
manual verification on the Windows desktop before regular use.

This is separate from Tag AI's existing app-launch, screenshot, and system
control tools.

## Install Freefall

Install Freefall in its own virtual environment inside the Tag AI checkout:

```powershell
cd third_party\freefall
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e .
```

The bridge automatically looks for:

```text
third_party/freefall/.venv/Scripts/freefall.exe
```

If Freefall is installed elsewhere, set an explicit executable path before
starting Tag AI:

```powershell
$env:TAG_AI_FREEFALL_EXECUTABLE = "C:\path\to\freefall.exe"
```

## Configure the model

The defaults target the local Ollama vision model used during integration:

```powershell
$env:TAG_AI_FREEFALL_PROVIDER = "ollama:qwen3-vl:4b-instruct"
$env:TAG_AI_FREEFALL_DECIDER = "local"
$env:TAG_AI_FREEFALL_TIMEOUT = "180"
```

Change the provider only to a model supported by Freefall that accepts images.
The timeout is clamped to 10–600 seconds.

## Use it

Start Tag AI and make an explicit screen-interaction request, for example:

- "Use my screen to inspect the open window."
- "Click the Save button on my screen."
- "Move the mouse to the center of the screen."

Tag AI routes these requests to the `computer.use` tool. The result includes
Freefall's dry-run output, including planned commands and gate decisions.
The bridge distinguishes a successful CLI invocation (`ok`) from a task
Freefall actually finalized (`completed`). A run with `status: "asked"` has
answered the user with a `say` line and is waiting for the next request; it
is not the same as a verified `done` result.

## Desktop voice-app routing

The desktop voice entry point (`assistant_with_brain.py`) uses the legacy
`core/intent_router.py` and root-level `tool_registry.py`. Both are wired to
Freefall as well as the newer `core.intent` / `core.tools` pathway. Voice-app
requests are handled synchronously on the assistant worker thread and remain
dry-run only; the bridge speaks the model's `say` response when available.

## Verify locally

From the Tag AI project root:

```powershell
py -m pytest core/tools/test_freefall_bridge.py
```

Then start Tag AI and issue an explicit screen-interaction request. Confirm the
Freefall output says `mode=dry-run` and that no mouse or keyboard input is sent.

## Next phase: approved live control

Before enabling live mode, Tag AI needs a visible approval prompt that names the
requested task and clearly states that mouse and keyboard input will be sent.
The approval must be tied to that exact task, expire after use, and never disable
Freefall's own safety gate or Esc-twice kill switch.
