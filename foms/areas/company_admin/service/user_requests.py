"""관리자가 가입 신청과 비밀번호 재설정 요청을 처리하고, 쓰지 않는 계정을 끈다."""

from __future__ import annotations

import logging

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, scoped_session
from werkzeug.datastructures import MultiDict

from foms.areas.company_admin.queries.users import count_admins, find_reset_request, find_user
from foms.areas.company_admin.service.outcome import Notice, Outcome, Refusal
from foms.areas.company_admin.service.user_audit import describe_change, snapshot
from foms.areas.company_admin.service.user_form import WorkFields, read_pen_flags, read_work_fields
from foms.areas.company_admin.service.user_removal import (
    UserDeletionBlockedError,
    deactivate_user_preserving_audit,
    detach_user_references_for_deactivate,
    detach_user_references_for_delete,
)
from foms.core.auth import log_access
from foms.core.clock import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.security.account_requests import (
    APPROVAL_ACTIVE,
    APPROVAL_PENDING,
    RESET_DISMISSED,
    RESET_DONE,
    RESET_PENDING,
)
from foms.web.auth import ROLES, TEAMS
from models import PasswordResetRequest, User

__all__ = ["approve_signup", "close_reset_request", "deactivate_user", "reject_signup"]

#: Flask 앱이 쓰는 기록 이름. 서버 기록을 찾는 사람이 예전과 같은 이름으로 찾게 한다.
logger = logging.getLogger("app")

_RESET_STATUS = {"done": RESET_DONE, "dismiss": RESET_DISMISSED}


def deactivate_user(db: Session | scoped_session, user_id: int, admin_id: int | None) -> Outcome:
    """계정을 끄고 아이디를 알아볼 수 없게 바꾼다. 누가 무엇을 했는지가 사라지지 않도록 줄은 지우지 않는다."""
    if user_id == admin_id:
        return _error("자신의 계정은 삭제할 수 없습니다.")
    user = find_user(db, user_id)
    if not user:
        return _error("사용자를 찾을 수 없습니다.")
    if user.role == "ADMIN" and count_admins(db) == 1:
        return _error("마지막 관리자는 삭제할 수 없습니다.")
    try:
        _deactivate(db, user, admin_id)
    except IntegrityError:
        db.rollback()
        logger.exception("User deactivation blocked by remaining references: user_id=%s", user_id)
        return _error("사용자 삭제에 실패했습니다. 아직 정리되지 않은 참조 데이터가 있습니다.")
    except Exception:
        db.rollback()
        logger.exception("Unexpected user deactivation failure: user_id=%s", user_id)
        return _error("사용자 삭제 중 오류가 발생했습니다.")
    return _done("사용자를 비활성화(탈퇴) 처리했습니다. 감사 기록은 보존됩니다.")


def _deactivate(db: Session | scoped_session, user: User, admin_id: int | None) -> None:
    user_id = user.id
    cleanup = detach_user_references_for_deactivate(db, user_id)
    done = deactivate_user_preserving_audit(user)
    db.commit()
    logger.info("Deactivated user_id=%s cleanup=%s", user_id, cleanup)
    log_access(
        f"사용자 #{user_id} 비활성화(탈퇴 처리): {done['username_before']}",
        admin_id,
        action="USER_DEACTIVATE",
        target_type="user",
        target_id=user_id,
        detail={
            "username_before": done["username_before"],
            "username_after": done["username_after"],
            "was_active": done["was_active"],
            "cleanup": cleanup,
        },
    )


def approve_signup(
    db: Session | scoped_session, user_id: int, form: MultiDict[str, str], admin_id: int | None
) -> Outcome:
    """가입 신청에 역할과 팀을 정해 주고 계정을 쓸 수 있게 한다."""
    try:
        user = _waiting_user(db, user_id)
        role, team = _asked_role(form), _asked_team(form)
        work = read_work_fields(form, team)
    except Refusal as refusal:
        return _error(str(refusal))
    try:
        _approve(db, user, form, role, team, work, admin_id)
        return _done(f"{user.name}({user.username}) 님의 가입을 승인했습니다.")
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 신청이 대기로 남았다고 알린다.
        db.rollback()
        log_handled_exception("auth approve_user commit")
        return _error("가입 승인 처리 중 오류가 발생했습니다.")


def _approve(
    db: Session | scoped_session,
    user: User,
    form: MultiDict[str, str],
    role: str,
    team: str | None,
    work: WorkFields,
    admin_id: int | None,
) -> None:
    user_id, username, before = user.id, user.username, snapshot(user)
    user.role = role
    user.team = team
    user.production_parts, user.production_part = work.parts, work.first_part
    user.production_lead = work.is_lead
    user.as_installer = work.is_as_installer
    user.production_pen_write, user.production_pen_first = read_pen_flags(form, team, role, user)
    user.approval_status = APPROVAL_ACTIVE
    change = describe_change(before, snapshot(user))
    db.commit()
    log_access(
        f"가입 승인: {username} ({', '.join([f'ID: {user_id}', *change.words])})",
        admin_id,
        action="USER_APPROVE",
        target_type="user",
        target_id=user_id,
        detail={"username": username, "changes": change.values},
    )


def _waiting_user(db: Session | scoped_session, user_id: int) -> User:
    user = find_user(db, user_id)
    if not user or (user.approval_status or APPROVAL_ACTIVE) != APPROVAL_PENDING:
        raise Refusal("승인 대기 상태의 사용자가 아닙니다.")
    return user


def _asked_role(form: MultiDict[str, str]) -> str:
    role = form.get("role") or "VIEWER"
    if role not in ROLES:
        raise Refusal("유효하지 않은 역할입니다.")
    return role


def _asked_team(form: MultiDict[str, str]) -> str | None:
    team = form.get("team") or None
    if team is not None and team not in TEAMS:
        raise Refusal("유효하지 않은 팀입니다.")
    return team


def reject_signup(db: Session | scoped_session, user_id: int, admin_id: int | None) -> Outcome:
    """가입 신청을 거절하고 줄을 지운다. 같은 아이디로 다시 신청할 수 있다. 사용자 줄을 지우는 곳은 여기뿐이다."""
    try:
        user = _waiting_user(db, user_id)
    except Refusal as refusal:
        return _error(str(refusal))
    username = user.username
    try:
        detach_user_references_for_delete(db, user_id)
        db.delete(user)
        db.commit()
        log_access(f"가입 거절(삭제): {username} (ID: {user_id})", admin_id)
    except UserDeletionBlockedError as blocked:
        db.rollback()
        logger.warning(
            "Signup rejection blocked by audit references: user_id=%s reason=%s", user_id, blocked
        )
        return _error(str(blocked))
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 신청이 대기로 남았다고 알린다.
        db.rollback()
        log_handled_exception("auth reject_user commit")
        return _error("가입 거절 처리 중 오류가 발생했습니다.")
    return _done(f"{username} 님의 가입 신청을 거절했습니다.")


def close_reset_request(
    db: Session | scoped_session, request_id: int, action: str | None, admin_id: int | None
) -> Outcome:
    """비밀번호 재설정 요청을 처리한 것으로 적는다. 비밀번호는 사용자 수정 화면에서 바꾼다.

    Args:
        action: ``done`` 은 처리함, ``dismiss`` 는 무시함이다.
    """
    if action not in _RESET_STATUS:
        return _error("유효하지 않은 처리 유형입니다.")
    row = find_reset_request(db, request_id)
    if not row or row.status != RESET_PENDING:
        return _error("대기 중인 재설정 요청이 아닙니다.")
    try:
        _close(db, row, _RESET_STATUS[action], admin_id)
    except Exception:  # noqa: BLE001 — 어떤 오류든 되돌리고, 요청이 대기로 남았다고 알린다.
        db.rollback()
        log_handled_exception("auth handle_reset_request commit")
        return _error("재설정 요청 처리 중 오류가 발생했습니다.")
    return _done("재설정 요청을 처리했습니다.")


def _close(
    db: Session | scoped_session, row: PasswordResetRequest, status: str, admin_id: int | None
) -> None:
    request_id, submitted, before = row.id, row.username_submitted, row.status
    row.status = status
    row.handled_by_user_id = admin_id
    row.handled_at = now_utc_naive()
    db.commit()
    log_access(
        f"재설정 요청 #{request_id} 처리: status {before}→{status}, 입력 '{submitted}'",
        admin_id,
        action="RESET_REQUEST_HANDLE",
        target_type="password_reset_request",
        target_id=request_id,
        detail={"changes": {"status": {"from": before, "to": status}}},
    )


def _done(message: str) -> Outcome:
    return Outcome((Notice(message, "success"),), is_saved=True)


def _error(message: str) -> Outcome:
    return Outcome((Notice(message, "error"),))
