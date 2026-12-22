"""설치 시공비 — 회계 체크(``TICK``) 넣기 · 풀기(사장님 12-22 "각 건에 체크 표시 · 누가 체크했는지").

기사님 세부 창의 품목 줄마다 회계팀이 체크를 남긴다. 체크는 금액 0 인 ``installer_pay_entries`` 행(``kind = 'TICK'``)이고
줄은 ``work_date`` · ``worker_key`` · ``order_id`` · ``item_ref`` 로 가린다. 돈 계산(:func:`entry_inputs.entries_to_inputs`
는 모르는 종류를 건너뛴다) · 확인 끝 지문 · 마감 사본 · 기사님 폰 · 엑셀에는 들지 않는다.

- :func:`create_tick` — 체크 넣기. 같은 줄에 살아 있는 체크가 있으면 409(부분 유일 색인이 마지막으로 막는다). 체크한 뒤 줄이
  고쳐져 '체크 뒤 고침'이 뜬 줄을 다시 체크할 때는 ``replaces`` 로 앞 체크를 같은 트랜잭션에서 풀고 새로 넣는다.
- :func:`void_tick` — 체크 풀기. 회계팀 누구나(관리자 포함) 풀 수 있고, 행을 지우지 않고 ``voided_at`` · ``voided_by_user_id``
  를 채운다(누가 체크했고 누가 풀었는지 남는다). 까닭은 받지 않는다.
- 둘 다 줄 입력과 같은 잠금(설정 줄 ``FOR UPDATE``) 안에서 그 달이 마감됐는지 보고, 마감된 달이면 409.

넣을 때 화면에서 본 줄 내용(``snapshot`` — 품목 이름 · 자수 · 시공비)을 같이 받아 둔다. 주문 쪽에서 자수가 바뀌는 것처럼
줄 입력 없이 내용이 바뀐 것을 읽을 때 알아채려고 쓴다(:mod:`line_tick_view`). 이 파일은 커밋하지 않는다(부르는 쪽 몫).
"""
from __future__ import annotations

from typing import Any, Mapping, Optional

from sqlalchemy.exc import IntegrityError

from foms.services.datetime_kst import now_utc_naive
from foms.services.installer_pay.entries import (EntryError, _check_order_exists, _lock_then_check_month, _text,
                                                 _work_date, _CLOSED_MSG, _DUP_MSG, is_month_closed, NAME_MAX, REF_MAX)
from foms.services.installer_pay.entry_guards import canon_values
from foms.services.installer_pay.settings import load_settings_locked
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
