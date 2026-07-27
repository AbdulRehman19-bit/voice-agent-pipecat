import json
import time
from pathlib import Path

from pipecat.observers.user_bot_latency_observer import LatencyBreakdown, UserBotLatencyObserver

LATENCY_LOG_PATH = Path(__file__).resolve().parent.parent.parent / "logs" / "latency.jsonl"


def build_latency_observer() -> UserBotLatencyObserver:
    """Console-log a per-turn round-trip + per-stage latency line, and persist
    each turn as a JSON line to logs/latency.jsonl for the Phase 4 eval report.

    Pipecat ships UserBotLatencyObserver, which already measures the
    VADUserStoppedSpeakingFrame -> BotStartedSpeakingFrame round trip and
    (with enable_metrics=True in PipelineParams) collects per-service TTFB
    breakdown. This wires console printing + persistence on top of its events
    instead of re-deriving the timings by hand.
    """
    observer = UserBotLatencyObserver()
    pending: dict[str, float | None] = {"round_trip_ms": None}

    @observer.event_handler("on_latency_measured")
    async def on_latency_measured(_observer: UserBotLatencyObserver, latency_seconds: float):
        pending["round_trip_ms"] = latency_seconds * 1000
        print(f"[latency] round_trip={pending['round_trip_ms']:.0f}ms")

    @observer.event_handler("on_latency_breakdown")
    async def on_latency_breakdown(_observer: UserBotLatencyObserver, breakdown: LatencyBreakdown):
        stage_ms = {m.processor: m.duration_secs * 1000 for m in breakdown.ttfb}
        stage_str = "  ".join(f"{name}_ttfb={ms:.0f}ms" for name, ms in stage_ms.items())
        print(f"[latency] {stage_str}")

        record = {
            "timestamp": time.time(),
            "round_trip_ms": pending["round_trip_ms"],
            "stage_ttfb_ms": stage_ms,
        }
        LATENCY_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(LATENCY_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        pending["round_trip_ms"] = None

    return observer
