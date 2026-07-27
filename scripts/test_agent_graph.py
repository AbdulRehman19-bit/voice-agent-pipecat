"""Offline Phase 2 verification: exercises the LangGraph agent core directly
(classify_intent -> generate_response) with no mic/WebRTC/TTS involved.

Run with:
    python -m scripts.test_agent_graph
"""

import asyncio

from pipecat.services.groq.llm import GroqLLMService

from app.config import GROQ_API_KEY, GROQ_MODEL
from app.pipeline import SYSTEM_PROMPT
from app.services.langgraph_llm_service import LangGraphGroqLLMService


async def main():
    service = LangGraphGroqLLMService(
        api_key=GROQ_API_KEY, settings=GroqLLMService.Settings(model=GROQ_MODEL)
    )

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    async def turn(user_text: str):
        messages.append({"role": "user", "content": user_text})
        from pipecat.processors.aggregators.llm_context import LLMContext

        result = await service._graph.ainvoke(
            {"context": LLMContext(messages), "intent": "", "response": ""}
        )
        print(f"User: {user_text}")
        print(f"  [intent: {result['intent']}]")
        print(f"Bot:  {result['response']}\n")
        messages.append({"role": "assistant", "content": result["response"]})

    # Verification case from the Phase 2 spec: the second turn's "instead"
    # must resolve against what was asked in the first turn.
    await turn("Can you check if there's an appointment available this Friday?")
    await turn("What about tomorrow instead?")


if __name__ == "__main__":
    asyncio.run(main())
