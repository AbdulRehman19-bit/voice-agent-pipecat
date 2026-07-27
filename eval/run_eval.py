"""Phase 4 eval runner: scores the eval set (tool exact-match + LLM-as-judge)
and reports average end-to-end voice latency from logs/latency.jsonl
(populated by live runs via app/observability/latency_observer.py).

Run with:
    python -m eval.run_eval
"""

import asyncio
import json
import time
from contextlib import AsyncExitStack
from dataclasses import dataclass

from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.groq.llm import GroqLLMService

from app.config import GROQ_API_KEY, GROQ_MODEL, GROQ_TOOL_MODEL
from app.mcp_client import open_mcp_tools
from app.observability.latency_observer import LATENCY_LOG_PATH
from app.pipeline import SYSTEM_PROMPT
from app.services.langgraph_llm_service import LangGraphGroqLLMService
from eval.cases import EVAL_CASES, EvalCase


@dataclass
class CaseResult:
    case: EvalCase
    passed: bool
    tool_match: bool
    judge_passed: bool | None
    called_tools: list[str]
    response: str
    latency_ms: float


async def llm_judge(service: LangGraphGroqLLMService, response: str, criteria: str) -> bool:
    verdict = await service.run_inference(
        context=LLMContext(
            [{"role": "user", "content": f'Response: "{response}"\nCriteria: {criteria}'}]
        ),
        max_tokens=5,
        system_instruction=(
            "You are grading a voice assistant's response against one criterion. "
            "Reply with exactly one word: PASS or FAIL."
        ),
    )
    return (verdict or "").strip().upper().startswith("PASS")


async def run_case(service: LangGraphGroqLLMService, case: EvalCase) -> CaseResult:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Replay all but the last turn for real, so multi-turn cases (e.g. memory
    # resolution) build on the agent's own actual prior responses.
    for user_text in case.turns[:-1]:
        messages.append({"role": "user", "content": user_text})
        result = await service._graph.ainvoke(
            {"context": LLMContext(messages), "intent": "", "response": ""}
        )
        messages.append({"role": "assistant", "content": result["response"]})

    messages.append({"role": "user", "content": case.turns[-1]})

    start = time.perf_counter()
    result = await service._graph.ainvoke(
        {"context": LLMContext(messages), "intent": "", "response": ""}
    )
    latency_ms = (time.perf_counter() - start) * 1000

    response = result["response"]
    called_tools = list(service.last_tool_calls)

    if case.expected_tool is None:
        tool_match = not called_tools
    else:
        tool_match = case.expected_tool in called_tools

    judge_passed = None
    if case.judge_criteria:
        judge_passed = await llm_judge(service, response, case.judge_criteria)

    passed = tool_match and (judge_passed if judge_passed is not None else True)

    return CaseResult(
        case=case,
        passed=passed,
        tool_match=tool_match,
        judge_passed=judge_passed,
        called_tools=called_tools,
        response=response,
        latency_ms=latency_ms,
    )


def report_live_latency():
    if not LATENCY_LOG_PATH.exists():
        print("Live voice latency: no samples yet in logs/latency.jsonl (run app.bot and talk to it first).")
        return

    records = [json.loads(line) for line in LATENCY_LOG_PATH.read_text().splitlines() if line.strip()]
    round_trips = [r["round_trip_ms"] for r in records if r.get("round_trip_ms") is not None]
    stage_totals: dict[str, list[float]] = {}
    for r in records:
        for stage, ms in r.get("stage_ttfb_ms", {}).items():
            stage_totals.setdefault(stage, []).append(ms)

    print(f"Live voice latency ({len(records)} turns logged in logs/latency.jsonl):")
    if round_trips:
        print(f"  avg round_trip: {sum(round_trips) / len(round_trips):.0f}ms")
    for stage, values in stage_totals.items():
        print(f"  avg {stage}_ttfb: {sum(values) / len(values):.0f}ms")


async def main():
    async with AsyncExitStack() as stack:
        mcp_tools = await open_mcp_tools(stack)
        service = LangGraphGroqLLMService(
            api_key=GROQ_API_KEY,
            settings=GroqLLMService.Settings(model=GROQ_MODEL),
            mcp_tools=mcp_tools,
            tool_model=GROQ_TOOL_MODEL,
        )

        results = []
        for case in EVAL_CASES:
            result = await run_case(service, case)
            results.append(result)
            status = "PASS" if result.passed else "FAIL"
            print(f"[{status}] {case.id}  ({result.latency_ms:.0f}ms, tools={result.called_tools})")
            if not result.passed:
                print(f"         expected_tool={case.expected_tool!r} tool_match={result.tool_match} "
                      f"judge_passed={result.judge_passed}")
                print(f"         response: {result.response}")

    passed_count = sum(1 for r in results if r.passed)
    avg_latency = sum(r.latency_ms for r in results) / len(results)

    print()
    print("=" * 60)
    print(f"Eval pass rate: {passed_count}/{len(results)} ({100 * passed_count / len(results):.0f}%)")
    print(f"Eval avg agent-core latency (text-level, no STT/TTS): {avg_latency:.0f}ms")
    print()
    report_live_latency()


if __name__ == "__main__":
    asyncio.run(main())
