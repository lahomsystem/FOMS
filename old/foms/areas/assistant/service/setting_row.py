"""상담 AI 와 AI 직원이 제 기록 한 줄을 잠그고 고쳐 쓸 때 부르는 문.

밤 배우기 횟수나 오늘 쓴 돈처럼 뒷일이 남기는 기록은 설정 표에 한 줄씩 있다. 서버 둘이 겹쳐 돌아도 줄이 하나만
생기도록, 없으면 빈 값으로 먼저 만들어 커밋한 뒤에 잠근다.
"""

from __future__ import annotations

from typing import Any

from foms.core.settings import (
    SavedSetting,
    SettingConflictError,
    locked_setting,
    saved_setting,
    write_setting,
)

__all__ = ["dict_value", "made_and_locked"]


def made_and_locked(session: Any, key: str, description: str, *, empty: Any = None) -> SavedSetting:
    """기록 줄을 잠그고 읽는다. 없으면 먼저 만들어 커밋한다.

    같은 때 다른 쪽이 먼저 만들었으면 그 줄을 읽는다. 잠금은 부르는 쪽이 커밋하거나 되돌릴 때 풀린다.

    Args:
        session: DB 세션.
        key: 설정 표의 이름.
        description: 줄을 만들 때 함께 적을 설명.
        empty: 줄을 만들 때 넣을 값. 안 적으면 빈 dict 다.
    """
    if saved_setting(session, key).version == 0:
        try:
            write_setting(session, key, {} if empty is None else empty, expected_version=0, description=description)
            session.commit()
        except SettingConflictError:
            session.rollback()
    return locked_setting(session, key)


def dict_value(saved: SavedSetting) -> dict[str, Any]:
    """저장된 값이 dict 면 그 값, 아니면 빈 dict."""
    return saved.value if isinstance(saved.value, dict) else {}
