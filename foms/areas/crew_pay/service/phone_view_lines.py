"""기사님 폰 화면의 날짜별 줄을 만든다."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.service.days import DEFAULT_MIN_DAY_UNITS
from foms.areas.crew_pay.service.manual_lines import day_manuals, manual_units

KIND_ITEM, KIND_FILL, KIND_AS, KIND_REMAKE, KIND_FREIGHT, KIND_EXTRA = "item", "fill", "as", "remake", "freight", "extra"
KIND_MANUAL = "manual"   # 회계팀이 직접 넣은 줄
HOLD_WON = "금액 정하는 중"
HOLD_META = "사무실이 금액을 정하는 중입니다"
_WEEKDAYS = "월화수목금토일"
_HOLD_WORD = {KIND_REMAKE: "재시공", KIND_AS: "AS"}


# --------------------------------------------------------------------------
# 글 도우미
# --------------------------------------------------------------------------
def to_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def digits(value: Any) -> str:
    """``1234567`` → ``"1,234,567"`` (맨 위 큰 숫자 — '원' 은 화면이 작은 글로 붙인다)."""
    number = to_int(value)
    return f"{'−' if number < 0 else ''}{abs(number):,}"


def won(value: Any) -> str:
    return f"{digits(value)}원"


def minus_won(value: Any) -> str:
    """세금 · 가불 줄의 금액 글 ``− 87,000원``. 기호 뒤를 한 칸 띄운다."""
    return f"− {abs(to_int(value)):,}원"


def signed_won(value: Any) -> str:
    number = to_int(value)
    if number < 0:
        return minus_won(number)
    return f"+ {number:,}원" if number > 0 else "0원"


def _dec(value: Any) -> Decimal:
    try:
        return Decimal(str(value)) if value not in (None, "") else Decimal(0)
    except (InvalidOperation, ValueError):
        return Decimal(0)


def units_text(value: Any) -> str:
    """자수 글. 소수 한 자리로 적는다(``4.5자`` · ``5.0자``). 없으면 빈 글."""
    if value in (None, ""):
        return ""
    return f"{_dec(value):.1f}자"


def floor_text(value: Any) -> str:
    """최소 자수 글 — ``5`` → ``5자``, ``4.5`` → ``4.5자`` (줄 이름 '5자까지 채움')."""
    text = f"{_dec(value):.2f}".rstrip("0").rstrip(".")
    return f"{text}자"


def order_no(order_id: Any) -> str:
    return f"주문 {order_id}" if order_id not in (None, "") else ""


def day_parts(day: Any) -> tuple[str, str, str]:
    """날짜 글자를 ``("05", "3월 수", "3/5")`` 꼴로 나눈다. 못 읽으면 빈 글."""
    text = str(day or "")
    try:
        when = date(int(text[:4]), int(text[5:7]), int(text[8:10]))
    except (TypeError, ValueError):
        return "", "", text
    return f"{when.day:02d}", f"{when.month}월 {_WEEKDAYS[when.weekday()]}", f"{when.month}/{when.day}"


# --------------------------------------------------------------------------
# 줄
# --------------------------------------------------------------------------
def counted(line: Mapping[str, Any]) -> bool:
    """합계에 든 줄인가(확인 필요가 걸렸거나 금액이 없는 줄은 돈에 들지 않는다)."""
    return line.get("amount") is not None and not line.get("checks")


def edit_cell(edit: Any) -> Optional[dict[str, str]]:
    """회계팀이 고친 내역 — ``{"change": "50,000원 → 60,000원", "reason": 까닭}``. 고치지 않은 줄은 None."""
    if not isinstance(edit, Mapping):
        return None
    before, after = edit.get("before"), to_int(edit.get("after"))
    changed = before is not None and to_int(before) != after
    return {"change": f"{won(before)} → {won(after)}" if changed else "", "reason": str(edit.get("reason") or "")}


def _is_shown(amount: Any, edit: Any) -> bool:
    """운임 · 채움 줄을 보일지. 회계팀이 0원으로 고친 날도 까닭을 볼 수 있게 줄을 남긴다."""
    return bool(to_int(amount) or (isinstance(edit, Mapping) and to_int(edit.get("before"))))


def _line(day: str, kind: str, name: str, amount: Any, *, order_id: Any = None, meta: str = "",
          hold: bool = False, units: str = "", edit: Any = None) -> dict[str, Any]:
    return {
        "ref": {"day": day, "kind": kind, "order_id": order_id, "item_name": name,
                "amount": None if hold else to_int(amount)},
        "kind": kind, "name": name, "won": HOLD_WON if hold else won(amount), "hold": hold,
        "order_no": order_no(order_id), "units": units, "mates": [], "meta": meta, "inquiry": None, "inquiries": [],
        "edit": edit_cell(edit), "customer": "", "drawings": [],
    }


def _split_of(ln: Mapping[str, Any], people: int) -> Optional[dict[str, Any]]:
    """나누기 전 자수와 사람 수. 자수를 고친 품목은 고친 뒤의 것이고, 나눠서 내 몫이 안 나오면(몫이 서로 다르면) None."""
    whole = ln.get("item_units")
    if ln.get("units_overridden") or ln.get("shared_units"):
        whole, people = ln.get("shared_units"), int(ln.get("shared_people") or 0)
        if people < 2 or abs(_dec(whole) / people - _dec(ln.get("units"))) >= Decimal("0.01"):
            return None
    return None if whole in (None, "") else {"before": units_text(whole), "n": people}


def _item_line(day: str, ln: Mapping[str, Any], show_all: bool) -> dict[str, Any]:
    name = str(ln.get("item_name") or "시공")
    mine = units_text(ln.get("units"))
    out = _line(day, KIND_ITEM, name, ln.get("amount"), order_id=ln.get("order_id"), units=mine, edit=ln.get("edit"))
    mates = [str(c.get("worker")) for c in ln.get("co_workers") or [] if isinstance(c, Mapping) and c.get("worker")]
    out["mates"] = mates
    edited = bool(ln.get("overridden") or ln.get("units_overridden"))
    parts = [out["order_no"]] if out["order_no"] else []
    split = _split_of(ln, len(mates) + 1) if show_all and mates else None
    if split:
        out["split"] = split
        parts.append(f"나누기 전 {out['split']['before']} ÷ {out['split']['n']}명 → 내 몫 {mine}")
    elif mine:
        parts.append(mine)
    meta = " · ".join(parts)
    if show_all and ln.get("unit_price") is not None and not edited and mine:   # 고친 줄은 금액만(지금 명세서와 같음)
        out["unit_price"] = won(ln.get("unit_price"))
        meta += f" × {out['unit_price']}"
    out["meta"] = meta + (" · 재시공이라 절반" if ln.get("remake_half") else "")
    return out


def _item_hold_line(day: str, ln: Mapping[str, Any]) -> dict[str, Any]:
    """분류가 안 돼 금액을 못 정한 시공 줄 — 그날 자수에는 들어 있으니 줄로 보이고, 돈은 사무실이 정한 뒤에 더해진다."""
    return _line(day, KIND_ITEM, str(ln.get("item_name") or "시공"), None, order_id=ln.get("order_id"),
                 meta=HOLD_META, hold=True, units=units_text(ln.get("units")))


def _short_houses(d: Mapping[str, Any]) -> list[tuple[Any, set]]:
    """그날 최소 자수가 안 된 집(주문)과 그 집 줄의 1자 단가들 — 채움 줄 설명에 몇 집인지 적는다."""
    floor = _dec(d.get("min_units") or DEFAULT_MIN_DAY_UNITS)
    houses: dict[Any, list] = {}
    for ln in d.get("lines") or []:
        if isinstance(ln, Mapping) and counted(ln) and ln.get("counts_for_day", True):
            houses.setdefault(ln.get("order_id"), []).append(ln)
    return [(oid, {ln.get("unit_price") for ln in lns}) for oid, lns in houses.items()
            if sum((_dec(ln.get("units")) for ln in lns), Decimal(0)) < floor]


def _fill_line(day: str, d: Mapping[str, Any], show_all: bool = False) -> Optional[dict[str, Any]]:
    if not _is_shown(d.get("fill"), d.get("fill_edit")):
        return None
    floor = floor_text(d.get("min_units") or DEFAULT_MIN_DAY_UNITS)
    filled = _dec(d.get("units_filled")) - _dec(d.get("units")) - _dec(manual_units(d))
    if filled <= 0:
        meta = f"{floor}에 모자란 만큼"
    elif d.get("units_floor") in (None, ""):   # 옛 사본: 하루 단위로 채웠다
        meta = f"하루 {floor}가 안 돼서 {units_text(filled)}를 채웠습니다"
    else:   # 고객 한 집마다 채운다 — 날마다 한 줄로 묶고 몇 집인지 적는다
        short = _short_houses(d)
        head = order_no(short[0][0]) if len(short) == 1 else ""
        who = f"{len(short)}집이 " if len(short) > 1 else "한 집 "
        meta = " · ".join(p for p in (head, f"{who}{floor}가 안 돼서 {units_text(filled)}를 채웠습니다") if p)
        rates = set().union(*(r for _, r in short)) if short else set()
        if show_all and len(rates) == 1 and None not in rates and not d.get("fill_overridden"):
            meta += f" (× {won(next(iter(rates)))})"
    return _line(day, KIND_FILL, f"{floor}까지 채움", d.get("fill"), meta=meta,
                 units=units_text(filled) if filled > 0 else "", edit=d.get("fill_edit"))


def _as_line(day: str, ln: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    if ln.get("absent") or not ln.get("worker"):
        return None
    hold = not counted(ln)
    content = str(ln.get("as_content") or "").strip()
    meta = HOLD_META if hold else " · ".join(p for p in (order_no(ln.get("order_id")), content) if p)
    return _line(day, KIND_AS, "AS 방문", ln.get("amount"), order_id=ln.get("order_id"), meta=meta, hold=hold)


def _remake_line(day: str, ln: Mapping[str, Any]) -> dict[str, Any]:
    items = ", ".join(str(i) for i in ln.get("items") or [] if i)
    hold = not (ln.get("decided") and to_int(ln.get("amount")))
    meta = HOLD_META if hold else order_no(ln.get("order_id"))
    return _line(day, KIND_REMAKE, f"재시공 · {items}" if items else "재시공", ln.get("amount"),
                 order_id=ln.get("order_id"), meta=meta, hold=hold)


def _work_lines(day: str, d: Mapping[str, Any], show_all: bool) -> list[dict[str, Any]]:
    """시공한 품목 줄과 하루 채움 줄."""
    rows: list[dict[str, Any]] = []
    for ln in d.get("lines") or []:
        if not isinstance(ln, Mapping):
            continue
        if counted(ln):
            rows.append(_item_line(day, ln, show_all))
        elif ln.get("counts_for_day", True):   # 하루 자수에 든 줄은 금액을 못 정했어도 '확인 중' 줄로 보인다('시공비 아님' 줄은 자수에도 없다)
            rows.append(_item_hold_line(day, ln))
    fill = _fill_line(day, d, show_all)
    return [*rows, fill] if fill else rows


def _visit_lines(day: str, d: Mapping[str, Any]) -> list[dict[str, Any]]:
    """AS 줄과 재시공 줄."""
    as_rows = [_as_line(day, ln) for ln in d.get("as_lines") or [] if isinstance(ln, Mapping)]
    remakes = [_remake_line(day, ln) for ln in d.get("remake_lines") or [] if isinstance(ln, Mapping)]
    return [row for row in as_rows if row] + remakes


def _manual_lines(day: str, d: Mapping[str, Any]) -> list[dict[str, Any]]:
    """사무실이 직접 넣은 줄과 그 줄의 운임."""
    rows: list[dict[str, Any]] = []
    for ln in day_manuals(d):
        units = units_text(ln.get("units")) if _dec(ln.get("units")) > 0 else ""
        no = order_no(ln.get("order_id"))
        rows.append(_line(day, KIND_MANUAL, str(ln.get("item_name") or "시공"), ln.get("work"), units=units,
                          order_id=ln.get("order_id"), meta=" · ".join(p for p in (no, units) if p)))
        if to_int(ln.get("freight")):
            rows.append(_line(day, KIND_FREIGHT, "운임", ln.get("freight"), order_id=ln.get("order_id"), meta=no))
    return rows


def _freight_and_extras(day: str, d: Mapping[str, Any]) -> list[dict[str, Any]]:
    """그날 운임과 추가 금액."""
    rows: list[dict[str, Any]] = []
    if _is_shown(d.get("freight"), d.get("freight_edit")):
        km = d.get("far_km")
        rows.append(_line(day, KIND_FREIGHT, "운임", d.get("freight"), meta=f"가장 먼 곳 {km}km" if km else "",
                          edit=d.get("freight_edit")))
    for extra in d.get("extras") or []:
        if isinstance(extra, Mapping) and to_int(extra.get("amount")):
            rows.append(_line(day, KIND_EXTRA, "추가", extra.get("amount"), order_id=extra.get("order_id"),
                              meta=order_no(extra.get("order_id"))))
    return rows


def _day_lines(d: Mapping[str, Any], show_all: bool) -> list[dict[str, Any]]:
    day = str(d.get("day") or "")
    return [*_work_lines(day, d, show_all), *_visit_lines(day, d), *_manual_lines(day, d), *_freight_and_extras(day, d)]


# --------------------------------------------------------------------------
# 문의 붙이기
# --------------------------------------------------------------------------
def _ref_key(ref: Mapping[str, Any]) -> tuple:
    order_id = ref.get("order_id")
    return (str(ref.get("day") or ""), str(ref.get("kind") or ""),
            to_int(order_id) if order_id not in (None, "") else None, str(ref.get("item_name") or ""))


def is_month_wide(ref: Mapping[str, Any]) -> bool:
    """'달 전체' 문의(빠진 날 등)는 가리킬 줄이 없다 — 날짜 줄이 아니라 달 화면 아래에 따로 보인다."""
    return not ref.get("day") and not ref.get("kind")


def _asked_text(stamp: Any, today: date) -> str:
    """적은 때를 오늘이면 ``"오늘 14:02"``, 아니면 ``"5/3 14:02"``."""
    text = str(stamp or "")
    if len(text) < 16:
        return text
    if text[:10] == today.isoformat():
        return f"오늘 {text[11:16]}"
    return f"{int(text[5:7])}/{int(text[8:10])} {text[11:16]}"


def inquiry_cell(inq: Mapping[str, Any], reasons: Mapping[str, str], today: date) -> dict[str, Any]:
    return {"id": inq.get("id"), "status": inq.get("status"), "reason_label": reasons.get(str(inq.get("reason")), ""),
            "message": inq.get("message") or "", "asked_at": _asked_text(inq.get("created_at"), today),
            "answer": inq.get("answer") or "", "answered_at": _asked_text(inq.get("answered_at"), today)
            if inq.get("answered_at") else ""}


# --------------------------------------------------------------------------
# 날
# --------------------------------------------------------------------------
def _attach_asks(lines: list[dict[str, Any]], asked: Mapping[tuple, list[Mapping[str, Any]]],
                 reasons: Mapping[str, str], today: date) -> None:
    """줄마다 내가 보낸 문의를 붙인다. 여럿이면 보낸 차례대로 모두 붙이고(옛 답도 남긴다), inquiry 는 가장 최근 것이다."""
    for ln in lines:
        hits = asked.get(_ref_key(ln["ref"]))
        if hits:
            ln["inquiries"] = [inquiry_cell(h, reasons, today) for h in reversed(hits)]
            ln["inquiry"] = ln["inquiries"][-1]


def _tally_lines(lines: list[dict[str, Any]], md: str, tally: dict[str, Any]) -> int:
    """줄 금액을 셈 묶음에 더하고 그날 합계를 돌려준다. 확인 중인 줄은 더하지 않고 따로 모은다."""
    total = 0
    for ln in lines:
        if ln["hold"]:
            tally["hold"].append((ln["kind"], md))
            continue
        amount = to_int(ln["ref"]["amount"])
        total += amount
        if ln["kind"] in (KIND_FILL, KIND_AS, KIND_REMAKE):
            tally[ln["kind"]] += amount
        tally["as_count"] += 1 if ln["kind"] == KIND_AS else 0
    return total


def _day_chips(lines: list[dict[str, Any]]) -> list[dict[str, str]]:
    chips = []
    if any(ln["mates"] for ln in lines):
        chips.append({"kind": "check", "text": "같이 시공"})
    if any(ln["kind"] == KIND_AS for ln in lines):
        chips.append({"kind": "peach", "text": "AS"})
    holds = sum(1 for ln in lines if ln["hold"])
    if holds:
        chips.append({"kind": "closed", "text": f"확인 중 {holds}"})
    return chips


def _day_cell(d: Mapping[str, Any], lines: list[dict[str, Any]], tally: dict[str, Any]) -> dict[str, Any]:
    """하루 칸 하나. 금액은 셈 묶음에도 더한다."""
    dd, sub, md = day_parts(d.get("day"))
    total = _tally_lines(lines, md, tally)
    places = len({ln["ref"]["order_id"] for ln in lines if ln["ref"]["order_id"] is not None})
    filled = d.get("units_filled", d.get("units"))
    return {"key": str(d.get("day")), "dd": dd, "sub": sub, "places": f"{places}곳" if places else "",
            "units": units_text(filled) if _dec(filled) > 0 else "", "won": won(total), "open": False,
            "chips": _day_chips(lines), "lines": lines}


def _ordered(cells: list[dict[str, Any]], focus_day: Optional[str]) -> list[dict[str, Any]]:
    """최근 날 먼저. 문의한 날이 있으면 그날을 맨 위로 올리고, 맨 위 칸을 펼친다."""
    out = sorted(cells, key=lambda x: x["key"], reverse=True)
    focus = next((x for x in out if focus_day and x["key"] == focus_day), None)
    if focus is not None:
        out.remove(focus)
        out.insert(0, focus)
    if out:
        out[0]["open"] = True
    return out


def build_days(person: Mapping[str, Any], *, show_all: bool, inquiries: Iterable[Mapping[str, Any]],
               reasons: Mapping[str, str], today: date, focus_day: Optional[str]) -> tuple[list[dict], dict[str, Any]]:
    """날짜별 칸(최근 날 먼저) · 셈 묶음(채움 · AS · 재시공 금액, AS 건수, 확인 중 줄)."""
    asked: dict[tuple, list[Mapping[str, Any]]] = {}
    for inq in inquiries:   # 내 문의 — 보낸 차례 거꾸로라 처음 것이 가장 최근
        asked.setdefault(_ref_key(inq.get("line_ref") or {}), []).append(inq)
    tally: dict[str, Any] = {"fill": 0, "as": 0, "remake": 0, "as_count": 0, "hold": []}
    cells: list[dict[str, Any]] = []
    for d in person.get("days") or []:
        if not isinstance(d, Mapping) or "day" not in d:
            continue
        lines = _day_lines(d, show_all)
        if lines:
            _attach_asks(lines, asked, reasons, today)
            cells.append(_day_cell(d, lines, tally))
    return _ordered(cells, focus_day), tally


def hold_text(holds: list[tuple[str, str]]) -> str:
    """'재시공 1건(12/11)은 사무실이 금액을 정하면 더해집니다.'."""
    groups: dict[str, list[str]] = {}
    for kind, md in holds:
        groups.setdefault(_HOLD_WORD.get(kind, "시공"), []).append(md)
    parts = [f"{word} {len(days)}건({', '.join(sorted(set(days)))})" for word, days in groups.items()]
    return f"{' · '.join(parts)}은 사무실이 금액을 정하면 더해집니다." if parts else ""
