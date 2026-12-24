"""설치 시공비 — 기사님 세부 창에 직접 넣는 줄(사장님 12-22).

- ``GET /manual-lines/order/<주문 번호>`` → ``{order_id, customer_name, address}``. 없는 주문이면 404.
- ``POST /manual-lines`` ``{work_date, worker_name, order_id, item_name, units, work_amount, freight_amount, replaces?}``
  → ``{line, voided}``. ``replaces`` 는 고치기 — 앞 줄을 같은 트랜잭션에서 지운다.
- ``POST /manual-lines/<id>/void`` → ``{line}``. 지우기(회계팀 누구나, 행은 남는다).

마감된 달은 쓰기 둘 다 409. 돈이 바뀌므로 저장한 뒤 폰 기억(:mod:`live_cache`)을 비운다. 검사와 잠금은
:mod:`foms.services.installer_pay.manual_entries` 가 하고, 여기서는 권한 · 커밋 · 감사 기록만 맡는다.
"""
from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.installer_pay import live_cache
from foms.services.installer_pay.entries import EntryError
from foms.services.installer_pay.manual_entries import create_manual, manual_dict, manual_order, void_manual
from models import SecurityLog

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _log(db, actor, action: str, row, message: str, **extra) -> None:
    line = manual_dict(row)
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry", target_id=row.id,
                       message=message,
                       detail={"kind": row.kind, "worker": row.worker_name,
                               **{k: line[k] for k in ("work_date", "order_id", "item_name", "units", "work", "freight")},
                               **extra}))


@installer_pay_api_bp.route("/manual-lines/order/<int:order_id>", methods=["GET"], endpoint="manual_line_order")
def api_manual_order(order_id: int):
    """주문 번호로 고객 · 주소 찾기."""
    _actor, denied = accounting_user()
    if denied:
        return denied
    try:
        return ok(manual_order(get_db(), order_id))
    except EntryError as exc:
        return fail(exc.status, str(exc))


@installer_pay_api_bp.route("/manual-lines", methods=["POST"], endpoint="create_manual_line")
def api_create_manual():
    """직접 넣는 줄 저장(고치기면 ``replaces``)."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = request.get_json(silent=True)
    db = get_db()
    try:
        row, old = create_manual(db, body if isinstance(body, dict) else {}, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_MANUAL_CREATED", row, f"설치 시공비 직접 넣은 줄: {row.work_date.isoformat()}",
             replaces=old.id if old is not None else None)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 직접 넣은 줄 저장 실패")
        return fail(500, _SAVE_FAILED)
    live_cache.drop()
    return ok({"line": manual_dict(row), "voided": manual_dict(old) if old is not None else None}, 201)


@installer_pay_api_bp.route("/manual-lines/<int:entry_id>/void", methods=["POST"], endpoint="void_manual_line")
def api_void_manual(entry_id: int):
    """직접 넣은 줄 지우기."""
    actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    try:
        row = void_manual(db, entry_id, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_MANUAL_VOIDED", row, f"설치 시공비 직접 넣은 줄 지우기: {row.work_date.isoformat()}",
             created_by=row.created_by_user_id)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 직접 넣은 줄 지우기 실패 id=%s", entry_id)
        return fail(500, _SAVE_FAILED)
    live_cache.drop()
    return ok({"line": manual_dict(row)})
