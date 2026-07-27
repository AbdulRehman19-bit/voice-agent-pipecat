from typing import Callable, Coroutine, TypedDict

from langgraph.graph import END, START, StateGraph

from pipecat.processors.aggregators.llm_context import LLMContext

INTENT_LABELS = ("question", "request", "chitchat", "other")

INTENT_PROMPTS = {
    "question": "The caller is asking a factual question. Answer it directly and concisely.",
    "request": "The caller is asking you to do or help with something concrete. Be action-oriented.",
    "chitchat": "The caller is making small talk or greeting you. Keep it warm and brief.",
    "other": "Respond helpfully to whatever the caller said.",
}

ClassifyFn = Callable[[LLMContext], Coroutine[None, None, str]]
RespondFn = Callable[[LLMContext, str], Coroutine[None, None, str]]


class AgentState(TypedDict):
    context: LLMContext
    intent: str
    response: str


def build_agent_graph(classify_intent: ClassifyFn, generate_response: RespondFn):
    """Two-node agent core: classify_intent -> generate_response.

    The running conversation (the LLMContext passed in on every turn, which
    already carries the full message history) is the graph's memory — no
    separate persistence layer is needed for a single-process voice demo.
    """

    async def classify_intent_node(state: AgentState) -> dict:
        intent = await classify_intent(state["context"])
        return {"intent": intent}

    async def generate_response_node(state: AgentState) -> dict:
        response = await generate_response(state["context"], state["intent"])
        return {"response": response}

    graph = StateGraph(AgentState)
    graph.add_node("classify_intent", classify_intent_node)
    graph.add_node("generate_response", generate_response_node)
    graph.add_edge(START, "classify_intent")
    graph.add_edge("classify_intent", "generate_response")
    graph.add_edge("generate_response", END)
    return graph.compile()
