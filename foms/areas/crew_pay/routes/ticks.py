"""줄 확인 표시의 주소."""

from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.crew_pay.routes.access import accounting_user, fail, ok
from foms.areas.crew_pay.service.entries import EntryError
from foms.areas.crew_pay.service.line_ticks import create_tick, tick_dict, void_tick
from foms.core.db import get_db
from models import SecurityLog

logger = logging.getLogger(__name__)
_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _log(db, actor, action: str, tick, message: str, **extra) -> None:
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry", target_id=tick.id,
                       message=message,
                       detail={"kind": tick.kind, "work_date": tick.work_date.isoformat(), "worker": tick.worker_name,
                               "order_id": tick.order_id, "item_ref": tick.item_ref, **extra}))


def api_create_tick():
    """품목 줄 체크 넣기(앞 체크를 바꾸는 것이면 ``replaces``)."""
    actor, denied = accounting_user()
    if denied:
        return denied
    body = request.get_json(silent=True)
    db = get_db()
    try:
        tick, old = create_tick(db, body if isinstance(body, dict) else {}, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_TICK_CREATED", tick, f"설치 시공비 줄 체크: {tick.work_date.isoformat()}",
             replaces=old.id if old is not None else None)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 체크 저장 실패")
        return fail(500, _SAVE_FAILED)
    return ok({"tick": tick_dict(tick), "voided": tick_dict(old) if old is not None else None}, 201)


def api_void_tick(tick_id: int):
    """품목 줄 체크 풀기(행은 남기고 푼 사람 · 때를 적는다)."""
    actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    try:
        tick = void_tick(db, tick_id, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_TICK_VOIDED", tick, f"설치 시공비 줄 체크 풀기: {tick.work_date.isoformat()}",
             ticked_by=tick.created_by_user_id)
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 체크 풀기 실패 id=%s", tick_id)
        return fail(500, _SAVE_FAILED)
    return ok({"tick": tick_dict(tick)})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.create_tick": api_create_tick,
    "installer_pay_api.void_tick": api_void_tick,
}
