"""저절로 발송하기를 켰는지, 오늘 이미 돌았는지 읽고 적는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.services.feature_flags import env_bool, is_naver_bulk_dispatch_enabled
from models import SystemSetting

#: 마지막 자동 실행 기록을 담는 ``SystemSetting`` 키. 수집 워터마크·백필 상태와 **다른**
#: 행이다 — 한 행을 여럿이 쓰면 한쪽 갱신이 다른 쪽 기록을 지운다.
SETTING_KEY = "naver_auto_dispatch_state"


def read_state(session: Session) -> dict[str, Any]:
    """저장된 자동 실행 상태(없으면 빈 dict).

    Args:
        session: DB 세션.

    Returns:
        상태 dict.
    """
    row = session.get(SystemSetting, SETTING_KEY)
    value = row.setting_value if row is not None else None
    return dict(value) if isinstance(value, dict) else {}


def _write_state(session: Session, state: dict[str, Any]) -> None:
    """상태 행을 만들거나 갱신한다(커밋은 호출자)."""
    row = session.get(SystemSetting, SETTING_KEY)
    if row is None:
        session.add(SystemSetting(
            setting_key=SETTING_KEY, setting_value=state,
            description="네이버 발송처리 자동 실행 상태 (NAVER-AUTODISPATCH-01)",
        ))
    else:
        row.setting_value = state
        row.version = int(row.version or 1) + 1
    session.flush()


def is_enabled() -> bool:
    """자동 실행이 켜져 있나.

    두 손잡이를 **모두** 본다: 기능 자체의 킬스위치(일괄 발송처리)와 자동 실행 스위치.
    자동만 켜고 기능을 끄면 "껐는데 나갔다"가 되고, 그 반대는 수동만 남는다(의도된 상태).

    Returns:
        둘 다 켜져 있으면 True.
    """

    return bool(is_naver_bulk_dispatch_enabled()) and bool(
        env_bool("FOMS_NAVER_AUTO_DISPATCH_ENABLED"))


def _already_ran(session: Session, day: str) -> bool:
    """오늘 이미 돌았나(하루 1회 계약)."""
    return str(read_state(session).get("last_run_date") or "") == day
