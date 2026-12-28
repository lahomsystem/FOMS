"""설치 시공비 — 확인 끝 · 마감 · 마감 풀기 · 돈 드림(설계서 §5.3, 3-A).

- ``PUT /checks`` ``{month, worker_key, checked, fingerprint}`` → ``{month, worker_key, worker, checked, fingerprint,
  checked_at, statement_id}``. 지문이 다르면 409 이고 ``data.fingerprint`` 에 지금 지문을 준다.
- ``GET /closings/preview?month=`` → ``{month, closed, closing, summary, people}`` (읽기만).
- ``POST /closings`` ``{month}`` → ``{month, people, total, pay, settings_version, notices}``. 막히면 409 ·
  ``data.closing`` 에 막힌 까닭.
- ``POST /closings/<month>/reopen`` ``{reason}`` → ``{month, people, total, pay, reason}``. **관리자만**(회계 403).
- ``POST /day-closings`` ``{day, force}`` → ``{day, people, lines, total}`` · ``POST /day-closings/<day>/reopen`` → ``{day, people}``.
  체크가 남았는데 ``force`` 가 아니면 409 · ``data.day_close`` 에 까닭(:mod:`foms.services.installer_pay.day_closing`).
- ``POST /statements/<id>/paid`` → ``{statement_id, month, worker, worker_key, status, paid, paid_at, paid_by_user_id,
  pay}`` (회계 · 관리자).
- ``POST /statements/<id>/paid/undo`` ``{reason}`` → 위와 같은 꼴. **관리자만**.

잠금 · 마감 확인 · 판정은 :mod:`foms.services.installer_pay.closing` 이 한다. 여기서는 권한 · 커밋 · 감사 기록만 맡는다.
"""
from __future__ import annotations

import logging
from typing import Any, Callable

from flask import request
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.installer_pay import live_cache
from foms.services.installer_pay.closing import (
    ClosingError,
    close_month,
    closing_preview,
    mark_paid,
    reopen_month,
    set_check,
    undo_paid,
)
from foms.services.installer_pay.day_closing import close_day, reopen_day
from models import SecurityLog

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."
_BUSY = "그사이 다른 사람이 같은 일을 했습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ADMIN_ONLY = "관리자만 할 수 있습니다."


def _body() -> dict:
    body = request.get_json(silent=True)
    return body if isinstance(body, dict) else {}


def _is_admin(user: Any) -> bool:
    return str(getattr(user, "role", "") or "").upper() == "ADMIN"


def _run(actor: Any, work: Callable[[Any], dict], *, action: str, target_id: Any, message: Callable[[dict], str],
         status: int = 200):
    """쓰기 한 번 — 일 · 감사 기록 · 커밋, 실패면 되돌림."""
    db = get_db()
    try:
        data = work(db)
        db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_statement",
                           target_id=data.get("statement_id", target_id), message=message(data), detail=data))
        db.commit()
        live_cache.drop()   # 마감 · 마감 풀기 · 확인 끝은 다음 달 넘김을 바꿀 수 있다 — 달 가리지 않고 전부
    except ClosingError as exc:
        db.rollback()
        return fail(exc.status, str(exc), exc.data)
    except IntegrityError:
        db.rollback()
        return fail(409, _BUSY)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] %s 실패", action)
        return fail(500, _SAVE_FAILED)
    return ok(data, status)


@installer_pay_api_bp.route("/checks", methods=["PUT"], endpoint="set_check")
def api_set_check():
    """사람마다 '확인 끝' 켜기 · 끄기. 화면이 본 지문을 같이 보낸다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    return _run(actor, lambda db: set_check(db, body, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_CHECKED", target_id=None,
                message=lambda d: f"설치 시공비 확인 끝 {'켬' if d['checked'] else '끔'}: {d['month']} {d['worker']}")


@installer_pay_api_bp.route("/closings/preview", methods=["GET"], endpoint="closing_preview")
def api_closing_preview():
    """마감 미리 보기 — 마감할 수 있는지, 막힌 까닭, 사람마다 합계 · 받을 돈 · 확인 끝."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    try:
        data = closing_preview(db, request.args.get("month"))
    except ClosingError as exc:
        db.rollback()
        return fail(exc.status, str(exc), exc.data)
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 마감 미리 보기 실패")
        return fail(500, "자료를 읽지 못했습니다. 잠시 뒤 다시 해 주세요.")
    db.rollback()
    return ok(data)


@installer_pay_api_bp.route("/closings", methods=["POST"], endpoint="close_month")
def api_close_month():
    """그 달 마감 — 모든 기사님 명세를 한꺼번에 굳힌다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    month = _body().get("month")
    return _run(actor, lambda db: close_month(db, month, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_CLOSED", target_id=None, status=201,
                message=lambda d: f"설치 시공비 마감: {d['month']} {d['people']}명 합계 {d['total']:,}원")


@installer_pay_api_bp.route("/closings/<month>/reopen", methods=["POST"], endpoint="reopen_month")
def api_reopen_month(month: str):
    """마감 풀기 — 관리자만, 까닭 필수, 돈 드림이 있으면 거절."""
    actor, denied = accounting_user()
    if denied:
        return denied
    if not _is_admin(actor):
        return fail(403, _ADMIN_ONLY)
    reason = _body().get("reason")
    return _run(actor, lambda db: reopen_month(db, month, reason=reason, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_REOPENED", target_id=None,
                message=lambda d: f"설치 시공비 마감 풀기: {d['month']} {d['people']}명")


def _day_closed_text(done: dict) -> str:
    """감사 기록에 남길 글. 강제로 마감했으면 무엇이 남아 있었는지도 적는다."""
    forced = done.get("forced") or []
    name = "일 강제 마감" if forced else "일 마감"
    return " ".join([f"설치 시공비 {name}: {done['day']} {done['people']}명 합계 {done['total']:,}원", *forced])


@installer_pay_api_bp.route("/day-closings", methods=["POST"], endpoint="close_day")
def api_close_day():
    """하루 마감 — 그날 줄에 체크가 모두 있어야 한다. 마감하면 기사님 폰에 그날 내역이 보인다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = _body()
    day, force = body.get("day"), body.get("force") is True
    return _run(actor, lambda db: close_day(db, day, actor_user_id=int(actor.id), force=force),
                action="INSTALLER_PAY_DAY_CLOSED", target_id=None, status=201,
                message=_day_closed_text)


@installer_pay_api_bp.route("/day-closings/<day>/reopen", methods=["POST"], endpoint="reopen_day")
def api_reopen_day(day: str):
    """일 마감 풀기 — 회계팀 누구나. 기사님 폰에서도 그날이 사라진다."""
    actor, denied = accounting_user()
    if denied:
        return denied
    return _run(actor, lambda db: reopen_day(db, day, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_DAY_REOPENED", target_id=None,
                message=lambda d: f"설치 시공비 일 마감 풀기: {d['day']} {d['people']}명")


@installer_pay_api_bp.route("/statements/<int:statement_id>/paid", methods=["POST"], endpoint="mark_paid")
def api_mark_paid(statement_id: int):
    """'돈 드림' 표시(회계 · 관리자)."""
    actor, denied = accounting_user()
    if denied:
        return denied
    return _run(actor, lambda db: mark_paid(db, statement_id, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_PAID", target_id=statement_id,
                message=lambda d: f"설치 시공비 돈 드림: {d['month']} {d['worker']} {d.get('pay_after_advance', d['pay']):,}원")


@installer_pay_api_bp.route("/statements/<int:statement_id>/paid/undo", methods=["POST"], endpoint="undo_paid")
def api_undo_paid(statement_id: int):
    """잘못 누른 '돈 드림' 되돌리기 — 관리자만, 까닭 필수."""
    actor, denied = accounting_user()
    if denied:
        return denied
    if not _is_admin(actor):
        return fail(403, _ADMIN_ONLY)
    reason = _body().get("reason")
    return _run(actor, lambda db: undo_paid(db, statement_id, reason=reason, actor_user_id=int(actor.id)),
                action="INSTALLER_PAY_PAID_UNDONE", target_id=statement_id,
                message=lambda d: f"설치 시공비 돈 드림 되돌림: {d['month']} {d['worker']}")
