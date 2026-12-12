"""`mockup` 사유 — 시안 폴더에서는 html 파일만 시안이다(2026-12-12 사장님 결정 "시안은 html 파일만").

`test_task_card_state.py` 가 500줄 래칫에 닿아 따로 둔다. 카드 도우미는 그 파일의 것을 그대로 쓴다.
"""

from __future__ import annotations

from test_task_card_state import Card, env  # noqa: F401 — env 는 픽스처


def test_mockup_folder_only_html_is_a_mockup(env):  # noqa: F811
    c = Card(env)
    c.edit("docs/design/mockups/README.md")
    c.edit("docs/design/mockups/mockup-shared.css")
    c.edit("docs/design/mockups/_tokens.js")
    assert "mockup" not in c.reasons()
    c.edit("docs/design/mockups/a.html")
    assert "mockup" in c.reasons()
