"""함께 시공한 사람들의 줄을 한 번에 넣는다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.crew_pay.queries.overrides import _live_overrides
from foms.areas.crew_pay.service.entries import EntryError, _lock_then_check_month, create_entry, parse_entry
from foms.areas.crew_pay.service.co_freight import freight_group
from foms.areas.crew_pay.service.entry_inputs import entries_to_inputs
from foms.areas.crew_pay.service.lines import build_lines
from foms.areas.crew_pay.schemas.worker_key import norm_name
from foms.areas.crew_pay.service import month_view as mv
from models import InstallerPayEntry, Order

TOGETHER = ("FIRST", "ALL", "ONE")

_CHOOSE_MSG = ("같이 시공한 분 줄을 그사이 누가 먼저 고쳤습니다. 화면을 새로 고친 뒤 '똑같이' 넣을지 '이 사람만' 넣을지 "
               "골라 주세요.")


def group_of(db, values: dict[str, Any], settings: dict[str, Any]) -> list[tuple[str, Optional[int]]]:
    """그 (날, 주문, 품목)을 맡은 우리 기사님 → ``[(지금 이름, 자동 금액)]`` (계산 순서). 못 찾으면 빈 목록."""
    order = db.get(Order, values["order_id"])
    if order is None:
        return []
    day = values["work_date"]
    month = day.strftime("%Y-%m")
    roster = mv.roster_from_settings(mv._default_shipment_settings() or {}, settings)
    first, last = mv.month_bounds(month)
    entries = (db.query(InstallerPayEntry)
               .filter(InstallerPayEntry.order_id == order.id, InstallerPayEntry.voided_at.is_(None),
                       InstallerPayEntry.work_date >= first, InstallerPayEntry.work_date <= last)
               .order_by(InstallerPayEntry.id).all())
    inputs = entries_to_inputs(entries, canon=roster.canon)
    lines = build_lines(month, mv.orders_from_rows([order], roster.separate), roster=roster, config=settings,
                        overrides=inputs["overrides"], dismissals=inputs["dismissals"],
                        worker_picks=inputs["worker_picks"], category_picks=inputs["category_picks"])
    key = (day.isoformat(), order.id, str(values["item_ref"]))
    out: dict[str, tuple[str, Optional[int]]] = {}
    for ln in lines.product_lines:
        if (ln.day, ln.order_id, str(ln.item_ref)) == key:
            out.setdefault(norm_name(ln.worker), (ln.worker, ln.auto_amount))
    for p in lines.pending:
        if (p.day, p.order_id, str(p.item_ref)) == key:
            out.setdefault(p.worker_key, (lines.names.get(p.worker_key) or p.worker_key, None))
    return list(out.values())


def create_entries(db, payload: Any, *, actor_user_id: int) -> list[tuple[InstallerPayEntry, Optional[InstallerPayEntry]]]:
    """줄 입력을 넣는다 → ``[(새 행, 무효로 돌린 앞 행 또는 None)]`` — 첫 쌍이 고친 그 사람 것. 커밋은 부르는 쪽."""
    together = str(payload.get("together") or "").strip().upper() if isinstance(payload, dict) else ""
    if not together:
        return [create_entry(db, payload, actor_user_id=actor_user_id)]
    if together not in TOGETHER:
        raise EntryError("같이 시공한 분 줄을 어떻게 고칠지 다시 골라 주세요.")
    single = {k: v for k, v in payload.items() if k != "together"}
    values = parse_entry(single)
    if values["kind"] != "OVERRIDE" or values.get("override_target") not in ("ITEM", "FREIGHT") or together == "ONE":
        return [create_entry(db, single, actor_user_id=actor_user_id)]
    settings = _lock_then_check_month(db, values["work_date"])   # 묶음 읽기도 잠금 안에서(마감과 같은 차례)
    canon = mv.roster_from_settings(mv._default_shipment_settings() or {}, settings).canon
    me = norm_name(canon(values["worker_name"]))
    if values["override_target"] == "FREIGHT":
        day = values["work_date"].isoformat()
        mates = freight_group(mv.month_view(db, day[:7], day=day)["people"], day, me)
        group = [(mate.worker, mate.auto) for mate in mates]
        live = {norm_name(mate.worker): mate.entry_id for mate in mates if mate.entry_id}
    else:
        group = group_of(db, values, settings)
        live = _live_overrides(db, values, [norm_name(name) for name, _auto in group])
    if len(group) < 2 or me not in [norm_name(name) for name, _auto in group]:
        return [create_entry(db, single, actor_user_id=actor_user_id)]
    if together == "FIRST" and live:
        raise EntryError(_CHOOSE_MSG, 409)
    group.sort(key=lambda g: norm_name(g[0]) != me)   # 고친 사람 먼저
    out = []
    for name, auto in group:
        mine = norm_name(name) == me
        row = {**single, "worker_name": values["worker_name"] if mine else name,
               "auto_amount": single.get("auto_amount") if mine else auto, "replaces": live.get(norm_name(name))}
        out.append(create_entry(db, row, actor_user_id=actor_user_id))
    return out
