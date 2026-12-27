"""The ChatGPT plan on Windows: said out loud, never half-working.

Windows has no POSIX ownership bits, so a CLI that a lower-privileged program
could replace cannot be trusted there. Every agent CLI is therefore
unavailable, and the ChatGPT plan (the Codex CLI) must say so instead of
failing later at login or at the first turn. The Settings page never offers
it: its vendor list (clients/windows-app/src-tauri/src/settings.rs) has no
chatgpt entry.
"""

import re
import sys
from pathlib import Path

import pytest

from freefall import accounts
from freefall.providers import chatgpt

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="the ownership check only goes missing on Windows")


@windows_only
def test_the_chatgpt_plan_says_why_it_cannot_run_and_is_offered_nowhere():
    why = chatgpt.ownership_issue()
    assert why and "ownership checks are unavailable" in why
    assert "Choose another provider" in why
    assert chatgpt.find_codex() is None
    codex = next(c for c in accounts.CLIS if c.id == "codex")
    assert accounts.find(codex) is None

def test_the_windows_settings_page_never_offers_the_chatgpt_plan():
    src = Path(__file__).resolve().parents[1] / "clients/windows-app/src-tauri/src/settings.rs"
    vendors = set(re.findall(r'Vendor \{ id: "([^"]+)"', src.read_text(encoding="utf-8")))
    assert vendors, "the vendor table moved or changed shape"
    assert not {"chatgpt", "codex", "openai-plan"} & vendors, vendors
