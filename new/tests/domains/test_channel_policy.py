from __future__ import annotations

from tests.support.channel_push_paths import policy as channel_policy


def test_apply_attachment_policy_caps_to_twenty_items() -> None:
    files = [{"id": index} for index in range(25)]

    capped = channel_policy.apply_attachment_policy(files)

    assert capped == files[:20]
    assert len(capped) == channel_policy.MAX_MANUAL_ATTACHMENTS == 20
