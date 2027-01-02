import asyncio
import json
import math
import struct
from unittest.mock import patch

from freefall.config import Config
from freefall.live.local import RATE, LocalListener
from freefall.server.session import Session, is_resume


class FakeSession:
    def __init__(self):
        self.events = []
        self.utterances = []

    async def emit(self, kind, **data):
        self.events.append((kind, data))

    async def local_utterance(self, text):
        self.utterances.append(text)


class FakeSTT:
    async def transcribe(self, pcm, rate):
        return f"打开记事本 {len(pcm) / 2 / rate:.1f}"


def tone(seconds: float, amp: int = 12000) -> bytes:
    n = int(seconds * RATE)
    return b"".join(struct.pack("<h", int(amp * math.sin(2 * math.pi * 440 * i / RATE))) for i in range(n))


def run_listener(speech_chunks: int = 12, silence_chunks: int = 24, closing: bool = True):
    async def run():
        session, stt = FakeSession(), FakeSTT()
        listener = LocalListener(session, stt, partial_every_s=0.3)
        listener.start()
        for _ in range(speech_chunks):
            listener.feed_audio(tone(0.1))
            await asyncio.sleep(0.01)
        for _ in range(silence_chunks):
            listener.feed_audio(b"\x00\x00" * (RATE // 10))
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.5)
        if closing:
            await listener.close()
        return session, listener

    return asyncio.run(run())


def test_local_listening_streams_partials_and_hands_over_the_final():
    session, _ = run_listener()
    events = session.events
    assert any(k == "live.activity" and d["who"] == "user" and d["active"] for k, d in events)
    assert any(
        k == "live.transcript" and d["role"] == "user" and d["final"] is False for k, d in events
    ), events
    assert any(
        k == "live.transcript" and d["role"] == "user" and d["final"] is True for k, d in events
    ), events
    assert any(k == "live.activity" and d["who"] == "user" and d["active"] is False for k, d in events)
    assert len(session.utterances) == 1 and session.utterances[0].startswith("打开记事本")


def test_closing_while_speaking_stops_the_activity():
    async def run():
        session = FakeSession()
        listener = LocalListener(session, FakeSTT(), partial_every_s=5.0)
        listener.start()
        for _ in range(8):
            listener.feed_audio(tone(0.1))
            await asyncio.sleep(0.01)
        await asyncio.sleep(0.1)
        await listener.close()
        return session

    session = asyncio.run(run())
    assert session.events[-1] == ("live.activity", {"who": "user", "active": False})
    assert session.utterances == []


class SlowSTT:
    def __init__(self):
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def transcribe(self, pcm, rate):
        self.started.set()
        await self.release.wait()
        return "慢"


def test_closing_while_transcribing_still_ends_the_activity():
    async def run():
        session, stt = FakeSession(), SlowSTT()
        listener = LocalListener(session, stt, partial_every_s=5.0)
        listener.start()
        for _ in range(12):
            listener.feed_audio(tone(0.1))
            await asyncio.sleep(0.01)
        for _ in range(24):
            listener.feed_audio(b"\x00\x00" * (RATE // 10))
            await asyncio.sleep(0.01)
        await asyncio.wait_for(stt.started.wait(), 2)
        await listener.close()
        stt.release.set()
        return session

    session = asyncio.run(run())
    assert ("live.activity", {"who": "user", "active": False}) in session.events
    assert session.utterances == []


def test_resume_words_are_recognised():
    for word in ["继续", "继续。", "接着", "继续刚才的", "Continue", "go on", "resume", "继续刚才的任务"]:
        assert is_resume(word), word
    for word in ["停止", "打开记事本", "继续写一首诗", "continue to the next page"]:
        assert not is_resume(word), word


class FakeBrain:
    def __init__(self, busy=False, resume_title=None):
        self.live = None
        self.local = False
        self.local_listener = None
        self._live_starting = False
        self.stopping = False
        self.resume_title = resume_title
        self.busy = busy
        self.started = []
        self.stopped = []
        self.errors = []

    def guard_tripped(self):
        return False

    def planning_busy(self):
        return self.busy

    async def answers_drive(self, text, how):
        return False

    async def stop(self, reason=""):
        self.stopped.append(reason)

    async def start(self, text, **kw):
        self.started.append((text, kw))

    async def emit(self, kind, **data):
        self.errors.append((kind, data))


def test_speaking_interrupts_the_running_task_and_the_words_become_the_next_one():
    brain = FakeBrain(busy=True)
    asyncio.run(Session.local_utterance(brain, "打开浏览器"))
    assert len(brain.stopped) == 1
    assert brain.started == [("打开浏览器", {"user": True})]


def test_continue_resumes_the_task_that_was_stopped():
    brain = FakeBrain(resume_title="打开记事本写周报")
    asyncio.run(Session.local_utterance(brain, "继续"))
    assert brain.stopped == []
    assert brain.started == [("打开记事本写周报", {"user": True, "resume": True})]
    assert brain.resume_title is None


def test_stop_word_stops_without_starting_a_new_task():
    brain = FakeBrain(busy=True)
    asyncio.run(Session.local_utterance(brain, "停止"))
    assert len(brain.stopped) == 1
    assert brain.started == []


def test_continue_while_a_task_is_running_does_not_stop_it():
    brain = FakeBrain(busy=True, resume_title="打开记事本写周报")
    asyncio.run(Session.local_utterance(brain, "继续"))
    assert brain.stopped == []
    assert brain.started == []


class FakeListenerBrain:
    def __init__(self):
        self.local = False
        self.local_listener = None
        self.live = None
        self._live_starting = False
        self.audio_overflow = True
        self.events = []

    def guard_tripped(self):
        return False

    def speech(self):
        return FakeSTT()

    def drop_audio(self):
        pass

    async def emit(self, kind, **data):
        self.events.append((kind, data))


class OffSTT:
    name = "off"


def test_local_live_refuses_when_speech_is_off():
    async def run():
        brain = FakeListenerBrain()
        brain.speech = OffSTT
        await Session.local_live_start(brain)
        assert brain.local_listener is None
        assert brain.events[-1][0] == "live.state"
        assert brain.events[-1][1]["on"] is False
        assert "speech model" in brain.events[-1][1]["error"]

    asyncio.run(run())


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, msg):
        self.sent.append(json.loads(msg))


def test_owner_explicit_cloud_live_is_not_blocked_by_local_speech():
    async def run():
        ws = FakeWS()
        s = Session(Config(stt="sensevoice:small", live_provider="gemini-live:gemini-live-1"), ws=ws)
        s.owner = True
        with patch("freefall.live.make_backend", side_effect=RuntimeError("test backend unavailable")):
            try:
                await s.live_start("gemini-live:gemini-live-1")
            except Exception as exc:
                error = str(exc)
            else:
                error = ""
        states = [m["data"] for m in ws.sent if m.get("type") == "live.state"]
        return error, states

    error, states = asyncio.run(run())
    assert "in use on this Mac" not in error
    assert "test backend unavailable" in error
    assert states and states[-1]["on"] is False and "test backend unavailable" in states[-1]["error"]


def test_live_start_without_a_choice_still_refuses_local_speech():
    async def run():
        ws = FakeWS()
        s = Session(Config(stt="sensevoice:small", live_provider="gemini-live:gemini-live-1"), ws=ws)
        s.owner = True
        try:
            await s.live_start()
        except Exception as exc:
            return str(exc), [m["data"] for m in ws.sent if m.get("type") == "live.state"]
        return "", []

    error, states = asyncio.run(run())
    assert "voice stays on this Mac" in error
    assert states and states[-1]["on"] is False
    assert "in use on this Mac" in states[-1]["error"]


def test_local_live_start_and_stop_report_live_state():
    async def run():
        brain = FakeListenerBrain()
        await Session.local_live_start(brain)
        assert brain.local_listener is not None
        assert brain.local is False  # the no-WebSocket flag is untouched
        assert brain.events[-1] == (
            "live.state",
            {"on": True, "provider": "local", "fps": 1, "audio_rate": 24000},
        )
        await Session.live_stop(brain)
        assert brain.local_listener is None
        assert brain.local is False
        assert brain.events[-1] == ("live.state", {"on": False, "provider": "local"})

    asyncio.run(run())
