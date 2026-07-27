from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.tools import BaseTool
from langchain_groq import ChatGroq
from langgraph.prebuilt import create_react_agent
from loguru import logger

from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.services.groq.llm import GroqLLMService

from app.agent_graph import INTENT_LABELS, INTENT_PROMPTS, build_agent_graph

BASE_PERSONA = (
    "You are a helpful, concise voice assistant. Keep answers short and conversational, "
    "since they will be read aloud."
)

TOOL_HINT = (
    "You have tools for checking/booking appointments, searching this business's own FAQ "
    "knowledge base, and looking up customer account records. Only use a tool for those three "
    "things specifically — never for general knowledge, trivia, or anything unrelated to this "
    "business's appointments/FAQ/accounts, even if it sounds like a search. After a tool "
    "returns, your reply MUST state the actual result in plain spoken language (the confirmed "
    "date/time, the FAQ answer, or the account details) — never just say you've handled it or "
    "ask a vague follow-up without repeating what the tool told you."
)


def _to_langchain_messages(turns: list[dict]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for turn in turns:
        role, content = turn.get("role"), turn.get("content", "")
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))
    return messages


class LangGraphGroqLLMService(GroqLLMService):
    """Drop-in replacement for GroqLLMService that routes generation through a
    LangGraph agent core: classify_intent -> generate_response, where
    generate_response is itself a ReAct tool-calling loop (via
    langgraph.prebuilt.create_react_agent) bound to the three MCP servers'
    tools — this is the "agent core becomes an MCP client" piece of Phase 3.

    Overriding only `_process_context` keeps every other GroqLLMService/
    BaseOpenAILLMService behavior intact for free: LLMFullResponseStartFrame/
    EndFrame framing, processing-metrics timing, and error handling all still
    happen in the base class's `process_frame`, which calls this method.
    """

    def __init__(
        self,
        *,
        api_key: str,
        mcp_tools: list[BaseTool] | None = None,
        tool_model: str | None = None,
        **kwargs,
    ):
        super().__init__(api_key=api_key, **kwargs)
        self._mcp_tools = mcp_tools or []
        self._react_agent = None
        self._react_agent_fallback = None
        if self._mcp_tools:
            # temperature=0: Groq's tool-calling occasionally emits malformed
            # multi-tool-call text (rejected with tool_use_failed) at default
            # sampling; lower temperature makes it noticeably less frequent.
            primary_model = tool_model or self._settings.model
            self._react_agent = create_react_agent(
                ChatGroq(api_key=api_key, model=primary_model, temperature=0), self._mcp_tools
            )
            # A second agent on a different model, tried only if the primary
            # fails — covers both malformed tool-call grammar (bad luck on that
            # model) and the primary model's daily quota being exhausted (a
            # different model has a separate quota), rather than uselessly
            # retrying the same broken/exhausted model twice.
            fallback_model = self._settings.model
            if fallback_model != primary_model:
                self._react_agent_fallback = create_react_agent(
                    ChatGroq(api_key=api_key, model=fallback_model, temperature=0), self._mcp_tools
                )
        self._graph = build_agent_graph(self._classify_intent, self._generate_response)
        # Names of tools called during the most recent _generate_response —
        # read by the Phase 4 eval harness for tool exact-match scoring.
        self.last_tool_calls: list[str] = []

    async def _classify_intent(self, context: LLMContext) -> str:
        last_user_message = next(
            (m["content"] for m in reversed(context.get_messages()) if m.get("role") == "user"),
            "",
        )
        classify_context = LLMContext(
            [
                {
                    "role": "user",
                    "content": f"Message: {last_user_message!r}",
                }
            ]
        )
        label = await self.run_inference(
            context=classify_context,
            max_tokens=5,
            system_instruction=(
                "You are an intent classifier for a voice assistant. Reply with exactly "
                f"one word, one of: {', '.join(INTENT_LABELS)}. No punctuation, no explanation."
            ),
        )
        label = (label or "").strip().lower().strip(".")
        if label not in INTENT_LABELS:
            logger.debug(f"{self}: unrecognized intent label {label!r}, defaulting to 'other'")
            label = "other"
        return label

    async def _generate_response(self, context: LLMContext, intent: str) -> str:
        turns = [m for m in context.get_messages() if m.get("role") != "system"]
        instruction = f"{BASE_PERSONA} {INTENT_PROMPTS[intent]}"

        self.last_tool_calls = []

        if self._react_agent is not None:
            instruction = f"{instruction} {TOOL_HINT}"
            messages: list[BaseMessage] = [SystemMessage(content=instruction)]
            messages.extend(_to_langchain_messages(turns))

            # Try the primary tool-calling model, then the fallback model on a
            # different quota if the primary fails for any reason — malformed
            # tool-call grammar (Groq occasionally emits invalid multi-call
            # text) or a Groq rate-limit/quota error are both non-deterministic
            # per-model, so switching models is more useful than retrying the
            # same (possibly exhausted) one twice.
            agents = [self._react_agent]
            if self._react_agent_fallback is not None:
                agents.append(self._react_agent_fallback)

            last_error: Exception | None = None
            for i, agent in enumerate(agents):
                try:
                    result = await agent.ainvoke({"messages": messages})
                    self.last_tool_calls = [
                        call["name"]
                        for m in result["messages"]
                        for call in (getattr(m, "tool_calls", None) or [])
                    ]
                    final_message = result["messages"][-1]
                    return final_message.content or ""
                except Exception as e:
                    last_error = e
                    logger.warning(f"{self}: ReAct agent (model {i + 1}/{len(agents)}) failed: {e}")

            logger.warning(f"{self}: ReAct agent failed on all models, falling back: {last_error}")
            return "Sorry, I had trouble with that — could you say it again?"

        # No MCP tools loaded (e.g. offline unit test) — fall back to a bare call.
        # Drop the context's own system message here too: system_instruction
        # already carries persona + intent guidance, and the adapter keeps
        # both rather than replacing one with the other if left in.
        text = await self.run_inference(context=LLMContext(turns), system_instruction=instruction)
        return text or ""

    async def _process_context(self, context: LLMContext):
        # Not a token stream (run_inference is a one-shot call), so TTFB here
        # is the full classify_intent -> generate_response graph latency
        # rather than a true first-token time. Still feeds the same
        # MetricsFrame/TTFBMetricsData path the Phase 1 latency observer reads.
        await self.start_ttfb_metrics()
        result = await self._graph.ainvoke({"context": context, "intent": "", "response": ""})
        await self.stop_ttfb_metrics()
        logger.debug(f"{self}: LangGraph intent={result['intent']!r} response={result['response']!r}")
        await self._push_llm_text(result["response"])
