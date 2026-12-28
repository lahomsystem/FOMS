"""알림을 받지 않는 팀과 그 팀 사람."""

from __future__ import annotations

from typing import Any, Iterable, Set

from models import User

NOTIFICATION_MUTED_TEAMS = frozenset({"CONSTRUCTION"})

#: 알림을 받지 않는 팀이라도 휴대폰 푸시는 보내는 종류 — 시공 배정 · 휴무 신청 결과,
#: 시공비 문의에 회계가 답한 알림(기사님 폰에 답이 왔다고 알려야 한다).
#: 앞 두 종류의 글은 ``installer_notice_text.PUSH_TYPES`` 와 같다(시험이 맞춰 본다). 답 알림 글은 ``push_text`` 가 쓴다.
PUSH_ALLOWED_FOR_MUTED_TYPES = frozenset({
    "INSTALLER_ASSIGNED", "INSTALLER_DAYOFF_DECIDED", "INSTALLER_PAY_INQUIRY_ANSWERED",
    "INSTALL_CHECKLIST_CHANGED",  # 시공 당일에 도면팀이 체크리스트를 고쳤다
})


def team_is_muted(team: Any) -> bool:
    """팀 코드가 알림을 받지 않는 팀인가."""
    return str(team or "").strip().upper() in NOTIFICATION_MUTED_TEAMS


def push_exempt(ntype: Any) -> bool:
    """이 알림 종류는 알림을 받지 않는 팀에게도 상태 · 푸시를 만드는가."""
    return str(ntype or "").strip().upper() in PUSH_ALLOWED_FOR_MUTED_TYPES


def is_notification_muted(user: Any) -> bool:
    """이 사람이 알림을 받지 않는 팀인가(사용자 없으면 False)."""
    return user is not None and team_is_muted(getattr(user, "team", None))


def muted_user_ids(db: Any, user_ids: Iterable[Any]) -> Set[int]:
    """주어진 사람 가운데 알림을 받지 않는 팀인 사람 id — 한 번의 조회로 센다."""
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
