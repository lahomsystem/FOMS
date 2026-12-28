"""줄 확인 표시를 넣고 끈다."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy.exc import IntegrityError

from foms.areas.crew_pay.service.entries import (
    EntryError,
    NAME_MAX,
    REF_MAX,
    _DUP_MSG,
    _refuse_closed,
    ready_values,
    _text,
    _work_date,
)
from foms.areas.crew_pay.service.settings import load_settings_locked
from foms.areas.crew_pay.service.tick_marks import KIND_TICK, second_of, snapshot_of, with_second
from foms.services.datetime_kst import now_utc_naive
from models import InstallerPayEntry

__all__ = ["KIND_TICK", "create_tick", "snapshot_of", "tick_dict", "void_tick"]
_NOT_FOUND = "그 체크를 찾을 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ALREADY_OFF = "이미 풀린 체크입니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ALREADY_DONE = "이미 두 분이 체크해 확인 완료한 줄입니다."
_SAME_PERSON = "이미 체크한 줄입니다. 두 번째 체크는 다른 분이 해 주세요."
_LINE_CHANGED = "앞서 체크한 뒤 내용이 바뀐 줄입니다. 화면을 새로 고친 뒤 다시 체크해 주세요."


def _tick_values(payload: Mapping[str, Any]) -> dict[str, Any]:
    name = _text(payload.get("worker_name"), "기사님 이름", max_len=NAME_MAX, required=True)
    ref = _text(payload.get("item_ref"), "품목", max_len=REF_MAX, required=True)
    raw_order = payload.get("order_id")
    if isinstance(raw_order, bool) or not str(raw_order or "").strip().isdigit():
        raise EntryError("주문 번호를 다시 확인해 주세요.")
    return {"kind": KIND_TICK, "work_date": _work_date(payload.get("work_date")), "worker_name": name,
            "order_id": int(str(raw_order).strip()), "item_ref": ref, "amount": 0,
            "snapshot": snapshot_of(payload.get("snapshot"))}


def _same_line(row: InstallerPayEntry, values: Mapping[str, Any]) -> bool:
    return (row.work_date == values["work_date"] and row.worker_key == values["worker_key"]
            and row.order_id == values["order_id"] and str(row.item_ref) == str(values["item_ref"]))


def _replaced_tick(db, replaces: Any, values: Mapping[str, Any]) -> InstallerPayEntry:
    if isinstance(replaces, bool) or not str(replaces).strip().isdigit():
        raise EntryError("바꾸려는 앞 체크 번호를 다시 확인해 주세요.")
    old = (db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(str(replaces).strip()))
           .with_for_update().first())
    if old is None or old.kind != KIND_TICK:
        raise EntryError(_NOT_FOUND, 404)
    if old.voided_at is not None:
        raise EntryError(_ALREADY_OFF, 409)
    if not _same_line(old, values):
        raise EntryError("다른 줄의 체크로는 바꿀 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
    return old


def _second_tick(db, tick: InstallerPayEntry, values: Mapping[str, Any], actor_user_id: int) -> InstallerPayEntry:
    """한 사람이 체크해 둔 줄에 두 번째 체크를 적는다. 같은 사람이거나 본 내용이 서로 다르면 409."""
    if second_of(tick):
        raise EntryError(_ALREADY_DONE, 409)
    if int(tick.created_by_user_id) == int(actor_user_id):
        raise EntryError(_SAME_PERSON, 409)
    if tick.snapshot and values["snapshot"] and snapshot_of(tick.snapshot) != values["snapshot"]:
        raise EntryError(_LINE_CHANGED, 409)
    tick.snapshot = with_second(tick.snapshot or values["snapshot"], actor_user_id, now_utc_naive())
    db.flush()
    return tick


def _live_tick(db, values: Mapping[str, Any]) -> Optional[InstallerPayEntry]:
    E = InstallerPayEntry
    return (db.query(E).filter(E.kind == KIND_TICK, E.voided_at.is_(None), E.work_date == values["work_date"],
                               E.worker_key == values["worker_key"], E.order_id == values["order_id"],
                               E.item_ref == values["item_ref"]).with_for_update().first())


def create_tick(db, payload: Any, *, actor_user_id: int) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """체크 한 건 넣기 → ``(체크, 같이 푼 앞 체크 또는 None)``. 남이 먼저 체크한 줄이면 두 번째 체크가 된다. 커밋은 부르는 쪽."""
    values = ready_values(db, payload, _tick_values)
    now = now_utc_naive()
    old = None
    if payload.get("replaces") not in (None, ""):
        old = _replaced_tick(db, payload.get("replaces"), values)
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now
        db.flush()   # 앞 체크가 먼저 풀려야 같은 줄의 새 체크가 유일 색인에 걸리지 않는다
    elif (first := _live_tick(db, values)) is not None:
        return _second_tick(db, first, values, actor_user_id), None
    tick = InstallerPayEntry(created_by_user_id=int(actor_user_id), created_at=now, **values)
    db.add(tick)
    try:
        db.flush()
    except IntegrityError:
        raise EntryError(_DUP_MSG, 409) from None
    return tick, old


def void_tick(db, tick_id: int, *, actor_user_id: int) -> InstallerPayEntry:
    """체크 풀기(두 분이 체크했으면 둘 다 풀린다). 없으면 404, 이미 풀렸거나 마감된 달이면 409. 커밋은 부르는 쪽."""
    load_settings_locked(db)
    tick = db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(tick_id)).with_for_update().first()
    if tick is None or tick.kind != KIND_TICK:
        raise EntryError(_NOT_FOUND, 404)
    _refuse_closed(db, tick.work_date)
    if tick.voided_at is not None:
        raise EntryError(_ALREADY_OFF, 409)
    tick.voided_by_user_id, tick.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return tick


def tick_dict(tick: InstallerPayEntry) -> dict[str, Any]:
    """응답 꼴 — 줄을 가리는 네 칸과 누른 사람 · 푼 사람."""
    second = second_of(tick)
    return {"id": tick.id, "work_date": tick.work_date.isoformat(), "worker_key": tick.worker_key,
            "worker_name": tick.worker_name, "order_id": tick.order_id, "item_ref": tick.item_ref,
            "created_by_user_id": tick.created_by_user_id, "second_by_user_id": second[0] if second else None,
            "voided_by_user_id": tick.voided_by_user_id,
            "voided": tick.voided_at is not None}
