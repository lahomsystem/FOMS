"""저장할 때 판 번호를 꼭 보내게 할지 정하는 설정."""

from __future__ import annotations

from flask import current_app

# 기본은 끔이다. 화면이 판 번호를 다 보내기 전에 켜면 저장이 한꺼번에 428 로 막힌다.
IF_MATCH_ENFORCED_CONFIG = "REV_IF_MATCH_ENFORCED"


def if_match_enforced() -> bool:
    """판 번호 없이 온 저장을 428 로 막을지. 앱 밖(뒷일 · 명령 줄)에서 부르면 막지 않는다."""
    try:
        return bool(current_app.config.get(IF_MATCH_ENFORCED_CONFIG, False))
    except RuntimeError:
        return False
