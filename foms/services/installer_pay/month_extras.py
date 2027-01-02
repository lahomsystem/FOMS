"""설치 시공비 — 달 화면 사전에 덧붙이는 칸(사무실 내역 창 · 거르기용, 설계서 §5.3.2).

:mod:`month_view` 가 셈을 마친 사람 사전에 아래 칸을 붙인다. 셈 규칙과 확인 끝 지문(:func:`statements.person_fingerprint`
는 정해 둔 칸만 읽는다)은 바꾸지 않는다 — 여기서는 이미 셈한 값을 모아 보이기만 한다.

- 줄 · AS 줄: ``customer_name`` · ``address``(폰 명세서 · 엑셀은 읽지 않는다), ``total``(그 줄 시공비 + 추가 + 운임),
  ``extra_entry_ids``(``total`` 에 넣은 추가 기록). 제품 줄은 ``override_record``(직접 고친 기록, 없으면 None) ·
  ``worker_pick_record``(시공자 바꾼 기록) · ``category_pick_record``(분류 정한 기록), AS 줄은 ``record``(AS 확정 기록).
- 날: ``total``(그날 합계에 드는 돈 — 사람 합계의 시공비 · 추가 · 운임과 같은 규칙), ``fill_override_record`` ·
  ``freight_override_record``, ``extras[]`` 마다 ``label`` · ``qty`` · ``created_by`` · ``created_at``.
- 고친 기록 · 추가 기록의 꼴: ``{"reason", "created_by", "created_at"}`` — 누른 사람 이름, 한국 시각 ``YYYY-MM-DD HH:MM``.
- 사람: ``cleared[]`` — 시공자 칸에 그 사람이 적혔는데 담당자가 시공자를 지워 시공비에서 뺀 품목(되돌리기용, 지문 밖).
  각 품목에는 ``record``(뺀 기록)가 붙는다. 기록은 줄 입력 종류를 가리지 않고 그 달 무효 아닌 입력 전부에서 읽는다(:func:`entry_meta`).

줄 ``total`` 나누기(시안 내역 창과 같다): 그날 첫 줄(제품 줄이 있으면 첫 제품 줄, 없으면 첫 AS 줄)이 5자 채움 · 운임과
어느 줄에도 못 붙는 추가를 맡는다. 추가는 주문 · 품목이 맞는 줄, 주문만 맞으면 그 주문의 첫 줄에 붙는다. 그날 줄
``total`` 의 합은 날 ``total`` 과 같다.

마감한 달 사본에 이 칸이 없으면(옛 사본) 돌려줄 때 같은 함수로 채운다 — 사본 JSON 은 제자리에서 고치지 않는다.
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any, Iterable, Mapping, Optional

from foms.services.datetime_kst import format_datetime_kst
from foms.services.geocode_helpers import extract_address_from_order
from foms.services.installer_pay.classify import price_version
from foms.services.installer_pay.co_freight import mark_freight_mates
from foms.services.installer_pay.entry_inputs import split_info
from foms.services.installer_pay.manual_lines import day_manuals, manual_money
from foms.services.installer_pay.names import norm_name
from foms.services.installer_pay.pending import pending_by_day, pending_dicts
from models import InstallerPayEntry, Order, User

__all__ = ["NO_CUSTOMER", "STATUS_ALL", "STATUS_DONE", "STATUS_FILTERS", "STATUS_NOT_DONE", "decorate_people", "entry_meta",
           "entries_with_names", "fill_snapshot", "mark_co_workers", "order_info", "status_filter", "with_order_info"]

#: 시공 끝 거르기(``status``) — 전체 · 끝남만 · 끝 누르지 않음만(시안 '시공 끝' 고르기).
STATUS_ALL, STATUS_DONE, STATUS_NOT_DONE = "all", "done", "notdone"
STATUS_FILTERS = (STATUS_ALL, STATUS_DONE, STATUS_NOT_DONE)
#: 줄에 싣는 고객 칸(사무실 내역 창 전용).
_CUSTOMER_KEYS = ("customer_name", "address")
NO_CUSTOMER: Mapping[str, str] = {"customer_name": "", "address": ""}
_RECORD_KEYS = ("reason", "created_by", "created_at")

EntryMeta = Mapping[int, Mapping[str, Any]]


# --------------------------------------------------------------------------- #
# 읽기
# --------------------------------------------------------------------------- #
def order_info(order: Any) -> dict[str, str]:
    """주문 행 → 줄에 실을 고객 이름 · 현장 주소(출고 화면과 같은 주소 고르기)."""
    return {"customer_name": str(order.customer_name or "").strip(), "address": extract_address_from_order(order)}


def addresses_of(orders: Any) -> dict[int, str]:
    """``{주문 번호: 현장 주소}`` — 지역 운임표가 현장을 맞출 때 쓴다(:func:`order_info` 와 같은 주소)."""
    return {o.id: extract_address_from_order(o) for o in orders}


def with_order_info(db: Any, found: dict[str, Any]) -> dict[str, Any]:
    """확인 필요 묶음(:func:`issues.collect_issues`)의 건마다 주문 고객 이름 · 현장 주소를 붙인다(카드 머리 줄, 쿼리 한 번)."""
    ids = {int(it["order_id"]) for k in found.get("kinds", []) for it in k["items"] if it.get("order_id")}
    info = {o.id: order_info(o) for o in db.query(Order).filter(Order.id.in_(ids)).all()} if ids else {}
    for k in found.get("kinds", []):
        for it in k["items"]:
            it.update(info.get(int(it.get("order_id") or 0), NO_CUSTOMER))
    return found


def entries_with_names(query: Any) -> tuple[list, dict[int, str]]:
    """줄 입력 쿼리에 누른 사람 이름을 붙여 한 번에 읽는다(쿼리 수는 그대로) → ``(입력 행들, {입력 id: 이름})``."""
    rows = query.add_columns(User.name).outerjoin(User, User.id == InstallerPayEntry.created_by_user_id).all()
    return [r[0] for r in rows], {int(r[0].id): str(r[1] or "") for r in rows}


def _label(settings: Mapping[str, Any], day: str, key: Optional[str]) -> str:
    if not key:
        return ""
    items = price_version(settings, day).get("extras") if settings else None
    found = next((it for it in items if isinstance(it, Mapping) and str(it.get("key")) == str(key)),
                 None) if isinstance(items, list) else None
    return str((found or {}).get("label") or key)


def _qty(value: Any) -> Optional[float]:
    return None if value is None else float(value)


def entry_meta(entries: Iterable[Any], names: Mapping[int, str], settings: Mapping[str, Any]) -> dict[int, dict]:
    """입력 행 → ``{id: {reason, created_by, created_at, label, qty}}``(``label`` 은 그날 단가표의 추가 항목 이름)."""
    out: dict[int, dict] = {}
    for e in entries:
        day = e.work_date.isoformat() if e.work_date else ""
        out[int(e.id)] = {"reason": e.reason or "", "created_by": names.get(int(e.id), ""),
                          "created_at": format_datetime_kst(e.created_at, "%Y-%m-%d %H:%M") or "",
                          "label": _label(settings, day, e.extra_key), "qty": _qty(e.qty),
                          "extra_key": e.extra_key, "split": split_info(e)}
    return out


def _record(meta: EntryMeta, entry_id: Any) -> Optional[dict[str, Any]]:
    found = meta.get(entry_id) if entry_id is not None else None
    return None if found is None else {k: found[k] for k in _RECORD_KEYS}


# --------------------------------------------------------------------------- #
# 붙이기(순수)
# --------------------------------------------------------------------------- #
def _line_money(ln: Mapping[str, Any], *, is_as: bool) -> int:
    """합계에 드는 그 줄 돈(:func:`days.person_totals` 와 같은 규칙 — 확인 필요 줄 · 안 간 AS 줄은 0)."""
    if ln.get("checks") or ln.get("amount") is None or (is_as and ln.get("absent")):
        return 0
    return int(ln["amount"])


def _extra_target(extra: Mapping[str, Any], rows: list[tuple[dict, bool]]) -> Optional[dict]:
    """추가가 붙는 줄 — 주문 · 품목이 맞는 제품 줄, 없으면 그 주문의 첫 줄. 둘 다 없으면 None(그날 첫 줄이 맡는 추가)."""
    oid, ref = extra.get("order_id"), extra.get("item_ref")
    if oid is None:
        return None
    return next((x for x, is_as in rows if not is_as and x.get("order_id") == oid and ref
                 and x.get("item_ref") == ref), None) \
        or next((x for x, _ in rows if x.get("order_id") == oid), None)


def _with_totals(d: Mapping[str, Any]) -> dict[str, Any]:
    lines = [dict(x) for x in d.get("lines") or []]
    as_lines = [dict(x) for x in d.get("as_lines") or []]
    rows = [(x, False) for x in lines] + [(x, True) for x in as_lines]
    for x, is_as in rows:
        x["total"], x["extra_entry_ids"] = _line_money(x, is_as=is_as), []
    first = rows[0][0] if rows else None
    for extra in d.get("extras") or []:
        target = _extra_target(extra, rows) or first
        if target is not None:
            target["total"] += int(extra.get("amount") or 0)
            target["extra_entry_ids"].append(extra.get("entry_id"))
    if first is not None:
        first["total"] += int(d.get("fill") or 0) + int(d.get("freight") or 0)
    day_total = (sum(_line_money(x, is_as=a) for x, a in rows) + int(d.get("fill") or 0)
                 + int(d.get("freight") or 0) + int(d.get("extras_total") or 0) + manual_money(d))
    return {**d, "lines": lines, "as_lines": as_lines, "total": day_total}


def _with_records(d: Mapping[str, Any], meta: EntryMeta) -> dict[str, Any]:
    def extra(x: Mapping[str, Any]) -> dict[str, Any]:
        m = meta.get(x.get("entry_id")) or {}
        return {**x, "label": m.get("label", ""), "qty": m.get("qty"), "extra_key": m.get("extra_key"),
                "split": m.get("split"), "reason": m.get("reason", ""), "created_by": m.get("created_by", ""),
                "created_at": m.get("created_at", "")}

    def line(ln: Mapping[str, Any]) -> dict[str, Any]:
        return {**ln, "override_record": _record(meta, ln.get("override_entry_id")),
                "worker_pick_record": _record(meta, ln.get("worker_pick_entry_id")),
                "category_pick_record": _record(meta, ln.get("category_pick_entry_id"))}

    manuals = [{**m, "record": m.get("record") or _record(meta, m.get("id"))} for m in day_manuals(d)]
    return {**d, **({"manuals": manuals} if manuals else {}), "extras": [extra(x) for x in d.get("extras") or []],
            "lines": [line(ln) for ln in d.get("lines") or []],
            "as_lines": [{**a, "record": _record(meta, a.get("entry_id"))} for a in d.get("as_lines") or []],
            "fill_override_record": _record(meta, d.get("fill_entry_id")),
            "freight_override_record": _record(meta, d.get("freight_entry_id"))}


def _cleared_dict(c: Any, info: Mapping[int, Mapping[str, str]], meta: EntryMeta) -> dict[str, Any]:
    return {"day": c.day, "order_id": c.order_id, "item_ref": c.item_ref, "item_name": c.item_name,
            "item_units": c.item_units, "workers": list(c.workers), "entry_id": c.entry_id,
            "record": _record(meta, c.entry_id), **info.get(c.order_id, NO_CUSTOMER)}


def decorate_people(people: list[dict[str, Any]], meta: EntryMeta, *, cleared: Iterable[Any] = (),
                    info: Optional[Mapping[int, Mapping[str, str]]] = None, pending: Iterable[Any] = ()) -> None:
    """사람 사전들의 날마다 기록 · ``total`` 칸을 붙인다(날 · 줄 사전은 새로 만든다).

    ``cleared`` (:class:`~line_types.ClearedItem`)는 원래 시공자 칸에 적힌 사람마다 ``cleared`` 칸으로 싣는다 — 내역 창이
    '시공자 지움' 줄과 [되돌리기]를 그린다. ``info`` 는 주문마다 고객 칸. ``pending`` (:class:`~line_types.PendingItem`)은
    자수를 못 읽어 줄이 안 생긴 품목 — 날마다 ``pending`` 칸으로 싣는다(보이기만, 합계 · 확인 필요 셈과 무관)."""
    cleared = list(cleared or ())
    by_day = pending_by_day(pending or ())
    for p in people:
        wk = p.get("worker_key")
        p["days"] = [{**_with_totals(_with_records(d, meta)),
                      "pending": pending_dicts(by_day.get((wk, d.get("day")), []), info or {}, NO_CUSTOMER)}
                     for d in p.get("days") or []]
        p["cleared"] = [_cleared_dict(c, info or {}, meta) for c in cleared
                        if p.get("worker_key") in {norm_name(n) for n in c.workers}]
    mark_co_workers(people)
    mark_freight_mates(people)


def _before_split(units: list[Decimal]) -> Decimal:
    """몫들의 합. 몫은 둘째 자리까지라 셋이 나누면 17.49 처럼 모자란다. 다시 나눠 같은 몫이 되는 첫째 자리 수가 있으면 그 수다."""
    total = sum(units, Decimal(0))
    tenth = total.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    same = len(set(units)) == 1 and (tenth / len(units)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) == units[0]
    return tenth if same else total


def _mark_shared_units(members: list[tuple[Any, Optional[dict]]]) -> None:
    """자수를 고친 품목이면 줄마다 고친 뒤의 나누기 전 자수 ``shared_units`` 와 나눈 사람 수 ``shared_people`` 을 붙인다.

    ``item_units`` 는 주문의 자수라 고쳐도 그대로다. 자수를 모르는 사람이나 외주가 끼면 합을 알 수 없어 붙이지 않는다."""
    lines = [ln for _name, ln in members]
    if len(lines) < 2 or None in lines or not any(ln.get("units_overridden") for ln in lines) \
            or any(ln.get("with_outsource") for ln in lines):
        return
    units = [Decimal(str(ln.get("units") or 0)) for ln in lines]
    counted = [u for u in units if u > 0]
    if not counted:
        return
    whole = float(_before_split(counted))
    for ln in lines:
        ln["shared_units"], ln["shared_people"] = whole, len(counted)


def _item_groups(people: list[dict[str, Any]]) -> Iterable[list[tuple[Any, Optional[dict]]]]:
    """같은 날 · 주문 · 품목을 맡은 ``(이름, 줄)`` 묶음들. 자수를 못 읽은 분(``pending``)은 줄이 None 이다."""
    groups: dict[tuple, list[tuple[Any, Optional[dict]]]] = {}
    for p in people:
        for d in p.get("days") or []:
            for ln in d.get("lines") or []:
                groups.setdefault((d.get("day"), ln.get("order_id"), ln.get("item_ref")), []).append((p.get("worker"), ln))
            for x in d.get("pending") or []:
                groups.setdefault((d.get("day"), x.get("order_id"), x.get("item_ref")), []).append((p.get("worker"), None))
    return groups.values()


def mark_co_workers(people: list[dict[str, Any]]) -> None:
    """품목 줄마다 같은 날 · 주문 · 품목을 같이 맡은 다른 분 ``co_workers: [{worker, override_entry_id}]`` 를 붙인다.

    고치기 창이 '같이 시공한 분 줄도 똑같이 바뀝니다'(아무도 안 고침) · '똑같이 / 이 사람만' 고르기(누가 고침)를 가른다.
    거르기 전 달 전체로 센다. 자수를 못 읽은 분(``pending``)도 같이 맡은 사람으로 센다(고침 없음)."""
    for members in _item_groups(people):
        for _name, ln in members:
            if ln is not None:
                ln["co_workers"] = [{"worker": n, "override_entry_id": (x or {}).get("override_entry_id")}
                                    for n, x in members if x is not ln]
        _mark_shared_units(members)


# --------------------------------------------------------------------------- #
# 마감 사본 채우기 · 거르기
# --------------------------------------------------------------------------- #
def _all_lines(people: list[Mapping[str, Any]]) -> Iterable[Mapping[str, Any]]:
    for p in people:
        for d in p.get("days") or []:
            yield from d.get("lines") or []
            yield from d.get("as_lines") or []


def _missing_entry_ids(people: list[Mapping[str, Any]]) -> set[int]:
    ids: set[int] = set()
    for p in people:
        for d in p.get("days") or []:
            ids |= {x.get("entry_id") for x in d.get("extras") or [] if "label" not in x}
            ids |= {ln.get("override_entry_id") for ln in d.get("lines") or [] if "override_record" not in ln}
            for ln in d.get("lines") or []:
                if "worker_pick_record" not in ln:
                    ids |= {ln.get("worker_pick_entry_id"), ln.get("category_pick_entry_id")}
            ids |= {a.get("entry_id") for a in d.get("as_lines") or [] if "record" not in a}
            if "fill_override_record" not in d:
                ids |= {d.get("fill_entry_id"), d.get("freight_entry_id")}
    ids.discard(None)
    return ids


def fill_snapshot(db: Any, people: list[dict[str, Any]], settings: Mapping[str, Any]) -> None:
    """옛 마감 사본에 빠진 칸을 채운다 — 고객 칸은 주문을, 기록 칸은 입력 행을 빠진 것만 한 번씩 읽는다."""
    order_ids = {ln.get("order_id") for ln in _all_lines(people)
                 if ln.get("order_id") is not None and any(k not in ln for k in _CUSTOMER_KEYS)}
    info = {o.id: order_info(o) for o in db.query(Order).filter(Order.id.in_(sorted(order_ids))).all()} \
        if order_ids else {}
    entry_ids = _missing_entry_ids(people)
    meta: dict[int, dict] = {}
    if entry_ids:
        entries, names = entries_with_names(db.query(InstallerPayEntry).filter(
            InstallerPayEntry.id.in_(sorted(entry_ids))))
        meta = entry_meta(entries, names, settings)

    def filled(ln: Mapping[str, Any]) -> dict[str, Any]:
        return {**info.get(ln.get("order_id"), NO_CUSTOMER), **ln}

    def keep(saved: list, made: list) -> list:   # 사본에 이미 있는 칸이 이긴다
        return [{**m, **s} for s, m in zip(saved, made)]

    for p in people:
        days = []
        for d in p.get("days") or []:
            d = {**d, "lines": [filled(ln) for ln in d.get("lines") or []],
                 "as_lines": [filled(a) for a in d.get("as_lines") or []]}
            made = _with_records(d, meta)
            d = {**made, **d, "extras": keep(d.get("extras") or [], made["extras"]),
                 "lines": keep(d["lines"], made["lines"]), "as_lines": keep(d["as_lines"], made["as_lines"])}
            if "total" not in d:
                d = _with_totals(d)
            days.append(d)
        p["days"] = days
    for members in _item_groups(people):   # 모두 사본에 있을 때만 — 빠진 분이 있으면 합이 틀린다
        if all(ln is not None and "shared_units" not in ln and len(ln.get("co_workers") or []) + 1 == len(members)
               for _name, ln in members):
            _mark_shared_units(members)


def _kept_day(d: Mapping[str, Any], lines: list[Mapping[str, Any]]) -> dict[str, Any]:
    """거른 뒤 남은 줄로 그날 합계를 다시 맞춘다. 걸러진 줄에 붙던 추가는 뺀다. 그날 첫 줄이 맡던 5자 채움 · 운임 ·
    어느 줄에도 못 붙는 추가는 남은 줄 가운데 첫 줄이 맡는다(:func:`_with_totals` 와 같은 나누기)."""
    rows = [(x, False) for x in d.get("lines") or []] + [(x, True) for x in d.get("as_lines") or []]
    kept_ids = {id(x) for x in lines}
    extras = [e for e in d.get("extras") or [] if (t := _extra_target(e, rows)) is None or id(t) in kept_ids]
    gone = sum(int(e.get("amount") or 0) for e in d.get("extras") or []) - sum(int(e.get("amount") or 0)
                                                                               for e in extras)
    out = {**d, "lines": lines, "as_lines": [], "extras": extras, "extras_total": int(d.get("extras_total") or 0) - gone}
    if not lines:   # 직접 넣은 줄만 남은 날 — 걸러진 품목 줄이 맡던 채움 · 운임 · 추가는 같이 뺀다
        out.update(fill=None, freight=None, extras=[], extras_total=0)
    return _with_totals(out)


def status_filter(people: list[dict[str, Any]], status: Optional[str]) -> list[dict[str, Any]]:
    """시공 끝 거르기 — 제품 줄의 ``done`` 으로 고른다. 남은 줄이 없는 날 · 사람은 뺀다. AS 줄은 '시공 끝'이 없으니
    전체일 때만 보인다. 직접 넣은 줄은 이미 한 일을 적은 것이라 '끝남만'에도 보인다. 사람 합계 · 채움 · 운임 값은 달 전체 셈 그대로 두고, 날 ``total`` · ``extras`` ·
    ``extras_total`` 과 줄 ``total`` 만 남은 줄로 다시 맞춘다(:func:`_kept_day`)."""
    if not status or status == STATUS_ALL:
        return people
    want = status == STATUS_DONE
    kept = []
    for p in people:
        days = []
        for d in p.get("days") or []:
            lines = [ln for ln in d.get("lines") or [] if bool(ln.get("done")) == want]
            d = d if want else {k: v for k, v in d.items() if k != "manuals"}
            if lines or d.get("manuals"):
                days.append(_kept_day(d, lines))
        if days:
            kept.append({**p, "days": days})
    return kept
