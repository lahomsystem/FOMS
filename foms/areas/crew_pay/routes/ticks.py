"""줄 확인 표시의 주소."""

from __future__ import annotations

import logging

from foms.areas.crew_pay.routes.access import accounting_user, ok, request_body, save_or_refuse
from foms.areas.crew_pay.service.line_ticks import create_tick, tick_dict, void_tick
from models import SecurityLog

logger = logging.getLogger(__name__)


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
    body = request_body()

    def work(db):
        tick, old = create_tick(db, body, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_TICK_CREATED", tick, f"설치 시공비 줄 체크: {tick.work_date.isoformat()}",
             replaces=old.id if old is not None else None, second_by=tick_dict(tick)["second_by_user_id"])
        return tick, old

    saved, refused = save_or_refuse(logger, "[INSTALLER_PAY] 줄 체크 저장 실패", work)
    if refused:
        return refused
    tick, old = saved
    return ok({"tick": tick_dict(tick), "voided": tick_dict(old) if old is not None else None}, 201)


def api_void_tick(tick_id: int):
    """품목 줄 체크 풀기(행은 남기고 푼 사람 · 때를 적는다)."""
    actor, denied = accounting_user()
    if denied:
        return denied

    def work(db):
        tick = void_tick(db, tick_id, actor_user_id=int(actor.id))
        _log(db, actor, "INSTALLER_PAY_TICK_VOIDED", tick, f"설치 시공비 줄 체크 풀기: {tick.work_date.isoformat()}",
             ticked_by=tick.created_by_user_id, second_by=tick_dict(tick)["second_by_user_id"])
        return tick

    tick, refused = save_or_refuse(logger, f"[INSTALLER_PAY] 줄 체크 풀기 실패 id={tick_id}", work)
    if refused:
        return refused
    return ok({"tick": tick_dict(tick)})


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "installer_pay_api.create_tick": api_create_tick,
    "installer_pay_api.void_tick": api_void_tick,
}
