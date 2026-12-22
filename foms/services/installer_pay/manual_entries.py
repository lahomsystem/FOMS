"""설치 시공비 — 직접 넣은 줄(``MANUAL``) 저장 · 고치기 · 지우기.

- :func:`create_manual` — 한 줄 넣기. ``replaces`` 를 같이 받으면 앞 줄을 같은 트랜잭션에서 무효로 돌린다(고치기).
- :func:`void_manual` — 지우기. 행은 남기고 지운 사람 · 때를 적는다.

둘 다 줄 입력(:mod:`entries`)과 같은 잠금(설정 줄 ``FOR UPDATE``) 안에서 그 달이 마감됐는지 보고, 마감된 달이면 409.
주문 번호는 ERP 에 있는 것만 받는다(없으면 404). 셈하고 읽는 쪽은 :mod:`manual_lines`. 이 파일은 커밋하지 않는다.
"""
from __future__ import annotations

from datetime import timedelta
from typing import Any, Mapping, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.services.installer_pay.entries import (EntryError, _check_order_exists, _lock_then_check_month, _money,
                                                 _order_id, _text, _units, _work_date, _CLOSED_MSG, is_month_closed,
                                                 NAME_MAX)
from foms.services.installer_pay.entry_guards import DOUBLE_TAP_SECONDS, canon_values
from foms.services.installer_pay.manual_lines import KIND_MANUAL
from foms.services.installer_pay.month_extras import order_info
from foms.services.installer_pay.settings import load_settings_locked
from models import InstallerPayEntry, Order

__all__ = ["create_manual", "manual_dict", "manual_order", "void_manual"]

ITEM_NAME_MAX = 200
_NOT_FOUND = "그 줄을 찾을 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_ALREADY_OFF = "이미 지웠거나 고친 줄입니다. 화면을 새로 고친 뒤 다시 해 주세요."
_DOUBLE = "방금 똑같은 줄을 넣었습니다. 한 줄 더 넣으려면 잠시 뒤 다시 저장해 주세요."


def _values(payload: Mapping[str, Any]) -> dict[str, Any]:
    order_id = _order_id(payload.get("order_id"), required=True)
    if order_id is None or order_id > 2_147_483_647:   # 주문 번호 칸(정수)보다 큰 수는 있을 수 없는 주문
        raise EntryError("그 주문을 찾을 수 없습니다.", 404)
    return {"kind": KIND_MANUAL, "work_date": _work_date(payload.get("work_date")),
            "worker_name": _text(payload.get("worker_name"), "기사님 이름", max_len=NAME_MAX, required=True),
            "order_id": order_id,
            "amount": _money(payload.get("work_amount"), "시공비"),
            "snapshot": {"item_name": _text(payload.get("item_name"), "제품", max_len=ITEM_NAME_MAX, required=True),
                         "units": float(_units(payload.get("units") or 0, "자수")),
                         "freight": _money(payload.get("freight_amount") or 0, "운임")}}


def _live_row(db, entry_id: Any) -> InstallerPayEntry:
    """지금 살아 있는 직접 넣은 줄을 잠가서 읽는다. 없으면 404, 이미 지웠거나 마감된 달이면 409."""
    if isinstance(entry_id, bool) or not str(entry_id).strip().isdigit():
        raise EntryError(_NOT_FOUND, 404)
    row = (db.query(InstallerPayEntry).filter(InstallerPayEntry.id == int(str(entry_id).strip()))
           .with_for_update().first())
    if row is None or row.kind != KIND_MANUAL:
        raise EntryError(_NOT_FOUND, 404)
    if is_month_closed(db, row.work_date.strftime("%Y-%m")):
        raise EntryError(_CLOSED_MSG, 409)
    if row.voided_at is not None:
        raise EntryError(_ALREADY_OFF, 409)
    return row


def _just_added(db, values: Mapping[str, Any], actor_user_id: int, now) -> bool:
    """같은 사람이 몇 초 안에 똑같은 줄을 또 넣었는가(두 번 누름)."""
    E = InstallerPayEntry
    rows = db.query(E).filter(E.kind == KIND_MANUAL, E.voided_at.is_(None), E.created_by_user_id == int(actor_user_id),
                              E.work_date == values["work_date"], E.worker_key == values["worker_key"],
                              E.order_id == values["order_id"], E.amount == values["amount"],
                              E.created_at >= now - timedelta(seconds=DOUBLE_TAP_SECONDS)).all()
    return any(r.snapshot == values["snapshot"] for r in rows)


def create_manual(db, payload: Any, *, actor_user_id: int) -> tuple[InstallerPayEntry, Optional[InstallerPayEntry]]:
    """직접 넣는 줄 하나 → ``(새 줄, 같이 지운 앞 줄 또는 None)``. 커밋은 부르는 쪽."""
    if not isinstance(payload, Mapping):
        raise EntryError("보낸 값을 읽지 못했습니다.")
    values = _values(payload)
    settings = _lock_then_check_month(db, values["work_date"])
    canon_values(values, settings)   # 기사님 이름을 계산과 같은 규칙(옛 이름 → 지금 이름)으로
    _check_order_exists(db, values["order_id"])
    now = now_utc_naive()
    old = None
    if payload.get("replaces") not in (None, ""):
        old = _live_row(db, payload.get("replaces"))
        if old.worker_key != values["worker_key"]:
            raise EntryError("다른 기사님의 줄은 고칠 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요.", 409)
        old.voided_by_user_id, old.voided_at = int(actor_user_id), now
    elif _just_added(db, values, actor_user_id, now):
        raise EntryError(_DOUBLE, 409)
    row = InstallerPayEntry(created_by_user_id=int(actor_user_id), created_at=now, **values)
    db.add(row)
    db.flush()
    return row, old


def void_manual(db, entry_id: int, *, actor_user_id: int) -> InstallerPayEntry:
    """직접 넣은 줄 지우기(무효로 돌린다). 커밋은 부르는 쪽."""
    load_settings_locked(db)
    row = _live_row(db, entry_id)
    row.voided_by_user_id, row.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return row


def manual_order(db, order_id: int) -> dict[str, Any]:
    """주문 번호 → 고객 이름 · 현장 주소(입력 칸 옆에 보인다). 없으면 404."""
    order = db.get(Order, int(order_id)) if int(order_id) <= 2_147_483_647 else None
    if order is None:
        raise EntryError("그 주문을 찾을 수 없습니다.", 404)
    return {"order_id": order.id, **order_info(order)}


def manual_dict(row: InstallerPayEntry) -> dict[str, Any]:
    """응답 꼴."""
    snap = row.snapshot if isinstance(row.snapshot, dict) else {}
    return {"id": row.id, "work_date": row.work_date.isoformat(), "worker_key": row.worker_key,
            "worker_name": row.worker_name, "order_id": row.order_id, "item_name": snap.get("item_name") or "",
            "units": snap.get("units") or 0, "work": int(row.amount or 0), "freight": int(snap.get("freight") or 0),
            "created_by_user_id": row.created_by_user_id, "voided": row.voided_at is not None}
