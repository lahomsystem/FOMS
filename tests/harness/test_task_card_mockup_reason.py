"""`mockup` 사유 — 시안 폴더의 안내 글은 시안이 아니다(2026-12-12 실사용 헛잡음).

`test_task_card_state.py` 가 500줄 래칫에 닿아 따로 둔다. 카드 도우미는 그 파일의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_task_card_state import Card, env  # noqa: F401 — env 는 픽스처


def test_mockup_folder_readme_is_not_a_mockup(env):  # noqa: F811
    c = Card(env)
    c.edit("docs/design/mockups/README.md")
    assert "mockup" not in c.reasons()
    c.edit("docs/design/mockups/mockup-shared.css")
    assert "mockup" in c.reasons()
