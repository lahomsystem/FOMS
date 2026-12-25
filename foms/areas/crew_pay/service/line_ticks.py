"""줄 확인 표시를 넣고 끈다."""

from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy.exc import IntegrityError

from foms.areas.crew_pay.service.entries import (
    EntryError,
    NAME_MAX,
    REF_MAX,
    _CLOSED_MSG,
    _DUP_MSG,
    _check_order_exists,
    _lock_then_check_month,
    _text,
    _work_date,
)
from foms.areas.crew_pay.service.entry_guards import canon_values
from foms.areas.crew_pay.service.settings import load_settings_locked
from foms.areas.crew_pay.service.statements import is_month_closed
from foms.services.datetime_kst import now_utc_naive
from models import InstallerPayEntry

__all__ = ["KIND_TICK", "create_tick", "snapshot_of", "tick_dict", "void_tick"]
KIND_TICK = "TICK"
_ITEM_NAME_MAX = 200
_NOT_FOUND = "그 체크를 찾을 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ALREADY_OFF = "이미 풀린 체크입니다. 화면을 새로 고친 뒤 다시 해 주세요."


def _num(value: Any) -> Optional[float]:
    """자수 · 금액을 같은 꼴로 — 숫자로 읽히면 소수 둘째 자리까지, 아니면 None."""
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        return round(float(value), 2)
    except (TypeError, ValueError):
        return None


def snapshot_of(line: Any) -> Optional[dict[str, Any]]:
    """줄(또는 화면이 보낸 줄 내용) → 비교용 ``{item_name, units, amount}``. 사전이 아니면 None.

    넣을 때(화면이 보낸 값)와 읽을 때(서버가 셈한 줄) 같은 함수를 지나게 해서 모양 차이로 '바뀜'이 뜨지 않게 한다.
    """
    if not isinstance(line, Mapping):
        return None
    return {"item_name": str(line.get("item_name") or "").strip()[:_ITEM_NAME_MAX],
            "units": _num(line.get("units")), "amount": _num(line.get("amount"))}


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


def create_tick(db, payload: Any, *, actor_user_id: int) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """체크 한 건 넣기 → ``(새 체크, 같이 푼 앞 체크 또는 None)``. 커밋은 부르는 쪽."""
    if not isinstance(payload, Mapping):
        raise EntryError("보낸 값을 읽지 못했습니다.")
    values = _tick_values(payload)
    settings = _lock_then_check_month(db, values["work_date"])
    canon_values(values, settings)   # 기사님 이름을 계산과 같은 규칙(옛 이름 → 지금 이름)으로
    _check_order_exists(db, values["order_id"])
    now = now_utc_naive()
    old = None
    if payload.get("replaces") not in (None, ""):
        old = _replaced_tick(db, payload.get("replaces"), values)
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now
        db.flush()   # 앞 체크가 먼저 풀려야 같은 줄의 새 체크가 유일 색인에 걸리지 않는다
    tick = InstallerPayEntry(created_by_user_id=int(actor_user_id), created_at=now, **values)
    db.add(tick)
    try:
        db.flush()
    except IntegrityError:
        raise EntryError(_DUP_MSG, 409) from None
    return tick, old


def void_tick(db, tick_id: int, *, actor_user_id: int) -> InstallerPayEntry:
    """체크 풀기. 없으면 404, 이미 풀렸거나 마감된 달이면 409. 커밋은 부르는 쪽."""
    load_settings_locked(db)
    tick = db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(tick_id)).with_for_update().first()
    if tick is None or tick.kind != KIND_TICK:
        raise EntryError(_NOT_FOUND, 404)
    if is_month_closed(db, tick.work_date.strftime("%Y-%m")):
        raise EntryError(_CLOSED_MSG, 409)
    if tick.voided_at is not None:
        raise EntryError(_ALREADY_OFF, 409)
    tick.voided_by_user_id, tick.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return tick


def tick_dict(tick: InstallerPayEntry) -> dict[str, Any]:
    """응답 꼴 — 줄을 가리는 네 칸과 누른 사람 · 푼 사람."""
    return {"id": tick.id, "work_date": tick.work_date.isoformat(), "worker_key": tick.worker_key,
            "worker_name": tick.worker_name, "order_id": tick.order_id, "item_ref": tick.item_ref,
            "created_by_user_id": tick.created_by_user_id, "voided_by_user_id": tick.voided_by_user_id,
            "voided": tick.voided_at is not None}
