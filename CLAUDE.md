# Switchboard

Voice agent: real-time STT/TTS pipeline (Pipecat) → LangGraph agent core → three MCP servers (scheduling, knowledge base, database). Full architecture and the phased build plan live in `switchboard-project-spec.md` — read it before starting a new phase, and follow its "Verify" step for whichever phase you're on before calling it done.

This file is a starting point. Prune it as the repo takes shape — delete anything Claude stops needing to be told.

## Setup

- Python 3.11+, virtualenv in `.venv`
- Install: `pip install -r requirements.txt`
- Copy `.env.example` to `.env` and set at least one LLM key (`GROQ_API_KEY` or `GEMINI_API_KEY`) before running anything

## Run commands

- Backend: `uvicorn backend.main:app --reload`
- One MCP server standalone (for testing without the full pipeline): `python -m backend.mcp_servers.<name>.server`
- Full test suite: `pytest tests/ -v`
- Single test file: `pytest tests/test_<name>.py -v`
- Eval set: `python backend/eval/run_eval.py`

## Code style

- Type hints on all function signatures
- Async/await for anything on the voice path — STT calls, MCP calls, LLM calls, TTS calls. No blocking calls in that path; this project is latency-sensitive and blocking code will show up directly in the round-trip time
- One MCP server per directory under `backend/mcp_servers/`, each with its own `server.py` (tool definitions) and `client_test.py` (standalone test that calls the tools directly, no pipeline involved)

## Architecture decisions

- The agent core is the only MCP *client*. MCP servers don't call each other.
- Conversation memory lives in LangGraph state. MCP servers are stateless per call — don't cache conversation context in them.
- All latency logging goes through `backend/monitoring/timing.py`. Use it instead of ad hoc timing calls so every number ends up in one place.

## Testing instructions

- Every MCP server needs a `client_test.py` that exercises its tools directly, independent of the voice pipeline.
- Every phase's "Verify" step in `switchboard-project-spec.md` should end in a runnable script or test, not a manual check — write the test as part of the phase, not after.

## Gotchas

- faster-whisper downloads model weights on first run — a slow first call isn't a bug.
- Pipecat's WebRTC transport needs a real or virtual audio device to test locally. Once you find the setup that works on your machine, write it down here.

## Repo etiquette

- One branch per phase: `phase-1-voice-loop`, `phase-2-agent-core`, `phase-3-mcp-servers`, `phase-4-monitoring`. Merge to `main` only after that phase's verify step passes.
- Commit messages state what changed and which phase it belongs to.
