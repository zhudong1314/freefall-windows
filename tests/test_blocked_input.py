"""A window that refuses Windows input (UIPI) must not read as success.

SendInput reports how many records it took; the Windows client turns a short
count into `blocked_input` plus a sentence, and sends the code in the wire's
`error_code`. The brain matches the code, never the sentence, so the detail
can be reworded or translated. The line failed and nothing reached the app,
but the screen looks the same as a click that did nothing, so a model can go
on and claim it worked.
"""

import asyncio

from freefall.act.executor import ExecResult
from freefall.brain.loop import BLOCKED_TWICE

from test_brain import make

# Deliberately not English and not the client's usual wording: the code is
# what the brain reads.
BLOCKED_DETAIL = "窗口（UIPI）拒绝了输入；按下的键已放开"


def _blocks_clicks(brain, detail=BLOCKED_DETAIL, code="blocked_input"):
    run = brain.executor.execute

    async def execute(cmd, frame):
        if cmd.verb == "click":
            res = ExecResult(cmd)
            res.error, res.error_code = detail, code
            return res
        return await run(cmd, frame)

    brain.executor.execute = execute


def _brain(script, step_done, **cfg):
    from freefall.decide.fake import FakeDecider

    brain, provider, backend, _ = make(
        script,
        decider=FakeDecider({"risk": 0, "step_done": step_done}),
        dry_run=False,
        max_turns=2,
        app_response_timeout_s=0.05,
        early_done_threshold=None,
        **cfg,
    )
    # The app's brain (server/dispatch.py) recovers from a failed line instead
    # of stopping: the model goes on, and that is where a claim can follow.
    brain.stops_on_refused_line = False
    _blocks_clicks(brain)
    return brain, provider, backend


CLICK_THEN_DONE = ['click 10 10\ndone "clicked it"\n', 'done "clicked it"\n']


def test_a_blocked_line_tells_the_model_what_windows_did_and_not_to_claim_it():
    brain, provider, backend = _brain(CLICK_THEN_DONE, 0.6)
    asyncio.run(brain.run("click the button"))
    told = provider.calls[1]["messages"][1].content
    assert BLOCKED_DETAIL in told, told[-400:]
    assert "Do not claim it worked" in told
    assert "administrator" in told


def test_the_sentence_alone_does_not_make_a_blocked_line():
    # A client that only sends prose (no code) is not classified: the brain
    # matches the code, so a reworded or translated detail never decides it.
    from freefall.decide.fake import FakeDecider

    brain, provider, backend, _ = make(
        CLICK_THEN_DONE,
        decider=FakeDecider({"risk": 0, "step_done": 0.6}),
        dry_run=False,
        max_turns=2,
        app_response_timeout_s=0.05,
        early_done_threshold=None,
    )
    brain.stops_on_refused_line = False
    _blocks_clicks(brain, detail="input: SendInput was blocked part way (UIPI)", code=None)
    result = asyncio.run(brain.run("click the button"))
    told = "\n".join(c["messages"][1].content for c in provider.calls)
    assert "Do not claim it worked" not in told
    # Unclassified, the done after it passes at the plain threshold.
    assert result.status == "done", result.status


def test_a_done_after_a_blocked_line_needs_a_surer_verdict():
    brain, provider, backend = _brain(CLICK_THEN_DONE, 0.6)
    result = asyncio.run(brain.run("click the button"))
    assert result.status == "unverified", result.status
    assert "< 0.80" in (result.error or ""), result.error


def test_the_same_line_offered_again_stops_the_task_instead_of_retrying():
    brain, provider, backend = _brain(['click 10 10\n', 'click 10 10\ndone "clicked it"\n'], 0.6)
    result = asyncio.run(brain.run("click the button"))
    assert result.status == "stopped", result.status
    assert brain.killswitch.reason == BLOCKED_TWICE


def test_a_confident_verdict_still_ends_a_task_the_block_did_not_break():
    # The click was blocked, but the screen already showed the finished task
    # (the work was done before it): a confident judge ends it as done, as for
    # any done alone (#624).
    brain, provider, backend = _brain(['click 10 10\ndone "submitted"\n', 'done "already submitted"\n'], 0.95)
    result = asyncio.run(brain.run("submit the form"))
    assert result.status == "done"


def test_a_done_with_nothing_new_on_screen_is_counted_with_its_score():
    events = []
    brain, provider, backend = _brain(CLICK_THEN_DONE, 0.6)
    brain.telemetry = type("T", (), {"event": lambda self, t, **kw: events.append((t, kw))})()
    asyncio.run(brain.run("click the button"))
    counted = [kw for t, kw in events if t == "done_nochange"]
    assert counted and counted[0]["score"] == 0.6, events
