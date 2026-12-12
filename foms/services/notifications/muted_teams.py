"""알림을 받지 않는 팀 — 사장님 2026-12-12 "그냥 시공팀은 알람을 안 받게 하자".

이 팀 사람에게는 알림 목록 · 숫자 배지 · 휴대폰 푸시 · 화면에 바로 뜨는 알림 창 모두 나가지 않는다.
막는 자리(이 모듈 하나를 부른다):
- 받는 사람 상태 만들기 ``recipients.ensure_user_states``(일반 알림 전부가 지나는 길)
- 휴대폰 푸시 ``push_sender._send_push_impl``(상태를 직접 만드는 길까지 함께 막는다)
- 실시간 알림 방 ``realtime_notifications`` 연결 때 개인 방에 넣지 않는다
- 알림 목록 · 배지 · 다시 띄우기 조회 API 는 빈 값을 준다(예전에 쌓인 것도 안 보이게)
- 긴급 호출 대상 목록에서 뺀다
"""
from __future__ import annotations

from typing import Any, Iterable, Set

NOTIFICATION_MUTED_TEAMS = frozenset({"CONSTRUCTION"})


def team_is_muted(team: Any) -> bool:
    """팀 코드가 알림을 받지 않는 팀인가."""
    return str(team or "").strip().upper() in NOTIFICATION_MUTED_TEAMS


def is_notification_muted(user: Any) -> bool:
    """이 사람이 알림을 받지 않는 팀인가(사용자 없으면 False)."""
    return user is not None and team_is_muted(getattr(user, "team", None))


def muted_user_ids(db: Any, user_ids: Iterable[Any]) -> Set[int]:
    """주어진 사람 가운데 알림을 받지 않는 팀인 사람 id — 한 번의 조회로 센다."""
    from models import User

    ids = {int(uid) for uid in user_ids if uid is not None}
    if not ids:
        return set()
    rows = db.query(User.id, User.team).filter(User.id.in_(ids)).all()  # perf-ok: bounded by recipient ids
    return {int(uid) for uid, team in rows if team_is_muted(team)}


def user_id_is_muted(db: Any, user_id: Any) -> bool:
    """세션 user_id 하나가 알림을 받지 않는 팀인가."""
    if user_id is None:
        return False
    return bool(muted_user_ids(db, [user_id]))
