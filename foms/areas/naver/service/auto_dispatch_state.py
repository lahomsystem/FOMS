"""저절로 발송하기를 켰는지, 오늘 이미 돌았는지 읽고 적는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from foms.areas.naver.queries.job_state import saved_state
from foms.core.settings import env_bool, write_setting
from foms.services.feature_flags import is_naver_bulk_dispatch_enabled

#: 마지막으로 저절로 돈 기록을 담는 설정 줄. 다른 작업의 기록과 한 줄에 담으면 한쪽을 고칠 때 다른 쪽이 지워진다.
SETTING_KEY = "naver_auto_dispatch_state"


def read_state(session: Session) -> dict[str, Any]:
    """마지막으로 저절로 돈 기록. 없으면 빈 dict 다."""
    return saved_state(session, SETTING_KEY)


def write_run_state(session: Session, state: dict[str, Any]) -> None:
    """기록을 적는다. 줄이 없으면 만든다. commit 은 부르는 쪽이 한다."""
    write_setting(session, SETTING_KEY, state,
                  description="네이버 발송처리 자동 실행 상태 (NAVER-AUTODISPATCH-01)")


def is_enabled() -> bool:
    """저절로 발송하기가 켜져 있나.

    한꺼번에 발송하기와 저절로 발송하기 스위치가 둘 다 켜져야 한다. 한꺼번에 발송하기를 껐는데 저절로 나가면 안 된다.
    """
    return bool(is_naver_bulk_dispatch_enabled()) and bool(
        env_bool("FOMS_NAVER_AUTO_DISPATCH_ENABLED"))


def already_ran(session: Session, day: str) -> bool:
    """그날 이미 돌았나. 하루에 한 번만 돈다."""
    return str(read_state(session).get("last_run_date") or "") == day
