"""완료 화면에 띄울 '미완료로 다녀온 날' 줄을 만든다: 일부 제품만 끝낸 날과 시공하러 갔다 못 한 날.

주문의 지금 상태와 상관없이 기록이 남은 날마다 한 줄이다.

- 일부만 끝낸 날: ``OrderConstructionAttempt`` 의 VISITED 줄 하나 = 한 줄. 날짜는 ``evidence.visit.date``,
  사진은 그 방문에 봉인된 ``evidence``(전 · 후 · 서명) 첨부.
- 못 한 날: ``construction_fail_history`` 항목 하나 = 한 줄. 날짜는 ``failed_at``(KST), 사진은 사유가 같은
  REWORKED 줄의 봉인 ``evidence``. [시공 시작] 없이 불가를 누르면 봉인 줄이 없어서, 그날 올린 시공 사진 가운데
  다른 방문에 봉인되지 않은 것으로 대신한다.
- 재시공을 접수하고 끝난 날 · 재시공하러 다시 가서 끝낸 날(``redone``): 재시공 기록에서 한 줄씩(``remake_days``).
- 그날 다녀온 기사는 나중에 다른 기사로 바뀌어도 자기 줄을 계속 본다(``wide_query`` · ``own_names``).

읽기는 주문 · 방문 줄 · 첨부를 묶음마다 한 번씩만 한다(줄마다 쿼리 없음).
"""
from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy import func, or_

from foms.areas.completion.service import as_visits as av
from foms.areas.completion.service import feed
from foms.areas.completion.service.remake_days import REMAKE_KEY, remake_days
from foms.services.erp_display import _ensure_dict
from foms.services.orders.construction_visit import VISITED_STATUS, names_for_uids
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.remaining_work import products_left_on
from models import Order, OrderAttachment, OrderConstructionAttempt

__all__ = ["REWORKED_STATUS", "FAIL_HISTORY_KEY", "FAIL_LABELS", "load_work_days"]

REWORKED_STATUS = "REWORKED"
FAIL_HISTORY_KEY = "construction_fail_history"
# 시공 불가 사유 이름(foms/api/construction/orders.py ``_REWORK_LABELS`` 와 같은 말).
FAIL_LABELS = {"drawing_error": "도면 오류", "measurement_error": "실측 오류", "product_defect": "제품 불량", "site_issue": "현장 문제"}


def _evidence_ids(evidence: Any) -> list[int]:
    """봉인된 증빙 묶음의 첨부 id(전 → 후 → 서명 순, 겹침 없이)."""
    if not isinstance(evidence, dict):
        return []
    raw = list(evidence.get("before") or []) + list(evidence.get("after") or []) + [evidence.get("signature_att_id")]
    out: list[int] = []
    for value in raw:
        try:
            att_id = int(value)
        except (TypeError, ValueError):
            continue
        if att_id not in out:
            out.append(att_id)
    return out


def _fail_entries_in_period(history: Any, period: str, today: datetime.date) -> list[dict[str, Any]]:
    """못 한 날 기록 가운데 그 기간에 드는 것(못 읽는 항목은 뺀다)."""
    if isinstance(history, str):
        history = av.parse_json(history)
    if not isinstance(history, list):
        return []
    return [e for e in history if isinstance(e, dict) and av.kst_parts(e.get("failed_at"))[0]
            and av.in_period(av.kst_parts(e.get("failed_at"))[0], period, today)]


def _period_attempts(db: Any, scope_ids: Any, period: str, today: datetime.date, names: set[str] | None = None) -> list[Any]:
    """기간 언저리의 일부만 끝낸 방문 줄(날짜는 KST 로 다시 거른다 — 여기서는 하루 넉넉히)."""
    q = db.query(OrderConstructionAttempt).filter(OrderConstructionAttempt.status == VISITED_STATUS,
                                                  OrderConstructionAttempt.order_id.in_(scope_ids))
    if names:
        q = q.filter(func.lower(OrderConstructionAttempt.completed_by).in_(sorted(names)))
    edge = datetime.datetime.combine(datetime.date.fromisoformat(feed.recent_cutoff_iso(today)), datetime.time())
    if period == "recent":
        q = q.filter(OrderConstructionAttempt.completed_at >= edge - datetime.timedelta(days=1))
    elif period == "older":
        q = q.filter(OrderConstructionAttempt.completed_at < edge + datetime.timedelta(days=1))
    return q.all()


def _visit_day(attempt: Any) -> tuple[str, str]:
    """방문 줄의 (날짜, 시각): 날짜는 봉인 때 적은 시공일, 없으면 닫은 시각의 KST 날짜."""
    day, clock = av.kst_parts(attempt.completed_at)
    visit = (attempt.evidence or {}).get("visit") if isinstance(attempt.evidence, dict) else None
    if isinstance(visit, dict) and visit.get("date"):
        day = str(visit["date"])[:10]
    return day, clock


def _base_row(order: Any, sd: dict[str, Any], key: str, day: str, clock: str) -> dict[str, Any]:
    """줄마다 같은 칸: 주문 번호 · 손님 · 날짜 · 담당. 사진 칸은 비워 둔다."""
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    return {"id": f"wd-{order.id}-{key}", "order_id": order.id, "order_no": f"#{order.id}",
            "customer_name": str(customer.get("name") or order.customer_name or ""), "visit_date": day, "visit_time": clock,
            "manager_name": manager_label_from_parties(parties) or "", "photo_count": 0, "photos": []}


def _partial_row(order: Any, sd: dict[str, Any], attempt: Any) -> dict[str, Any]:
    """일부만 끝낸 날 줄 — 적은 말은 그날 끝낸 제품 이름."""
    day, clock = _visit_day(attempt)
    visit = (attempt.evidence or {}).get("visit") or {}
    uids = [str(uid) for uid in visit.get("item_uids") or []] if isinstance(visit, dict) else []
    row = _base_row(order, sd, f"v{attempt.id}", day, clock)
    row.update({"kind": "partial", "installer": str(attempt.completed_by or ""),
                "note": ", ".join(names_for_uids(sd, uids)), "remaining": ", ".join(products_left_on(sd, day, uids)),
                "_att_ids": _evidence_ids(attempt.evidence)})
    return row


def _fail_row(order: Any, sd: dict[str, Any], entry: dict[str, Any], attempt: Any) -> dict[str, Any]:
    """못 한 날 줄 — 적은 말은 사유와 자세한 글."""
    day, clock = av.kst_parts(entry.get("failed_at"))
    label = FAIL_LABELS.get(str(entry.get("reason") or ""), str(entry.get("reason") or ""))
    row = _base_row(order, sd, f"f{entry.get('id') or clock}", day, clock)
    row.update({"kind": "fail", "installer": str(entry.get("failed_by") or ""),
                "note": " · ".join(x for x in (label, str(entry.get("detail") or "").strip()) if x),
                "_att_ids": _evidence_ids(attempt.evidence) if attempt is not None else None})
    return row


def _remake_row(order: Any, sd: dict[str, Any], day: dict[str, Any], attempt: Any) -> dict[str, Any]:
    """재시공을 접수하고 끝난 날 줄 — 사진은 닫힌 방문의 봉인 사진(없으면 그날 올린 시공 사진)과 접수 사진."""
    row = _base_row(order, sd, day["key"], day["day"], day["clock"])
    row.update({"kind": day["kind"], "installer": day["installer"], "note": day["note"],
                **({"remaining": day["remaining"]} if day.get("remaining") else {}),
                "_att_ids": _evidence_ids(attempt.evidence) if attempt is not None else None, "_more_ids": day["photo_ids"]})
    return row


def _closing_attempt(day: dict[str, Any], attempts: list[Any]) -> Any:
    """재시공 건을 닫은 [시공 완료]의 방문 줄 — 닫은 시각 하루 안에서 가장 가까운 COMPLETED 줄."""
    try:
        closed = datetime.datetime.fromisoformat(day["closed_at"])
    except ValueError:
        return None
    near = [(abs(a.completed_at - closed), a) for a in attempts if a.completed_at is not None and a.status == "COMPLETED"]
    near = [pair for pair in near if pair[0] < datetime.timedelta(days=1)]
    return min(near, key=lambda pair: pair[0])[1] if near else None


def _match_attempt(entry: dict[str, Any], reworked: list[Any], used: set[str]) -> Any:
    """못 한 날 기록과 같은 사유 · 그 전에 시작한 봉인 줄 가운데 가장 늦은 것(한 번만 쓴다)."""
    failed = str(entry.get("failed_at") or "")
    hits = [a for a in reworked if a.id not in used and (a.fail_reason or "") == (entry.get("reason") or "")
            and (a.started_at is None or a.started_at.isoformat() <= failed)]
    if not hits:
        return None
    pick = max(hits, key=lambda a: (a.started_at or a.created_at or datetime.datetime.min))
    used.add(pick.id)
    return pick


def _fill_photos(db: Any, rows: list[dict[str, Any]], sealed: dict[int, set[int]], view_url: Any) -> None:
    """줄마다 사진을 채운다 — 시공 첨부를 주문 묶음으로 한 번만 읽는다."""
    order_ids = sorted({r["order_id"] for r in rows})
    if not order_ids:
        return
    atts = (db.query(OrderAttachment)
            .filter(OrderAttachment.order_id.in_(order_ids), OrderAttachment.category == "construction",
                    OrderAttachment.deleted_at.is_(None))
            .order_by(OrderAttachment.id.asc()).all())
    by_id = {a.id: a for a in atts}
    for r in rows:
        ids, more = r.pop("_att_ids"), r.pop("_more_ids", [])
        if ids is None:  # 봉인 줄 없는 못 한 날: 그날 올렸고 다른 방문에 봉인되지 않은 시공 사진
            photos = [a for a in atts if a.order_id == r["order_id"] and a.id not in sealed.get(r["order_id"], set())
                      and av.kst_parts(a.created_at)[0] == r["visit_date"]]
        else:
            photos = [by_id[i] for i in ids if i in by_id]
        photos += [by_id[i] for i in dict.fromkeys(more) if i in by_id and by_id[i] not in photos
                   and by_id[i].order_id == r["order_id"]]
        r.update(av.photo_fields(photos, view_url))


def _attempts_seen_by(db: Any, scope_query: Any, wide_query: Any, own: set[str], period: str,
                      today: datetime.date) -> list[Any]:
    """범위 안의 방문 줄에, ``own`` 이 있으면 범위 밖에서 그 이름이 다녀온 방문 줄을 더한다."""
    attempts = _period_attempts(db, scope_query.with_entities(Order.id).statement, period, today)
    if own:
        seen = {a.id for a in attempts}
        attempts += [a for a in _period_attempts(db, wide_query.with_entities(Order.id).statement, period, today, own)
                     if a.id not in seen]
    return attempts


def _history_hits(db: Any, query: Any, period: str, today: datetime.date) -> tuple[set[int], set[int]]:
    """(그 기간에 못 한 날이 있는 주문 id, 재시공 기록이 있는 주문 id)."""
    fail_col, remake_col = Order.structured_data[FAIL_HISTORY_KEY], Order.structured_data[REMAKE_KEY]
    if db.get_bind().dialect.name == "postgresql":  # 못 한 날 · 재시공 기록이 있는 주문만 DB 가 먼저 거른다(느슨한 조건)
        query = query.filter(or_(fail_col.isnot(None), remake_col.isnot(None)))
    fail_ids: set[int] = set()
    remake_ids: set[int] = set()
    for oid, hist, remake in query.with_entities(Order.id, fail_col, remake_col).all():
        if _fail_entries_in_period(hist, period, today):
            fail_ids.add(oid)
        if remake:  # 날짜는 주문 시공일까지 봐야 정해진다 — 주문을 읽은 뒤 기간으로 거른다
            remake_ids.add(oid)
    return fail_ids, remake_ids


def _order_attempts(db: Any, orders: dict[int, Any]) -> list[Any]:
    """고른 주문들의 방문 줄 전부(일부만 끝냄 · 못 함 · 완료)."""
    if not orders:
        return []
    return (db.query(OrderConstructionAttempt)
            .filter(OrderConstructionAttempt.order_id.in_(sorted(orders)),
                    OrderConstructionAttempt.status.in_((VISITED_STATUS, REWORKED_STATUS, "COMPLETED"))).all())


def _remake_rows(orders: dict[int, Any], remake_ids: set[int], all_attempts: list[Any]) -> tuple[list[dict[str, Any]], set[str]]:
    """재시공 기록의 줄과, 그 줄로 이미 보이는 방문 줄 id('일부만 끝낸 날'로 한 번 더 만들지 않는다)."""
    rows: list[dict[str, Any]] = []
    by_attempt = {str(a.id): a for a in all_attempts}
    remade: set[str] = set()
    for oid in sorted(remake_ids & set(orders)):
        sd = _ensure_dict(orders[oid].structured_data)
        for day in remake_days(sd):  # 기간은 부른 쪽에서 줄마다 거른다
            remade.add(day["attempt_id"])
            attempt = (_closing_attempt(day, [a for a in all_attempts if a.order_id == oid]) if day["kind"] == "redone"
                       else by_attempt.get(day["attempt_id"]))
            rows.append(_remake_row(orders[oid], sd, day, attempt))
    return rows, remade


def _fail_rows(orders: dict[int, Any], fail_ids: set[int], all_attempts: list[Any], period: str,
               today: datetime.date) -> list[dict[str, Any]]:
    """못 한 날 기록의 줄. 봉인 줄 하나는 기록 하나에만 짝지어진다."""
    rows: list[dict[str, Any]] = []
    for oid in sorted(fail_ids & set(orders)):
        sd = _ensure_dict(orders[oid].structured_data)
        reworked = [a for a in all_attempts if a.order_id == oid and a.status == REWORKED_STATUS]
        used: set[str] = set()
        for entry in _fail_entries_in_period(sd.get(FAIL_HISTORY_KEY), period, today):
            rows.append(_fail_row(orders[oid], sd, entry, _match_attempt(entry, reworked, used)))
    return rows


def _own_rows_only(rows: list[dict[str, Any]], orders: dict[int, Any], keep: Any, own: set[str]) -> list[dict[str, Any]]:
    """다른 기사에게 넘어간 주문은 ``own`` 이 다녀온 줄만 남긴다."""
    kept = {oid for oid, order in orders.items() if keep(order)}
    return [r for r in rows if r["order_id"] in kept
            or own & {n.strip().lower() for n in r["installer"].split(av.NAME_JOIN)}]


def load_work_days(db: Any, scope_query: Any, *, today: datetime.date, period: str = "", focus_order_id: int | None = None,
                   query_text: str = "", view_url: Any = None, keep: Any = None,
                   wide_query: Any = None, own_names: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """기간 안의 '미완료로 다녀온 날' 줄(날짜 늦은 순). ``scope_query`` 는 사람 · 협력사 범위를 건 주문 조회,
    ``keep(order)`` 는 줄을 보여 줄지 마지막으로 거르는 함수(자기 것만 규칙).

    ``own_names`` 를 주면 지금은 다른 기사에게 넘어간 주문도 ``wide_query``(사람 범위 없는 조회)에서 찾아, 그 이름이
    다녀온 줄만 더 보여 준다."""
    own = {n.strip().lower() for n in own_names if n and n.strip()} if wide_query is not None else set()
    if focus_order_id:
        scope_query = scope_query.filter(Order.id == focus_order_id)
        wide_query = wide_query.filter(Order.id == focus_order_id) if own else None
    attempts = _attempts_seen_by(db, scope_query, wide_query, own, period, today)
    fail_ids, remake_ids = _history_hits(db, wide_query if own else scope_query, period, today)
    hit_ids = fail_ids | remake_ids | {a.order_id for a in attempts}
    if not hit_ids:
        return []
    orders = {o.id: o for o in db.query(Order).filter(Order.id.in_(sorted(hit_ids))).all()
              if keep is None or own or keep(o)}
    all_attempts = _order_attempts(db, orders)
    sealed: dict[int, set[int]] = {}
    for a in all_attempts:
        sealed.setdefault(a.order_id, set()).update(_evidence_ids(a.evidence))
    rows, remade = _remake_rows(orders, remake_ids, all_attempts)
    for a in attempts:
        if a.order_id in orders and str(a.id) not in remade:
            rows.append(_partial_row(orders[a.order_id], _ensure_dict(orders[a.order_id].structured_data), a))
    rows += _fail_rows(orders, fail_ids, all_attempts, period, today)
    if own and keep is not None:
        rows = _own_rows_only(rows, orders, keep, own)
    needle = (query_text or "").strip().lower()
    rows = [r for r in rows if r["visit_date"] and av.in_period(r["visit_date"], period, today)
            and (not needle or needle in f"{r['customer_name']} {r['order_id']}".lower())]
    _fill_photos(db, rows, sealed, view_url or (lambda key: key))
    rows.sort(key=lambda r: (r["visit_date"], r["visit_time"], r["id"]), reverse=True)
    return rows
