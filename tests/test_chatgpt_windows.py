"""The ChatGPT plan on Windows: its trust check is the file's Windows ACL.

W3-I first refused every agent CLI on Windows for lacking POSIX ownership
bits. Upstream 0.6.0 (public #282) added the real Windows check instead
(providers/winacl.py: the file's security descriptor), so a Codex CLI owned
by this account and not writable by others is trusted like on POSIX. The
ChatGPT plan only says why it cannot run when the account identity itself
cannot be read. The Windows Settings page still never offers it: its vendor
list (clients/windows-app/src-tauri/src/settings.rs) has no chatgpt entry.
"""

import re
import sys
from pathlib import Path

import pytest

from freefall.providers import chatgpt, winacl

windows_only = pytest.mark.skipif(sys.platform != "win32", reason="the Windows ownership check only exists on Windows")


@windows_only
def test_the_chatgpt_plan_uses_the_windows_ownership_check_and_says_so_when_it_cannot():
    if winacl.current_user() is None:
        why = chatgpt.ownership_issue()
        assert why and "could not read this Windows account's identity" in why
        assert "Choose another provider" in why
    else:
        assert chatgpt.ownership_issue() is None


def test_the_windows_settings_page_never_offers_the_chatgpt_plan():
    src = Path(__file__).resolve().parents[1] / "clients/windows-app/src-tauri/src/settings.rs"
    vendors = set(re.findall(r'Vendor \{ id: "([^"]+)"', src.read_text(encoding="utf-8")))
    assert vendors, "the vendor table moved or changed shape"
    assert not {"chatgpt", "codex", "openai-plan"} & vendors, vendors
