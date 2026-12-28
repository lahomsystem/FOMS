"""옛 화면과 새 화면에서 화면마다 싣는 모양 · 스크립트 줄을 빼고 견줄 글을 만든다."""

from __future__ import annotations

import re

from tests.support.area_paths import ROOT

#: 새 화면이 따로 싣는 파일.
NEW_FILES = (
    "dist/account-login.css",
    "dist/account-register.css",
    "dist/account-password-reset.css",
    "dist/account-profile.css",
    "dist/account-profile.js",
)
PAGES = ("login", "register", "password_reset_request", "profile")
_STYLE = r"<style>.*?</style>"
_SCRIPT = r"\{% block scripts %\}\s*(<script>.*?</script>)"
_NEW_LINE = re.compile(
    r'<link rel="stylesheet" href="[^"]*dist/account-[a-z-]+\.css[^"]*">'
    r'|<script defer src="[^"]*dist/account-profile\.js[^"]*"></script>'
)

#: 내 정보의 저장 단추. 검사 파일이 실린 뒤에야 보내는 단추가 된다(`tests/frontend/account/profile.test.ts`).
_SAVE = ('type="button" class="btn btn-primary" data-profile-save', 'type="submit" class="btn btn-primary"')


def old_parts(page: str, pattern: str) -> list[str]:
    """옛 화면 파일에서 pattern 에 걸리는 덩이들."""
    text = (ROOT / f"templates/auth/{page}.html").read_text(encoding="utf-8")
    return re.findall(pattern, text, re.S)


_OLD_BLOCKS = [block for page in PAGES for pattern in (_STYLE, _SCRIPT) for block in old_parts(page, pattern)]


def screen_lines(html: str) -> list[str]:
    """화면마다 싣는 줄과 빈 줄을 뺀 나머지 줄."""
    for block in _OLD_BLOCKS:
        html = html.replace(block, "")
    return [line.strip() for line in _NEW_LINE.sub("", html).replace(*_SAVE).splitlines() if line.strip()]
