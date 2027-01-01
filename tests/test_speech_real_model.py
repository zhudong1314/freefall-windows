"""Speech recognition with the real models, no stand-in.

Off unless FREEFALL_STT_E2E=1: whisper:small is a 238 MB download pinned by
revision and SHA-256, which a normal test run should not pay for. The
speech-tests CI job turns this on, so the pipeline that ships has a
machine-checked transcript instead of the fake Whisper server that
test_voice_e2e.py uses for the wire. FREEFALL_STT_E2E_MODEL picks another spec
from local_speech.MODELS; the Chinese fixtures always exercise sensevoice:small.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

from freefall.audio import local_speech, read_wav
from freefall.audio.utterance import clean_transcript, heard_speech, is_stop

FIX = Path(__file__).parent / "fixtures" / "voice"
SPEC = os.environ.get("FREEFALL_STT_E2E_MODEL") or "whisper:small"
ZH_SPEC = "sensevoice:small"
# The app's own folder, which the speech-tests job caches: conftest sends every
# test to a throwaway folder so a developer's model never answers a test.
MODELS = Path.home() / ".freefall" / "models"

pytestmark = pytest.mark.skipif(
    os.environ.get("FREEFALL_STT_E2E") != "1",
    reason="real speech model: set FREEFALL_STT_E2E=1 (the speech-tests CI job does)",
)

# Words a command carries. A quiet room and a cough must not produce any of
# them: whisper:small writes "you" for the silence fixture, which is allowed.
COMMAND_WORDS = ("open", "note", "hello", "stop", "tape", "ouvre", "arr")
# Chinese command words for the same check: quiet or a cough must not invent one.
ZH_COMMAND_WORDS = ("打开", "记事本", "停止", "取消", "停下")


@pytest.fixture(scope="module")
def stt():
    mp = pytest.MonkeyPatch()
    mp.setenv("FREEFALL_MODELS_DIR", str(MODELS))
    try:
        why = local_speech.problem(SPEC)
        if why:
            pytest.fail(f"the local-speech stack cannot run: {why}")
        local_speech.install(SPEC)
        yield local_speech.Model(SPEC)
    finally:
        mp.undo()


@pytest.fixture(scope="module")
def zh_stt():
    mp = pytest.MonkeyPatch()
    mp.setenv("FREEFALL_MODELS_DIR", str(MODELS))
    try:
        why = local_speech.problem(ZH_SPEC)
        if why:
            pytest.fail(f"the Chinese local-speech model cannot run: {why}")
        local_speech.install(ZH_SPEC)
        yield local_speech.Model(ZH_SPEC)
    finally:
        mp.undo()


def heard(stt, name: str, hint: str = "en") -> str:
    pcm, rate = read_wav(FIX / f"{name}.wav")
    return stt.transcribe(pcm, rate, hint)


def test_the_model_is_installed_from_its_pinned_hashes(monkeypatch):
    monkeypatch.setenv("FREEFALL_MODELS_DIR", str(MODELS))
    local_speech.install(SPEC)
    assert local_speech.installed(SPEC), f"{SPEC} did not install"
    folder = local_speech.model_dir(SPEC)
    for saved, (_, size, digest) in local_speech.MODELS[SPEC].files.items():
        path = folder / saved
        assert path.stat().st_size == size, saved
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, saved


def test_clear_english_speech_becomes_text(stt):
    text = heard(stt, "en_open_type")
    assert text.strip(), "the recognizer returned nothing for clear speech"
    said = clean_transcript(text).lower()
    assert "note" in said, text
    assert "hello" in said, text


def test_fast_speech_is_not_lost(stt):
    assert heard(stt, "en_fast").strip()


def test_french_speech_becomes_french_text(stt):
    said = clean_transcript(heard(stt, "fr_open_type", "fr")).lower()
    assert said.strip(), "the recognizer returned nothing for clear French speech"
    assert "note" in said or "ouvre" in said, said


def test_the_stop_word_reaches_the_stop_check(stt):
    assert is_stop(heard(stt, "en_stop"))
    assert is_stop(heard(stt, "fr_stop", "fr"))


def test_a_quiet_room_never_looks_like_a_command(stt):
    pcm, rate = read_wav(FIX / "silence.wav")
    assert not heard_speech(pcm, rate), "the silence fixture is not silent"
    said = clean_transcript(stt.transcribe(pcm, rate, "en")).lower()
    assert not any(word in said for word in COMMAND_WORDS), said


def test_a_cough_never_looks_like_a_command(stt):
    said = clean_transcript(heard(stt, "cough")).lower()
    assert not any(word in said for word in COMMAND_WORDS), said


def test_the_chinese_model_is_installed_from_its_pinned_hashes(monkeypatch):
    monkeypatch.setenv("FREEFALL_MODELS_DIR", str(MODELS))
    local_speech.install(ZH_SPEC)
    assert local_speech.installed(ZH_SPEC), f"{ZH_SPEC} did not install"
    folder = local_speech.model_dir(ZH_SPEC)
    for saved, (_, size, digest) in local_speech.MODELS[ZH_SPEC].files.items():
        path = folder / saved
        assert path.stat().st_size == size, saved
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest, saved


def test_mandarin_speech_becomes_chinese_text(zh_stt):
    for hint in ("zh", ""):
        text = heard(zh_stt, "zh_open_type", hint)
        said = clean_transcript(text)
        assert said.strip(), f"the recognizer returned nothing for clear Mandarin speech (hint {hint!r})"
        assert "记事本" in said or "打开" in said, (hint, said)


def test_the_chinese_stop_word_reaches_the_stop_check(zh_stt):
    assert is_stop(heard(zh_stt, "zh_stop", "zh"))


def test_a_chinese_quiet_room_and_cough_never_look_like_a_command(zh_stt):
    pcm, rate = read_wav(FIX / "silence.wav")
    assert not heard_speech(pcm, rate), "the silence fixture is not silent"
    quiet = clean_transcript(zh_stt.transcribe(pcm, rate, "zh"))
    assert not any(word in quiet for word in ZH_COMMAND_WORDS), quiet
    cough = clean_transcript(heard(zh_stt, "cough", "zh"))
    assert not any(word in cough for word in ZH_COMMAND_WORDS), cough
