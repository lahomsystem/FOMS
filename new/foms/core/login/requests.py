"""로그인하지 못한 사람이 보내는 요청: 가입 신청과 비밀번호 재설정.

가입을 거절하면 계정 줄을 지운다. 다시 신청할 수 있어야 해서 '거절' 상태를 따로 두지 않는다.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from foms.core.time_kst import now_utc_naive
from foms.services.notifications.recipients import fan_out_new_notification
from models import Notification, PasswordResetRequest, User

#: ``users.approval_status`` 칸의 값. 승인을 기다리는 동안에는 로그인할 수 없다.
APPROVAL_ACTIVE: str = "ACTIVE"
APPROVAL_PENDING: str = "PENDING"

#: ``password_reset_requests.status`` 칸의 값.
RESET_PENDING: str = "PENDING"
RESET_DONE: str = "DONE"
RESET_DISMISSED: str = "DISMISSED"

#: 관리자에게 가는 알림의 종류.
NOTIF_ACCOUNT_SIGNUP: str = "ACCOUNT_SIGNUP"
NOTIF_ACCOUNT_RESET_REQUEST: str = "ACCOUNT_RESET_REQUEST"


def notify_admins_account_event(
    db: Session, *, notification_type: str, title: str, message: str
) -> int:
    """켜져 있는 관리자 모두에게 알리고 받은 사람 수를 답한다. 커밋은 부르는 쪽이 한다.

    알림은 '관리자' 앞으로 한 줄만 만들고, 사람마다 읽었는지는 따로 적는다. 받을 관리자가 없으면 알림도 만들지 않는다.
    """
    if db.query(User.id).filter(User.role == "ADMIN", User.is_active.is_(True)).first() is None:
        return 0

    notif = Notification(
        notification_type=notification_type,
        target_type="ROLE",
        target_role="ADMIN",
        title=title,
        message=message,
    )
    db.add(notif)
    db.flush()
    return len(fan_out_new_notification(db, notif, actor_user_id=None))


def _waiting_reset(db: Session, user: User) -> PasswordResetRequest | None:
    return (
        db.query(PasswordResetRequest)
        .filter(PasswordResetRequest.user_id == user.id, PasswordResetRequest.status == RESET_PENDING)
        .first()
    )


def submit_password_reset_request(
    db: Session, username_submitted: str, request_ip: str | None = None
) -> tuple[PasswordResetRequest, bool]:
    """비밀번호를 다시 정해 달라는 요청을 받는다. ``(요청, 새로 받았는지)`` 를 답한다. 커밋하지 않는다.

    그런 계정이 없어도 똑같이 받는다. 답이 다르면 어떤 아이디가 있는지 밖에서 알아낼 수 있다.
    이미 기다리는 요청이 있으면 그것을 답하고 관리자에게 다시 알리지 않는다.
    """
    username = (username_submitted or "").strip()[:64]
    matched = db.query(User).filter(User.username == username).first()
    waiting = _waiting_reset(db, matched) if matched is not None else None
    if waiting is not None:
        return waiting, False

    row = PasswordResetRequest(
        username_submitted=username,
        user_id=matched.id if matched is not None else None,
        status=RESET_PENDING,
        created_at=now_utc_naive(),
        request_ip=request_ip,
    )
    db.add(row)
    db.flush()

    who = "일치하는 계정 없음(입력 원문만 기록)"
    if matched is not None:
        who = f"사용자 매칭: {matched.name}({matched.username})"
    notify_admins_account_event(
        db,
        notification_type=NOTIF_ACCOUNT_RESET_REQUEST,
        title="비밀번호 재설정 요청",
        message=f"'{username}' 재설정 요청 접수 — {who}. 사용자 관리에서 처리하세요.",
    )
    return row, True
