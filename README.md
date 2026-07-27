# Switchboard — an agentic voice concierge

Talk to it like a receptionist: WebRTC in the browser → STT (faster-whisper) →
a LangGraph agent core (intent classification, memory, MCP tool-calling) →
TTS (edge-tts), with round-trip and per-stage latency logged throughout.

All four build phases are done:

- **Phase 1 — Voice loop**: STT → LLM → TTS over WebRTC, latency logged.
- **Phase 2 — Agent core**: a LangGraph graph (classify_intent →
  generate_response) with conversation memory instead of a bare LLM call.
- **Phase 3 — MCP servers**: three standalone MCP servers (scheduling,
  knowledge base, database), with the agent core acting as an MCP client and
  calling their tools through a ReAct tool-calling loop.
- **Phase 4 — Monitoring & eval**: per-turn latency persisted to
  `logs/latency.jsonl`, plus a 12-case eval set with a pass/fail scorer
  (`eval/run_eval.py`).

## Setup

1. **Python**: use 3.11 or 3.12 (not 3.13 — `aiortc` has install friction on it).

   ```powershell
   py -3.12 -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install --upgrade pip setuptools wheel
   pip install -r requirements.txt
   ```

2. **Groq API key** (free, no credit card):

   1. Go to https://console.groq.com and sign up (email, Google, or GitHub).
   2. Verify your email if prompted.
   3. Left nav → **API Keys** → **Create API Key**.
   4. Copy the key (`gsk_...`, shown once) into a `.env` file:

      ```powershell
      copy .env.example .env
      ```

      then edit `.env`:

      ```
      GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxx
      ```
   5. Check **Console → Limits** for current free-tier caps. Tool-calling uses
      `llama-3.3-70b-versatile` (more reliable at structured tool calls);
      classification/plain chat use the faster `llama-3.1-8b-instant`. Both
      have a daily token cap on the free tier — see "Known limitations" below.

3. **Run the live voice demo**:

   ```powershell
   python -m app.bot
   ```

   Confirm the terminal prints `🚀 Bot ready! (WebRTC)` and
   `→ Open: http://localhost:7860`. Open that URL, click the call button,
   and try:
   - *"What's a good name for a coffee shop?"* — plain conversation (Phase 1/2)
   - *"Can you book me an appointment for August 1st at 10 AM, my name is..."* — scheduling MCP tool
   - *"What's your refund policy?"* — knowledge-base MCP tool
   - *"What's the status of my account? My customer ID is 3."* — database MCP tool
   - *"...what about tomorrow instead?"* as a follow-up — tests conversation memory

## Frontend

The browser client (`app/static/`) is a React app built from `frontend/`
with Vite. It's a static build with no server-side rendering — `bot.py`
serves it exactly as before, no backend changes needed.

- **Editing the UI**: work in `frontend/src/`, then run `npm run dev`
  inside `frontend/` for hot reload against the real backend (the dev
  server proxies `/api/*` to `http://localhost:7860`, so run
  `python -m app.bot` in another terminal first).
- **Shipping a change**: `npm run build` inside `frontend/` — it outputs
  straight into `app/static/`, overwriting the built HTML/JS/CSS that
  `bot.py` serves. Commit the rebuilt `app/static/` alongside your
  `frontend/src/` change.

```powershell
cd frontend
npm install       # first time only
npm run dev        # hot-reload dev server on :5173, proxies /api to :7860
npm run build       # rebuilds app/static/ for bot.py to serve
```

## Verify without a mic (faster iteration, no audio needed)

```powershell
python -m scripts.test_agent_graph   # Phase 2: LangGraph memory/intent, text-only
python -m scripts.test_mcp_tools     # Phase 3: one scripted case per MCP tool
python -m eval.run_eval              # Phase 4: 12-case eval set + latency report
```

## Project layout

```
app/
├── bot.py                          # Pipecat dev-runner entrypoint (bot(runner_args)), serves the client
├── config.py                       # env loading, model/voice constants
├── pipeline.py                     # build_worker() — assembles the full pipeline
├── agent_graph.py                  # LangGraph graph: classify_intent -> generate_response
├── mcp_client.py                   # opens persistent sessions to the 3 MCP servers
├── services/
│   ├── edge_tts_service.py         # custom TTSService wrapping edge-tts
│   └── langgraph_llm_service.py    # LLM service that routes through the LangGraph agent + MCP tools
├── observability/latency_observer.py  # per-stage + round-trip latency logging (console + logs/latency.jsonl)
└── static/                         # built React client (generated — see frontend/)

frontend/                           # React + Vite source for the WebRTC client
├── src/App.tsx                     # call state machine + WebRTC offer/answer logic
├── src/components/VUMeter.tsx      # live mic/bot level meters (Web Audio AnalyserNode)
└── vite.config.ts                  # builds into ../app/static, dev-proxies /api to :7860

mcp_servers/
├── scheduling_server.py            # check_availability, book_appointment (mock in-memory calendar)
├── knowledge_base_server.py        # search_knowledge_base (ChromaDB over ~20 FAQ docs)
├── database_server.py              # get_customer_record (in-memory SQLite)
└── data/faq_docs.py                # the FAQ content

eval/
├── cases.py                        # 12 eval cases (tool exact-match + LLM-judge criteria)
└── run_eval.py                     # runs the eval set, prints pass rate + latency report

scripts/
├── test_agent_graph.py             # Phase 2 offline verification
└── test_mcp_tools.py               # Phase 3 offline verification (full message trace)
```

`bot.py` is discovered and run by Pipecat's built-in dev runner
(`pipecat.runner.run.main()`), which starts the FastAPI server and handles
the WebRTC signaling (`/api/offer`) for us. `pipeline.py`'s `build_llm_context()`
and `build_llm_stage()` are the seam Phase 2 introduced — the LLM stage is now
`LangGraphGroqLLMService`, which overrides only `_process_context` so all of
Pipecat's frame/metrics/error-handling plumbing keeps working unmodified.

## Known limitations

- **Groq free-tier daily quota**: tool-calling uses `llama-3.3-70b-versatile`
  for reliability, which has a 100k-token/day free cap — heavy iteration
  (e.g. running the eval suite repeatedly) can exhaust it for the day. The
  agent falls back to `llama-3.1-8b-instant` (a separate quota) when the
  primary model errors for any reason (rate limit or a malformed tool call),
  so it never goes fully silent, but tool-calling precision drops on the
  fallback path.
- **STT accuracy**: `faster-whisper`'s `base` model (chosen for CPU speed) can
  mishear speech, especially with background noise or a low-quality mic.
  Misheard text still flows correctly through the agent/tools — it's an STT
  accuracy tradeoff, not a pipeline bug.
- **No real-world date awareness**: the LLM doesn't know today's actual date,
  so relative phrases ("next Monday") resolve against training data rather
  than the real calendar unless the caller gives an explicit date.
- **edge-tts needs outbound internet** (calls Microsoft's cloud TTS endpoint)
  — everything else runs locally/via the Groq API, but this one step doesn't.

## Troubleshooting

- No audio back: check the terminal for a `WhisperSTTService` /
  `GroqLLMService` / `EdgeTTSService` exception first.
- Missing `GROQ_API_KEY`: `app/config.py` raises on startup if it's not set —
  double check `.env` is in the project root and filled in.
- `Sorry, I had trouble with that` spoken response: the tool-calling model(s)
  failed (see "Known limitations" above) — check the terminal for the
  underlying Groq error.
