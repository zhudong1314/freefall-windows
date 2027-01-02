"""Always-on local listening for Live mode without a cloud realtime model.

The microphone stream is segmented by the same energy VAD push to talk uses.
While the user speaks, partial transcripts go to the client as
`live.transcript` (`final: false`); when speech ends the final transcript is
sent (`final: true`) and handed to the session's `local_utterance`, which
stops a running task first so speaking interrupts it. Audio stays on this
computer: only the configured speech-to-text (for example SenseVoice) runs.
"""

from __future__ import annotations

import asyncio
import time
from contextlib import suppress

from ..audio.utterance import clean_transcript
from ..audio.vad import EnergyVAD

RATE = 24_000
PARTIAL_EVERY_S = 0.7
QUEUE_CHUNKS = 240  # about 5 s of 20 ms chunks: never build up stale audio
MIN_PARTIAL_S = 0.35


class LocalListener:
    """VAD + streaming transcripts over the live audio stream of one session."""

    def __init__(self, session, stt, *, partial_every_s: float = PARTIAL_EVERY_S, vad: EnergyVAD | None = None):
        self.session = session
        self.stt = stt
        self.partial_every_s = partial_every_s
        self.vad = vad or EnergyVAD(
            rate=RATE,
            hangover_ms=650,
            hangover_per_s_ms=800,
            max_hangover_ms=2500,
            max_utterance_s=20.0,
        )
        self.q: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=QUEUE_CHUNKS)
        self.task: asyncio.Task | None = None
        self.partial_task: asyncio.Task | None = None
        self._speaking = False
        self._last_partial = 0.0
        self._partial_text = ""
        self._gen = 0

    def start(self) -> None:
        if self.task is None:
            self.task = asyncio.create_task(self._run(), name="freefall-local-listen")

    def feed_audio(self, pcm: bytes) -> None:
        """A PCM16 24 kHz mono chunk from the client (never blocks the reader)."""
        if not pcm or self.task is None:
            return
        while True:
            try:
                self.q.put_nowait(pcm)
                return
            except asyncio.QueueFull:
                with suppress(asyncio.QueueEmpty):
                    self.q.get_nowait()

    async def close(self) -> None:
        task, self.task = self.task, None
        partial, self.partial_task = self.partial_task, None
        if partial is not None and not partial.done():
            partial.cancel()
        if task is not None:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        if partial is not None:
            await asyncio.gather(partial, return_exceptions=True)
        if self._speaking:
            self._speaking = False
            await self._emit("live.activity", who="user", active=False)

    async def _emit(self, kind: str, **data) -> None:
        with suppress(Exception):
            await self.session.emit(kind, **data)

    async def _run(self) -> None:
        while True:
            pcm = await self.q.get()
            if pcm is None:
                return
            for ev in self.vad.feed(pcm, emit_speech=False):
                if ev.kind == "start":
                    self._speaking = True
                    self._gen += 1
                    self._partial_text = ""
                    self._last_partial = 0.0
                    await self._emit("live.activity", who="user", active=True)
                elif ev.kind == "end":
                    await self._finish(ev.pcm)
            if self._speaking:
                await self._maybe_partial()

    async def _maybe_partial(self) -> None:
        now = time.monotonic()
        if now - self._last_partial < self.partial_every_s:
            return
        if self.partial_task is not None and not self.partial_task.done():
            return
        pcm = self.vad.utterance()
        if len(pcm) < RATE * 2 * MIN_PARTIAL_S:
            return
        self._last_partial = now
        self.partial_task = asyncio.create_task(self._partial(pcm, self._gen), name="freefall-local-partial")

    async def _partial(self, pcm: bytes, gen: int) -> None:
        try:
            text = clean_transcript(await self.stt.transcribe(pcm, RATE))
        except Exception:
            return
        if not text or gen != self._gen or not self._speaking or text == self._partial_text:
            return
        self._partial_text = text
        await self._emit("live.transcript", role="user", text=text, final=False)

    async def _finish(self, pcm: bytes) -> None:
        gen = self._gen
        self._speaking = False
        partial, self.partial_task = self.partial_task, None
        if partial is not None and not partial.done():
            partial.cancel()
            await asyncio.gather(partial, return_exceptions=True)
        try:
            text = clean_transcript(await self.stt.transcribe(pcm, RATE))
        except Exception as exc:
            await self._emit("live.activity", who="user", active=False)
            await self._emit("error", code="audio", message=f"语音识别失败：{type(exc).__name__}")
            return
        await self._emit("live.activity", who="user", active=False)
        if not text:
            return
        await self._emit("live.transcript", role="user", text=text, final=True)
        if gen == self._gen:  # a newer utterance did not start while transcribing
            await self.session.local_utterance(text)
