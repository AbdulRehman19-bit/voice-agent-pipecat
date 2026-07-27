from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.observers.loggers.metrics_log_observer import MetricsLogObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.processors.audio.vad_processor import VADProcessor
from pipecat.services.groq.llm import GroqLLMService
from pipecat.services.whisper.stt import Model as WhisperModel
from pipecat.services.whisper.stt import WhisperSTTService

from app.config import (
    AUDIO_IN_SAMPLE_RATE,
    AUDIO_OUT_SAMPLE_RATE,
    EDGE_TTS_VOICE,
    GROQ_API_KEY,
    GROQ_MODEL,
    GROQ_TOOL_MODEL,
)
from app.observability.latency_observer import build_latency_observer
from app.services.edge_tts_service import EdgeTTSService
from app.services.langgraph_llm_service import LangGraphGroqLLMService

SYSTEM_PROMPT = (
    "You are a helpful, concise voice assistant. Keep answers short and conversational, "
    "since they will be read aloud."
)


def build_llm_context() -> LLMContext:
    """Phase 2: conversation memory lives here — the LLMContext is the graph's state input."""
    return LLMContext([{"role": "system", "content": SYSTEM_PROMPT}])


def build_llm_stage(mcp_tools: list) -> LangGraphGroqLLMService:
    """LangGraph agent core (classify_intent -> generate_response), the second node
    being a ReAct tool-calling loop over the three MCP servers' tools (Phase 3)."""
    return LangGraphGroqLLMService(
        api_key=GROQ_API_KEY,
        settings=GroqLLMService.Settings(model=GROQ_MODEL),
        mcp_tools=mcp_tools,
        tool_model=GROQ_TOOL_MODEL,
    )


async def build_worker(transport, mcp_tools: list) -> PipelineWorker:
    stt = WhisperSTTService(
        device="cpu",
        compute_type="int8",
        settings=WhisperSTTService.Settings(model=WhisperModel.BASE),
    )

    context = build_llm_context()
    llm = build_llm_stage(mcp_tools)
    # A separate SileroVADAnalyzer instance from the one below: this one drives
    # VADProcessor, which broadcasts VADUserStartedSpeakingFrame /
    # VADUserStoppedSpeakingFrame pipeline-wide. LLMUserAggregatorParams keeps
    # its own private VAD instance for turn-stop timing, and does not
    # broadcast those frames, so without this stage build_latency_observer()
    # never sees a user-stopped-speaking timestamp to measure round trip from.
    vad = VADProcessor(vad_analyzer=SileroVADAnalyzer())
    user_aggregator, assistant_aggregator = LLMContextAggregatorPair(
        context,
        user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()),
    )
    tts = EdgeTTSService(voice=EDGE_TTS_VOICE, sample_rate=AUDIO_OUT_SAMPLE_RATE)

    pipeline = Pipeline(
        [
            transport.input(),
            vad,
            stt,
            user_aggregator,
            llm,
            tts,
            transport.output(),
            assistant_aggregator,
        ]
    )

    return PipelineWorker(
        pipeline,
        params=PipelineParams(
            enable_metrics=True,
            enable_usage_metrics=True,
            audio_in_sample_rate=AUDIO_IN_SAMPLE_RATE,
            audio_out_sample_rate=AUDIO_OUT_SAMPLE_RATE,
        ),
        observers=[MetricsLogObserver(), build_latency_observer()],
    )
