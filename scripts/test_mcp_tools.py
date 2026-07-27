"""Offline Phase 3 verification: one scripted conversation per MCP tool,
exercising the full LangGraph agent core + MCP client + tool servers with no
mic/WebRTC/TTS involved.

Run with:
    python -m scripts.test_mcp_tools
"""

import asyncio
from contextlib import AsyncExitStack

from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.groq.llm import GroqLLMService

from app.config import GROQ_API_KEY, GROQ_MODEL, GROQ_TOOL_MODEL
from app.mcp_client import open_mcp_tools
from app.pipeline import SYSTEM_PROMPT
from app.services.langgraph_llm_service import LangGraphGroqLLMService


async def run_case(service: LangGraphGroqLLMService, label: str, user_text: str):
    print(f"=== {label} ===")
    print(f"User: {user_text}")

    # Bypass the graph so we can see the ReAct agent's full message trace
    # (tool calls + tool results), not just the final synthesized answer.
    from pipecat.processors.aggregators.llm_context import LLMContext as _Ctx

    context = _Ctx([{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_text}])
    intent = await service._classify_intent(context)
    print(f"  [intent: {intent}]")

    from langchain_core.messages import SystemMessage

    from app.services.langgraph_llm_service import BASE_PERSONA, TOOL_HINT, _to_langchain_messages
    from app.agent_graph import INTENT_PROMPTS

    turns = [m for m in context.get_messages() if m.get("role") != "system"]
    instruction = f"{BASE_PERSONA} {INTENT_PROMPTS[intent]} {TOOL_HINT}"
    messages = [SystemMessage(content=instruction)] + _to_langchain_messages(turns)
    result = await service._react_agent.ainvoke({"messages": messages})

    for m in result["messages"]:
        kind = type(m).__name__
        tool_calls = getattr(m, "tool_calls", None)
        if tool_calls:
            print(f"  [{kind}] tool_calls={tool_calls}")
        else:
            print(f"  [{kind}] {m.content!r}")
    print(f"Bot:  {result['messages'][-1].content}\n")


async def main():
    async with AsyncExitStack() as stack:
        print("Opening persistent sessions to all three MCP servers...")
        mcp_tools = await open_mcp_tools(stack)
        print(f"Loaded tools: {[t.name for t in mcp_tools]}\n")

        service = LangGraphGroqLLMService(
            api_key=GROQ_API_KEY,
            settings=GroqLLMService.Settings(model=GROQ_MODEL),
            mcp_tools=mcp_tools,
            tool_model=GROQ_TOOL_MODEL,
        )

        # One scripted conversation per MCP server, per the Phase 3 spec.
        await run_case(
            service,
            "Scheduling server",
            "Book me an appointment for 2026-08-01 at 10:00, my name is Sam.",
        )
        await run_case(service, "Knowledge base server", "What's your refund policy?")
        await run_case(
            service, "Database server", "What's the status of my account? My customer ID is 3."
        )


if __name__ == "__main__":
    asyncio.run(main())
