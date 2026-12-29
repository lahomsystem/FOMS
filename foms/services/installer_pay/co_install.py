"""설치 시공비 — 같이 시공한 품목 줄 고치기(2026-12-15 사장님 결정).

"공동 시공은 1명만 수정 하면 공동시공한 전부 1/n으로 다 같이 넣고, 이 후 개개인 별도로 수정 가능 하게" ·
"이후 고칠 때는 똑같이 넣을지, 단독으로 넣을지 물어보기".

같은 날 · 같은 주문 · 같은 품목(``item_ref``)을 우리 기사님 여럿이 나눠 맡은 줄을 **공동 시공 묶음**이라 한다. 묶음은 화면이
보낸 이름을 믿지 않고 서버가 그 주문 하나를 그달 규칙(:func:`~lines.build_lines` — 정해 둔 시공자 · 별명 · 외주 빼기까지)으로
다시 셈해 찾는다. 품목 줄과 '자수를 못 읽음'(자수 0) 품목의 사람을 함께 센다.

품목 직접 고침(``OVERRIDE`` · ``ITEM``)에 ``together`` 가 붙어 오면:

- ``FIRST`` — 화면은 묶음에서 아무도 안 고쳤다고 본다. 서버도 그렇면 묶음 모두의 이름으로 같은 고침을 하나씩 넣는다
  (단가 · 자수면 단가 · 자수가 같고, 금액 직접이면 같은 금액 — 나눈 몫 자수는 모두 같다). 그사이 누가 고쳤으면 409(새로 고친
  뒤 고르게).
- ``ALL`` — 묶음 모두의 살아 있는 고침을 무효로 돌리고 같은 고침을 새로 넣는다(앞 고침 번호는 서버가 찾는다).
- ``ONE`` — 이 사람만(지금까지와 같다, ``replaces`` 그대로).

하루 운임 고침(``OVERRIDE`` · ``FREIGHT``)도 같은 규칙으로 넣는다 — 묶음은 :mod:`co_freight` 가 찾는다(2026-12-29 사장님).

``together`` 가 없거나 묶음이 한 사람이거나 고치는 사람이 묶음에 없으면 지금까지와 같은 한 건 넣기다(확인 필요 화면의 자수
넣기처럼 사람마다 따로 보내는 길이 그대로 돈다). 모든 행은 한 트랜잭션 — 하나라도 거절되면 부르는 쪽이 통째로 롤백한다.
커밋하지 않는다.
"""
from __future__ import annotations

from typing import Any, Optional

from foms.services.installer_pay import month_view as mv   # 출고 설정 읽기 — 시험이 mv 쪽을 바꿔 끼운다
from foms.services.installer_pay.entries import EntryError, _lock_then_check_month, create_entry, parse_entry
from foms.services.installer_pay.co_freight import freight_group
from foms.services.installer_pay.entry_inputs import entries_to_inputs
from foms.services.installer_pay.lines import build_lines
from foms.services.installer_pay.names import norm_name
from models import InstallerPayEntry, Order

__all__ = ["TOGETHER", "create_entries", "group_of"]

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


def _live_overrides(db, values: dict[str, Any], keys: list[str]) -> dict[str, int]:
    """묶음 사람들의 살아 있는 그 품목 직접 고침 → ``{기사 열쇠: 입력 번호}``."""
    E = InstallerPayEntry
    rows = (db.query(E.id, E.worker_key)
            .filter(E.kind == "OVERRIDE", E.override_target == "ITEM", E.voided_at.is_(None),
                    E.work_date == values["work_date"], E.order_id == values["order_id"],
                    E.item_ref == values["item_ref"], E.worker_key.in_(keys))
            .all())
    return {str(r.worker_key): int(r.id) for r in rows}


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
