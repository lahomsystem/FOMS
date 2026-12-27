"""함께 시공한 품목의 추가 금액을 사람 수대로 나눠 넣고, 함께 뺀다."""

from __future__ import annotations

import uuid
from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Mapping, Optional

from foms.services.datetime_kst import now_utc_naive
from foms.areas.crew_pay.service.co_install import create_entries, group_of
from foms.areas.crew_pay.service.entries import EntryError, _lock_then_check_month, create_entry, parse_entry, void_entry
from foms.areas.crew_pay.service.entry_guards import canon_values
from foms.areas.crew_pay.schemas.worker_key import norm_name
from models import InstallerPayEntry

TOGETHER_EXTRA = ("SPLIT", "ONE")

_NO_GROUP_MSG = "이 품목을 같이 시공한 분을 찾지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요."
_CHOOSE_MSG = "추가 금액을 나눠 넣을지, 이 사람만 넣을지 다시 골라 주세요."


def _snap(entry: Any) -> Mapping[str, Any]:
    return entry.snapshot if isinstance(getattr(entry, "snapshot", None), dict) else {}


def _group_rows(db, entry: Optional[InstallerPayEntry]) -> list[InstallerPayEntry]:
    """``entry`` 와 함께 나눠 넣은 살아 있는 추가 금액들(자기 포함). 나눈 것이 아니면 자기만."""
    if entry is None or entry.voided_at is not None:
        return []
    split_id = _snap(entry).get("split_id")
    if not split_id:
        return [entry]
    E = InstallerPayEntry
    rows = (db.query(E).filter(E.kind == "EXTRA", E.voided_at.is_(None), E.work_date == entry.work_date,
                               E.order_id == entry.order_id, E.item_ref == entry.item_ref).order_by(E.id).all())
    return [r for r in rows if _snap(r).get("split_id") == split_id]


def _before(db, replaces: Any) -> Optional[InstallerPayEntry]:
    text = str(replaces if replaces is not None else "").strip()
    row = db.get(InstallerPayEntry, int(text)) if text.isdigit() else None
    return row if row is not None and row.kind == "EXTRA" else None


def _create_split(db, single: dict[str, Any], values: dict[str, Any], before: Optional[InstallerPayEntry], *,
                  settings: dict[str, Any], actor_user_id: int) -> list:
    if values.get("order_id") is None or not values.get("item_ref"):
        raise EntryError(_NO_GROUP_MSG)
    names = [name for name, _auto in group_of(db, values, settings)]
    canon_values(values, settings)   # 옛 이름으로 와도 계산과 같은 이름으로 견준다
    me = values["worker_key"]
    if len(names) < 2 or me not in {norm_name(n) for n in names}:
        raise EntryError(_NO_GROUP_MSG)
    names.sort(key=lambda n: norm_name(n) != me)   # 넣은 사람 먼저
    total = int(values["amount"])
    share = int((Decimal(total) / len(names)).to_integral_value(rounding=ROUND_HALF_UP))
    mark = {"split_id": uuid.uuid4().hex, "split_total": total, "split_count": len(names)}
    live = {str(r.worker_key): r for r in _group_rows(db, before)}
    out = []
    for name in names:
        old = live.pop(norm_name(name), None)
        row = {**single, "worker_name": name, "amount": share, "replaces": old.id if old is not None else None}
        out.append(create_entry(db, row, actor_user_id=actor_user_id, snapshot=dict(mark)))
    for left in live.values():   # 그사이 시공자가 바뀌어 묶음에서 빠진 분 몫 — 남겨 두면 두 번 든다
        left.voided_by_user_id, left.voided_at = int(actor_user_id), now_utc_naive()
    db.flush()
    return out


def create_extra(db, single: dict[str, Any], together: str, *, actor_user_id: int) -> list:
    """추가 금액을 나눠 넣거나(``SPLIT``) 이 사람만 넣는다(``ONE``) → ``[(새 행, 무효로 돌린 앞 행 또는 None)]``."""
    if together not in TOGETHER_EXTRA:
        raise EntryError(_CHOOSE_MSG)
    values = parse_entry(single)
    settings = _lock_then_check_month(db, values["work_date"])   # 묶음 읽기도 잠금 안에서
    before = _before(db, single.get("replaces"))
    if together == "SPLIT":
        return _create_split(db, single, values, before, settings=settings, actor_user_id=actor_user_id)
    split_id = _snap(before).get("split_id") if before is not None else None
    snapshot = {"split_id": split_id, "alone": True} if split_id else None
    return [create_entry(db, single, actor_user_id=actor_user_id, snapshot=snapshot)]


def create_lines(db, payload: Any, *, actor_user_id: int) -> list:
    """줄 입력을 넣는 입구 — 추가 금액에 ``together`` 가 붙었으면 여기서, 나머지는 :func:`co_install.create_entries`."""
    together = str(payload.get("together") or "").strip().upper() if isinstance(payload, dict) else ""
    if together and str(payload.get("kind") or "").strip().upper() == "EXTRA":
        single = {k: v for k, v in payload.items() if k != "together"}
        return create_extra(db, single, together, actor_user_id=actor_user_id)
    return create_entries(db, payload, actor_user_id=actor_user_id)


def void_extra_group(db, entry_id: int, *, reason: Any, actor_user_id: int) -> list[InstallerPayEntry]:
    """추가 금액을 같이 나눈 분 것까지 모두 뺀다(까닭 필수) → 뺀 행들. 나눈 것이 아니면 그 한 건만."""
    first = void_entry(db, entry_id, reason=reason, actor_user_id=actor_user_id)   # 까닭 · 마감 · 이미 뺐는지 확인
    if first.kind != "EXTRA" or not _snap(first).get("split_id"):
        return [first]
    E = InstallerPayEntry
    rows = db.query(E).filter(E.kind == "EXTRA", E.voided_at.is_(None), E.work_date == first.work_date,
                              E.order_id == first.order_id, E.item_ref == first.item_ref).order_by(E.id).all()
    rest = [r for r in rows if _snap(r).get("split_id") == _snap(first).get("split_id")]
    return [first] + [void_entry(db, r.id, reason=reason, actor_user_id=actor_user_id) for r in rest]
