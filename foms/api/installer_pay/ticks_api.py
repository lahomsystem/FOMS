"""설치 시공비 — 기사님 세부 창 품목 줄의 회계 체크(사장님 12-22).

- ``POST /ticks`` ``{work_date, worker_name, order_id, item_ref, snapshot?, replaces?}`` → ``{tick, voided}``. 남이 먼저
  체크한 줄이면 두 번째 체크가 되고 줄이 잠긴다. 같은 사람이 두 번 하거나 이미 두 분이 했으면 409. ``replaces`` 는 '체크 뒤 고침'이 뜬 줄을 다시 체크할 때 앞 체크 번호(같은 트랜잭션에서 푼다).
- ``POST /ticks/<id>/void`` → ``{tick}``. 회계팀 누구나(관리자 포함) 푼다. 까닭은 받지 않는다.

마감된 달은 둘 다 409. 체크는 돈 계산에 들지 않으므로 폰 기억(:mod:`live_cache`)을 지우지 않는다. 잠금 · 모양 검사는
:mod:`foms.services.installer_pay.line_ticks` 가 하고, 여기서는 권한 · 커밋 · 감사 기록(``SecurityLog``)만 맡는다.
"""
from __future__ import annotations

import logging

from flask import request
from sqlalchemy.exc import SQLAlchemyError

from db import get_db
from foms.api.installer_pay import accounting_user, fail, installer_pay_api_bp, ok
from foms.services.installer_pay.entries import EntryError
from foms.services.installer_pay.line_ticks import create_tick, tick_dict, void_tick
from models import SecurityLog

logger = logging.getLogger(__name__)

_SAVE_FAILED = "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."


def _log(db, actor, action: str, tick, message: str, **extra) -> None:
    db.add(SecurityLog(user_id=int(actor.id), action=action, target_type="installer_pay_entry", target_id=tick.id,
                       message=message,
                       detail={"kind": tick.kind, "work_date": tick.work_date.isoformat(), "worker": tick.worker_name,
                               "order_id": tick.order_id, "item_ref": tick.item_ref, **extra}))


@installer_pay_api_bp.route("/ticks", methods=["POST"], endpoint="create_tick")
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
             replaces=old.id if old is not None else None, second_by=tick_dict(tick)["second_by_user_id"])
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 체크 저장 실패")
        return fail(500, _SAVE_FAILED)
    return ok({"tick": tick_dict(tick), "voided": tick_dict(old) if old is not None else None}, 201)


@installer_pay_api_bp.route("/ticks/<int:tick_id>/void", methods=["POST"], endpoint="void_tick")
def api_void_tick(tick_id: int):
    """품목 줄 체크 풀기(행은 남기고 푼 사람 · 때를 적는다)."""
    actor, denied = accounting_user()
    if denied:
        return denied
    db = get_db()
    try:
        tick = void_tick(db, tick_id, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_TICK_VOIDED", tick, f"설치 시공비 줄 체크 풀기: {tick.work_date.isoformat()}",
             ticked_by=tick.created_by_user_id, second_by=tick_dict(tick)["second_by_user_id"])
        db.commit()
    except EntryError as exc:
        db.rollback()
        return fail(exc.status, str(exc))
    except SQLAlchemyError:
        db.rollback()
        logger.exception("[INSTALLER_PAY] 줄 체크 풀기 실패 id=%s", tick_id)
        return fail(500, _SAVE_FAILED)
    return ok({"tick": tick_dict(tick)})
