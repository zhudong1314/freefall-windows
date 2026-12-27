"""A window that refuses Windows input (UIPI) must not read as success.

SendInput reports how many records it took; the Windows client turns a short
count into "input: SendInput was blocked part way (UIPI or a secure desktop)".
The line failed and nothing reached the app, but the screen looks the same as
a click that did nothing, so a model can go on and claim it worked. These
tests pin what the model is told and what a done after it may end as.
"""

import asyncio

from freefall.act.executor import ExecResult

from test_brain import make

BLOCKED = "input: SendInput was blocked part way (UIPI or a secure desktop); held keys released"


def _blocks_clicks(brain):
    run = brain.executor.execute

    async def execute(cmd, frame):
        if cmd.verb == "click":
            res = ExecResult(cmd)
            res.error = BLOCKED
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


def test_a_blocked_line_tells_the_model_what_windows_did_and_not_to_claim_it():
    brain, provider, backend = _brain(['click 10 10\ndone "clicked it"\n', 'done "clicked it"\n'], 0.6)
    asyncio.run(brain.run("click the button"))
    told = provider.calls[1]["messages"][1].content
    assert BLOCKED in told, told[-400:]
    assert "Do not claim it worked" in told
    assert "administrator" in told


def test_a_done_after_a_blocked_line_needs_a_surer_verdict():
    brain, provider, backend = _brain(['click 10 10\ndone "clicked it"\n', 'done "clicked it"\n'], 0.6)
    result = asyncio.run(brain.run("click the button"))
    assert result.status == "unverified", result.status
    assert "< 0.80" in (result.error or ""), result.error


def test_a_confident_verdict_still_ends_a_task_the_block_did_not_break():
    # The click was blocked, but the screen already showed the finished task
    # (the work was done before it): a confident judge ends it as done, as for
    # any done alone (#624).
    brain, provider, backend = _brain(['click 10 10\ndone "submitted"\n', 'done "already submitted"\n'], 0.95)
    result = asyncio.run(brain.run("submit the form"))
    assert result.status == "done"
