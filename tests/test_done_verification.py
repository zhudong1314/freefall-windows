"""done must be re-checked before the brain reports it.

The defect this pins: the model wrote done after working in a window that was
not the task's, and the task ended as a success. Three guards answer the same
question, and each has a test here: the app opened must be in front, the last
action must have changed the screen, and the frame the pixel judge sees must be
the one from after that action.

test_issue86_background_done.py covers the first guard for the open path; the
tests here keep all three in one place so a change to any of them is caught
against the defect rather than only against a helper.
"""

import asyncio

import pytest

from freefall.decide.fake import FakeDecider
from freefall.types import Frame

from test_brain import DISPLAY, make


class FrameRecorder(FakeDecider):
    """FakeDecider that keeps the frames each step_done question was shown."""

    def __init__(self, answers):
        super().__init__(answers)
        self.judged: list[list[Frame]] = []

    async def decide(self, questions, **kwargs):
        if any(q.name == "step_done" for q in questions):
            self.judged.append(list(kwargs.get("images") or ()))
        return await super().decide(questions, **kwargs)


def _screen_moves_after_each_action(brain):
    """A new, changed frame after each action, as a client posts it."""

    run = brain.executor.execute

    async def execute(cmd, frame):
        res = await run(cmd, frame)
        brain.ring.push(Frame(b"\xff\xd8moved" + bytes([brain.ring.seq]), 1280, 831, frame.t, display=DISPLAY))
        return res

    brain.executor.execute = execute


def test_a_done_from_another_app_is_never_reported_as_done():
    scripts = ['open "Google Chrome"\ndone "Opened Google Chrome."\n', 'done "Opened Google Chrome."\n']
    decider = FrameRecorder({"risk": 0, "step_done": 0.95})  # the pixel judge alone would pass it
    brain, provider, backend, _ = make(
        scripts, decider=decider, max_turns=2, app_response_timeout_s=0.05, early_done_threshold=None
    )
    brain.cfg.dry_run = False
    brain.frontmost_app = lambda: "Safari"
    result = asyncio.run(brain.run("open Google Chrome"))
    assert result.status == "unverified", result.status
    assert result.verified_p == 0.0
    told = provider.calls[1]["messages"][1].content
    assert '"Google Chrome" is not in front (the frontmost app is "Safari")' in told


def test_a_second_done_with_nothing_changed_ends_the_task_as_not_done():
    # The first refusal (which changed nothing on screen) invites a bare
    # done (#624); a second done with the screen still unchanged ends the
    # task as no_effect in 0.6.0 whatever a step_done verdict would say.
    scripts = ['click 10 10\ndone "clicked it"\n', 'done "clicked it"\n']
    decider = FrameRecorder({"risk": 0, "step_done": 0.6})
    brain, provider, backend, _ = make(
        scripts, decider=decider, max_turns=2, app_response_timeout_s=0.05, early_done_threshold=None
    )
    brain.cfg.dry_run = False
    result = asyncio.run(brain.run("click it"))
    assert result.status == "no_effect", result.status
    assert "changed nothing on screen" in provider.calls[1]["messages"][1].content
    assert "the task was not done" in (result.error or ""), result.error


def test_a_second_done_without_a_change_is_not_saved_by_a_confident_verdict():
    # 0.6.0's no_effect rule is stricter than the W3-B higher bar: even a
    # step_done score above it does not save a second done with no change.
    scripts = ['click 10 10\ndone "submitted"\n', 'done "already submitted"\n']
    decider = FrameRecorder({"risk": 0, "step_done": 0.95})
    brain, provider, backend, _ = make(
        scripts, decider=decider, max_turns=2, app_response_timeout_s=0.05, early_done_threshold=None
    )
    brain.cfg.dry_run = False
    result = asyncio.run(brain.run("submit the form"))
    assert result.status == "no_effect", result.status
    assert "changed nothing on screen" in (result.error or ""), result.error


def test_a_done_the_pixel_judge_rejects_is_not_reported_as_done():
    brain, provider, backend, _ = make(['done "searched"\n'], decider=FakeDecider({"risk": 0, "step_done": 0.0}))
    result = asyncio.run(brain.run("search for the price"))
    assert result.status == "unverified"
    assert result.verified_p == 0.0


def test_the_done_check_judges_the_frame_from_after_the_action():
    scripts = ['click 10 10\ndone "selected the row"\n']
    decider = FrameRecorder({"risk": 0, "step_done": 0.9})
    brain, provider, backend, _ = make(
        scripts, decider=decider, max_turns=2, app_response_timeout_s=0.05, early_done_threshold=None
    )
    brain.cfg.dry_run = False
    start = brain.ring.newest().jpeg
    _screen_moves_after_each_action(brain)
    result = asyncio.run(brain.run("select the row"))
    assert result.status == "done"
    assert decider.judged, "step_done was never asked"
    for images in decider.judged:
        assert images and images[0].jpeg != start, "the judge saw the frame from before the click"


def test_a_done_with_the_screen_moved_and_the_judge_agreeing_is_done():
    scripts = ['click 10 10\ndone "selected the row"\n']
    decider = FrameRecorder({"risk": 0, "step_done": 0.9})
    brain, provider, backend, _ = make(
        scripts, decider=decider, max_turns=2, app_response_timeout_s=0.05, early_done_threshold=None
    )
    brain.cfg.dry_run = False
    _screen_moves_after_each_action(brain)
    result = asyncio.run(brain.run("select the row"))
    assert result.status == "done" and result.verified_p == pytest.approx(0.9)
