import os

from dotenv import load_dotenv

load_dotenv()

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")
# Tool-calling (the MCP ReAct agent) is more reliable on the larger model —
# the 8B model above occasionally emits malformed multi-tool-call text that
# Groq's API rejects outright (tool_use_failed). Classification/plain chat
# stay on the fast 8B model; only the tool loop pays the 70B latency cost.
GROQ_TOOL_MODEL = os.getenv("GROQ_TOOL_MODEL", "llama-3.3-70b-versatile")
EDGE_TTS_VOICE = os.getenv("EDGE_TTS_VOICE", "en-US-AriaNeural")

AUDIO_IN_SAMPLE_RATE = 16000
AUDIO_OUT_SAMPLE_RATE = 24000

HOST = "0.0.0.0"
PORT = 7860

if not GROQ_API_KEY:
    raise RuntimeError(
        "GROQ_API_KEY is not set. Copy .env.example to .env and fill in your Groq API key."
    )
