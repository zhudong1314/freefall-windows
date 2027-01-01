"""W3-D stage 1: no keys go out when the app the task works in is not in front.

Windows sends keys to whatever window is in front. Within one line the client
already stops at the first window it did not expect (keys::TypingWatch), but
between lines a task can type into a window it never meant to: another app
came forward on its own, or the user switched. Two answers, both here:

* nobody touched the keyboard: the line is refused (nothing is sent), the
  model is told to bring the app back, and a later `done` needs a surer
  verdict, since the screen shows nothing from a line that never ran;
* the user took over: the task stops and says so, instead of typing the
  moment focus comes back.

Upstream 0.6.0 now ships the concrete client comparison itself for Drive
(`SessionBrain.keys_elsewhere`, `tests/test_drive_keys_front.py`): it waits
for a fresh front-app report, refuses the line as a stale target and keeps
Background unchanged, because Background posts keys to the target's process.
The hook these tests drive (`Brain.off_target`) stays as the seam for the
other platforms; SessionBrain does not add a second, blunter comparison.
"""

import asyncio

from freefall.brain.loop import OFF_TARGET_HINT, TARGET_NOT_IN_FRONT, USER_TOOK_OVER
from freefall.server.dispatch import SessionBrain

from test_brain import make


def _keyboard_brain(script, step_done, off_target):
    from freefall.decide.fake import FakeDecider

    brain, provider, backend, _ = make(
        script,
        decider=FakeDecider({"risk": 0, "step_done": step_done}),
        dry_run=False,
        max_turns=2,
        app_response_timeout_s=0.05,
        early_done_threshold=None,
    )
    brain.stops_on_refused_line = False
    brain.off_target = off_target
    return brain, provider, backend


AWAY = lambda cmd: TARGET_NOT_IN_FRONT if cmd.verb in ("type", "press") else None  # noqa: E731

TYPE_AND_DONE = ['type "hello"\ndone "typed it"\n', 'done "typed it"\n']


def test_the_target_in_front_types_as_before():
    # T1: the check passes, so the line runs: it is not a blanket refusal.
    brain, provider, backend = _keyboard_brain(['type "hello"\n', "done\n"], 0.9, lambda cmd: None)
    result = asyncio.run(brain.run("type hello"))
    assert any("hello" in str(e) for e in backend.posted), backend.posted
    assert result.status in ("done", "unverified")


def test_the_target_away_refuses_the_line_and_tells_the_model():
    # T2: nothing is typed, the model hears why on the next turn.
    brain, provider, backend = _keyboard_brain(TYPE_AND_DONE, 0.6, AWAY)
    asyncio.run(brain.run("type hello"))
    assert backend.posted == [], backend.posted
    told = provider.calls[1]["messages"][1].content
    assert OFF_TARGET_HINT.split(":")[0] in told
    assert "not in front" in told


def test_a_done_after_the_refusal_needs_a_surer_verdict():
    # T4: the refusal left the screen unchanged, so a 0.6 verdict cannot
    # close the task (the same bar as a done with nothing new on screen).
    brain, provider, backend = _keyboard_brain(TYPE_AND_DONE, 0.6, AWAY)
    result = asyncio.run(brain.run("type hello"))
    assert result.status == "unverified", result.status
    assert "< 0.80" in (result.error or ""), result.error


def test_a_user_takeover_while_the_app_is_away_stops_the_task():
    # T3: the user is at the keyboard: never fight them for focus. The
    # takeover is what the monitor does mid-task (Brain.interrupt), before
    # the next line is checked.
    def taken_over(cmd):
        if cmd.verb in ("type", "press"):
            brain.interrupt("user input")
            return TARGET_NOT_IN_FRONT
        return None

    brain, provider, backend = _keyboard_brain(['type "hello"\n', "done\n"], 0.6, taken_over)
    result = asyncio.run(brain.run("type hello"))
    assert result.status == "stopped", result.status
    assert brain.killswitch.reason == USER_TOOK_OVER
    assert backend.posted == [], backend.posted


def _session_brain(target, front):
    brain = SessionBrain.__new__(SessionBrain)
    s = type("S", (), {})()
    s.target_app = target
    s.state = {} if front is None else {"frontmost_app": front}
    brain.executor = type("E", (), {"s": s})()
    return brain


def test_the_app_brain_leaves_the_key_front_check_to_the_drive_guard():
    # Upstream 0.6.0's keys_elsewhere refuses Drive keys when a fresh report
    # names another app in front (tests/test_drive_keys_front.py); Background
    # posts keys to the target's process, so a different frontmost app is not
    # a refusal there. SessionBrain keeps the base hook (None): no second,
    # blunter check of its own.
    cmd = type("C", (), {"verb": "type"})()
    assert _session_brain("FixtureApp", "FixtureApp").off_target(cmd) is None
    assert _session_brain("FixtureApp", "Slack").off_target(cmd) is None
    assert _session_brain(None, "Slack").off_target(cmd) is None
    assert _session_brain("FixtureApp", None).off_target(cmd) is None
