# Tag AI

An advanced AI assistant application built with Python. Tag AI combines voice interaction, screen vision, system automation, persistent memory, multi-provider AI, and an autonomous agent runtime.

## ✨ Features

- **Voice Interaction** — Speech-to-text (Faster-Whisper) and text-to-speech (pyttsx3)
- **Frontier Agent Runtime** — GPT-6 Astra reasoning with tool use, web search, coding, testing, and iterative execution
- **Multi-Provider AI** — Gemini, OpenAI, and DeepSeek compatibility
- **Goal Execution** — Planning, task state, execution, verification, and bounded retries
- **Workspace Coding Tools** — Inspect files, edit files, run tests/builds, inspect Git status/diff, and create local commits
- **Model Routing** — Capability-based routing for general, coding, vision, and future specialist models
- **Screen Vision** — Capture and analyze screen content with OCR
- **Freefall Computer Use** — Delegate explicit desktop-interaction requests to Freefall for screenshot-grounded planning in safe dry-run mode ([setup and safety](docs/FREEFALL_COMPUTER_USE.md))
- **System Automation** — Control volume, brightness, media, power, and more
- **Memory System** — Conversation, session, and vector memory for context
- **Cognitive Proposals (Phase 9E)** — Tag AI surfaces change-proposals to your phone for review/approval (see `docs/PHASE_9E.md`)
- **Intent Routing** — Rule-based intent detection for tool execution
- **Wake Word Detection** — Activate with "Hey Tag"
- **Face ID & Voice ID** — Advanced identity verification
- **GPU Acceleration** — Optional GPU support for AI models
- **Transparent Overlay UI** — On-screen assistant interface

## 🧠 Agent Architecture

Complex requests follow an agentic loop rather than a single prompt/response:

```text
User Goal
   ↓
Plan + Task State
   ↓
Inspect / Research
   ↓
Act with tools
   ↓
Observe results
   ↓
Run tests / verify
   ↓
Diagnose + iterate
   ↓
Verified result
```

When GPT-6 Astra is configured, it is the primary reasoning engine for complex work. OpenAI describes Astra as its most capable model for end-to-end work across coding, computer use, browsing, science, and professional workflows.

### Agent modules

```text
core/agent/
├── __init__.py
├── task_state.py          # Serializable task state and execution history
├── planner.py             # Goal → explicit steps
├── model_router.py        # Capability-based model selection
├── verifier.py            # Output verification primitives
├── agent_loop.py          # Synchronous execution core
├── async_agent_loop.py    # Tag AI agent integration
├── astra_agent.py         # GPT-6 Astra Responses API + workspace tools
└── test_agent_core.py     # Agent-core tests
```

## ⚡ Enable GPT-6 Astra

Install dependencies:

```bash
pip install -r requirements.txt
```

Set your API key in the environment or `.env`:

```text
OPENAI_API_KEY=your_key_here
TAG_AI_MODEL=gpt-6-astra
TAG_AI_REASONING_EFFORT=high
TAG_AI_USE_ASTRA=1
TAG_AI_WORKSPACE=.
```

`TAG_AI_WORKSPACE` is the root directory available to the autonomous coding tools. File operations are constrained to that workspace. The agent can inspect and modify files and run development commands there, but it does not push Git changes remotely.

GPT-6 Astra supports the Responses API with function calling, web search, file search, code interpreter, hosted shell, apply patch, computer use, MCP, and other tools.

## 📁 Project Structure

```text
TAG-AI/
├── ai/                    # AI package
│   ├── agents/            # AI provider agents (Gemini, OpenAI, DeepSeek)
│   ├── memory/            # Memory systems (conversation, session, vector)
│   └── orchestrator/      # AI orchestration (prompt, model, response, consensus)
├── core/                  # Core package
│   ├── agent/             # Agent runtime: planner, judgment, policy, recovery
│   ├── brain/             # AI brain (delegates to orchestrator)
│   ├── context/           # Self/world models, memory manager, long-term goals
│   ├── evolution/         # Hypothesis engine, experiments, strategy learning
│   ├── intent/            # Intent detection
│   ├── neural/            # Neural schema, entity/concept graphs, predictions
│   ├── speech/            # Speech engine wrapper
│   ├── tools/             # Canonical tool execution registry
│   └── update/            # Cryptographically verified self-update pipeline
├── backend/               # FastAPI gateway (REST + WebSocket) for remote clients
│   ├── api/routes/        # auth, chat, commands, devices, health, system
│   ├── security/          # Token service, authentication, authorization
│   ├── database/          # SQLite device/context persistence
│   ├── services/          # Brain adapter, command + confirmation services
│   └── tests/             # Gateway & phase test suites
├── mobile/                # Flutter companion app + native Android node
├── services/              # Service layer
├── tools/                 # Tools (app launcher)
├── assistant_engine.py    # Main assistant engine (CLI loop)
├── main.py                # CLI entry point
├── run_tag_ai.py          # Desktop voice+overlay entry point (PyQt6)
└── config.py              # Configuration re-export
```

## 🚀 Installation

```bash
git clone https://github.com/tagore1344/TAG-AI.git
cd TAG-AI
pip install -r requirements.txt
```

Create `.env` from `.env.example` and add provider keys as required.

## 🎮 Usage

```bash
python run_tag_ai.py
```

Or on Windows:

```bash
start_tag_ai.bat
```

Once `OPENAI_API_KEY` is configured, a request such as:

```text
Build the missing feature, run the tests, fix any failures, and verify it.
```

can be handled as an autonomous software-engineering task instead of a single chat response.

## 🧪 Tests

Run the agent-core tests:

```bash
python -m pytest core/agent/test_agent_core.py

# Full suite
py -m pytest            # Windows
python3 -m pytest       # Linux / macOS

# Fast subset without network calls:
py -m pytest ai/test_orchestrator_activation.py backend/tests/test_phase2.py
```

A live Astra integration test should only be run in an environment with `OPENAI_API_KEY` and a disposable/test workspace.

## 🧠 AI Providers

| Provider | File | Model | Role |
|----------|------|-------|------|
| Gemini | `ai/agents/gemini_agent.py` | gemini-2.5-flash | Coding / math / technical |
| OpenAI | `ai/agents/openai_agent.py` | gpt-4.1-mini | General conversation |
| DeepSeek | `ai/agents/deepseek_agent.py` | deepseek-chat | Cybersecurity / reasoning |

Gemini uses the modern `google-genai` SDK by default with a graceful fallback to
the legacy `google-generativeai` backend. Set `TAG_AI_GEMINI_SDK=legacy` to force
the fallback. OpenAI and DeepSeek use the OpenAI-compatible client (`openai`
package); DeepSeek points at `https://api.deepseek.com` automatically.

The `AIOrchestrator` routes each prompt to the best-suited provider via
`ModelSelector`, then automatically cascades through remaining providers when
the primary fails or its API key is missing (failure-aware fallback chain).

### Consensus modes

Set `TAG_AI_CONSENSUS_MODE` in `.env`:

* `fallback` *(default)* — one strategic provider answers per request; failed or
  unconfigured providers are skipped gracefully.
* `multi` — every available provider answers; responses are merged by the
  `ResponseMerger` and consolidated by the `ConsensusEngine`.

Availability probes (`is_*_available()` in each agent) check provider setup
without network calls, so missing keys never crash the assistant.

## 🔭 Roadmap toward Astra-class capability

1. **Agent Core — implemented:** planner, task state, model routing, verification, bounded retries.
2. **Autonomous coding — implemented foundation:** workspace inspection, file editing, terminal/test execution, Git status/diff/commit, iterative tool calls.
3. **Persistent agent memory:** project knowledge, episodic execution history, searchable task notes, context compaction.
4. **Computer-use agent:** screen observation, mouse/keyboard actions, application workflows, browser QA.
5. **Specialist agents:** architect, coder, tester, researcher, reviewer with shared task state.
6. **Evaluation harness:** benchmark Tag AI on coding, browser, computer-use, research, and recovery tasks.
7. **Improvement lab:** benchmark → propose change → sandbox → verify → human approval → deploy.

Tag AI is an agent system, not a recreation of the GPT-6 Astra foundation model. Matching Astra's underlying intelligence would require frontier-scale model training; the practical path is to make Tag AI an Astra-class orchestration, tool-use, memory, verification, and computer-control system around strong models.

The improvement lab remains sandboxed and approval-gated. Autonomous execution is powerful, but production deployment and self-modification must remain explicitly controlled.

## 📄 License

This project is for personal/educational use.
