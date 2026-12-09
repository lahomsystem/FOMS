"""설치 시공비 — 줄 입력을 넣기 전 잠금 안에서 하는 검사(``entries.py`` 에서 떼어 냄).

:func:`~foms.services.installer_pay.entries.create_entry` 가 설정 줄을 ``FOR UPDATE`` 로 잡은 **뒤에** 부른다. 그래서 같은
검사를 두 사람이 동시에 지나가 둘 다 들어가는 일이 없다. 모두 고쳐 쓰는 값은 ``values``(칸 이름 → 값 사전)이다.

- :func:`canon_values` — 기사님 이름을 계산과 같은 규칙(설정의 옛 이름 → 지금 이름)으로 바꿔 저장한다.
- :func:`check_as_slot` — 한 AS 줄(날 · 주문 · 줄의 기사 칸)에 살아 있는 확정은 하나만.
- :func:`check_extra_double` — 같은 사람이 10초 안에 똑같은 추가 금액을 또 넣으면(두 번 눌림) 막는다.
- :func:`check_zero_units_amount` — 자수가 0 인 품목은 금액만으로 고칠 수 없다(계산이 그 고침을 쓰지 않는다).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Callable, Mapping, Optional

from foms.services.installer_pay.line_types import Roster
from foms.services.installer_pay.names import aliases_from_settings, norm_name
from models import InstallerPayEntry, Order

__all__ = ["DOUBLE_TAP_SECONDS", "canon_values", "check_as_slot", "check_extra_double", "check_zero_units_amount"]

DOUBLE_TAP_SECONDS = 10

_AS_SLOT_MSG = "이 AS 줄은 이미 확정돼 있어요. 바꾸려면 그 확정을 고쳐 주세요(화면을 새로 고친 뒤 다시 해 주세요)."
_DOUBLE_MSG = "방금 똑같은 추가 금액을 넣었어요. 두 번 눌린 것 같아 한 번만 넣었어요. 하나 더 넣으려면 10초 뒤에 다시 해 주세요."
_ZERO_MSG = "자수가 0 인 품목은 금액만으로 고칠 수 없어요. 단가 · 자수로 고쳐 주세요(자수는 0 보다 크게)."


def canon_values(values: dict[str, Any], settings: Optional[Mapping[str, Any]]) -> Callable[[str], str]:
    """``worker_name`` · ``worker_key`` (와 AS 줄의 기사 칸)를 지금 이름으로 바꾼다 → 쓴 바꾸개(별명 → 지금 이름)."""
    canon = Roster(aliases=aliases_from_settings(settings or {})).canon
    name = values.get("worker_name")
    if name:
        values["worker_name"] = canon(name)
        values["worker_key"] = norm_name(values["worker_name"])
    snap = values.get("snapshot")
    if values.get("kind") == "AS_VISIT" and isinstance(snap, dict) and snap.get("slot_worker"):
        values["snapshot"] = {**snap, "slot_worker": canon(snap["slot_worker"])}
    return canon


def _slot_of(row: InstallerPayEntry) -> str:
    """저장된 AS 확정의 줄 기사 칸. 칸이 없는 옛 행은 기사님 이름이 곧 줄이다(계산 ``entries_to_inputs`` 와 같다)."""
    snap = row.snapshot if isinstance(row.snapshot, dict) else {}
    return str(snap.get("slot_worker") or "") if "slot_worker" in snap else str(row.worker_name or row.worker_key or "")


def check_as_slot(db, values: dict[str, Any], canon: Callable[[str], str]) -> Optional[str]:
    """같은 (날, 주문, 줄의 기사 칸)에 살아 있는 AS 확정이 있으면 409 글을 돌려준다(없으면 None).

    계산은 확정을 이 셋으로 묶는다(유일 색인은 기사님 열쇠로 막는다 — 다른 기사님 이름으로 같은 줄을 또 확정하면
    색인이 못 막는다). ``replaces`` 로 바꾸는 앞 행은 이미 무효로 돌린 뒤라 여기서 안 걸린다.
    """
    if values.get("kind") != "AS_VISIT":
        return None
    slot = norm_name(canon(str((values.get("snapshot") or {}).get("slot_worker") or "")))
    rows = (db.query(InstallerPayEntry)
            .filter(InstallerPayEntry.kind == "AS_VISIT", InstallerPayEntry.voided_at.is_(None),
                    InstallerPayEntry.work_date == values["work_date"],
                    InstallerPayEntry.order_id == values["order_id"])
            .all())
    if any(norm_name(canon(_slot_of(row))) == slot for row in rows):
        return _AS_SLOT_MSG
    return None


def _same_or_null(column: Any, value: Any) -> Any:
    return column.is_(None) if value is None else column == value


def check_extra_double(db, values: dict[str, Any], *, actor_user_id: int, now: datetime) -> Optional[str]:
    """같은 사람이 10초 안에 (날 · 기사님 · 주문 · 품목 · 항목 · 금액)이 똑같은 추가 금액을 또 넣으면 409 글."""
    if values.get("kind") != "EXTRA":
        return None
    E = InstallerPayEntry
    row = (db.query(E.id)
           .filter(E.kind == "EXTRA", E.voided_at.is_(None), E.created_by_user_id == int(actor_user_id),
                   E.work_date == values["work_date"], E.worker_key == values.get("worker_key"),
                   _same_or_null(E.order_id, values.get("order_id")),
                   _same_or_null(E.item_ref, values.get("item_ref")),
                   _same_or_null(E.extra_key, values.get("extra_key")),
                   E.amount == values["amount"],
                   E.created_at >= now - timedelta(seconds=DOUBLE_TAP_SECONDS))
           .first())
    return _DOUBLE_MSG if row is not None else None


def item_units_of(order: Any, item_ref: str) -> Optional[Any]:
    """주문의 품목(``ref``)의 자수. 그 품목을 못 찾으면 None(서버가 알 수 없음 — 막지 않는다)."""
    from foms.services.erp_template_filters import item_spec_w300_value
    from foms.services.installer_pay.lines import to_fraction
    from foms.services.orders.item_construction_done import item_lines

    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    raw = sd.get("items") if isinstance(sd.get("items"), list) else []
    for line in item_lines(sd):
        if str(line.ref) == str(item_ref):
            try:
                return to_fraction(item_spec_w300_value(raw[line.index]))
            except (ValueError, TypeError, ArithmeticError):
                return None
    return None


def check_zero_units_amount(db, values: dict[str, Any]) -> Optional[str]:
    """품목 금액 직접 고침(``ITEM`` · ``AMOUNT``)인데 그 품목 자수가 0 이면 400 글. 품목을 못 찾으면 막지 않는다."""
    if values.get("kind") != "OVERRIDE" or values.get("override_target") != "ITEM" \
            or values.get("override_mode") != "AMOUNT" or values.get("order_id") is None:
        return None
    order = db.get(Order, values["order_id"])
    units = None if order is None else item_units_of(order, values.get("item_ref") or "")
    return _ZERO_MSG if units is not None and units == 0 else None
