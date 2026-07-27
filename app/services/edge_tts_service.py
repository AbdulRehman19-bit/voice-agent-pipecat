import io
from collections.abc import AsyncGenerator

import av
import edge_tts

from pipecat.frames.frames import ErrorFrame, Frame, TTSAudioRawFrame
from pipecat.services.settings import TTSSettings
from pipecat.services.tts_service import TTSService

# edge-tts has no separate "model" concept and we don't translate Language
# enums to its voice names, so both are explicitly None rather than left
# NOT_GIVEN (which TTSService.validate_complete() would otherwise flag).


class EdgeTTSService(TTSService):
    """Pipecat TTS service wrapping the free `edge-tts` package.

    Pipecat has no built-in edge-tts service class, so this buffers the MP3
    stream edge-tts returns and decodes it to PCM in-memory via PyAV (already
    a transitive dependency of aiortc, so no extra ffmpeg install is needed).

    Modeled on pipecat.services.groq.tts.GroqTTSService: push_start_frame and
    push_stop_frames are left True so the base TTSService class emits
    TTSStartedFrame/TTSStoppedFrame and starts TTFB metrics automatically;
    run_tts only needs to stop the TTFB clock on the first audio chunk and
    yield audio frames.
    """

    def __init__(self, voice: str = "en-US-AriaNeural", sample_rate: int = 24000, **kwargs):
        super().__init__(
            push_start_frame=True,
            push_stop_frames=True,
            sample_rate=sample_rate,
            settings=TTSSettings(model=None, voice=voice, language=None),
            **kwargs,
        )
        self._voice = voice

    def can_generate_metrics(self) -> bool:
        return True

    async def run_tts(self, text: str, context_id: str) -> AsyncGenerator[Frame, None]:
        measuring_ttfb = True
        try:
            communicate = edge_tts.Communicate(text, self._voice)
            mp3_buf = bytearray()
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    mp3_buf.extend(chunk["data"])

            container = av.open(io.BytesIO(bytes(mp3_buf)))
            resampler = av.AudioResampler(format="s16", layout="mono", rate=self.sample_rate)
            for frame in container.decode(audio=0):
                for rframe in resampler.resample(frame):
                    pcm_bytes = bytes(rframe.planes[0])
                    if not pcm_bytes:
                        continue
                    if measuring_ttfb:
                        await self.stop_ttfb_metrics()
                        measuring_ttfb = False
                    yield TTSAudioRawFrame(
                        pcm_bytes,
                        self.sample_rate,
                        1,
                        context_id=context_id,
                    )
        except Exception as e:
            yield ErrorFrame(error=f"EdgeTTSService error: {e}")
