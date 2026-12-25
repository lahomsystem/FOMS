"""옛 명세서의 글 셈(재시공 시험이 부른다)."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Iterable, Mapping, Optional

from foms.areas.crew_pay.service.days import DEFAULT_MIN_DAY_UNITS
from foms.areas.crew_pay.schemas.month_kinds import STATUS_PAID
from foms.areas.crew_pay.service.statements import add_filled_units
from foms.services.datetime_kst import format_datetime_kst

_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DAY_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_WEEKDAYS = "월화수목금토일"
TAX_WITHHOLD, TAX_VAT, TAX_NONE = "WITHHOLD_3_3", "VAT_10", "NONE"
_TAX_LABELS = {TAX_WITHHOLD: "3.3% 지급", TAX_VAT: "세금계산서", TAX_NONE: "세금 없음"}   # 시안 ⑤ 머리 띠 글 그대로
_ADJ_WHAT = {"item": "시공", "manual": "직접 넣은 줄", "as": "AS 방문", "day": "그날 최소 자수 채움 · 운임 · 추가"}
_KIND_CARRY = "carry"


# --------------------------------------------------------------------------
# 화면 글 도우미
# --------------------------------------------------------------------------
def _int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _won(value: Any) -> str:
    number = _int(value)
    return f"{'−' if number < 0 else ''}{abs(number):,}원"


def _signed_won(value: Any) -> str:
    number = _int(value)
    sign = "+" if number > 0 else ("−" if number < 0 else "")
    return f"{sign}{abs(number):,}원"


def _month_word(month: Any) -> str:
    text = str(month or "")
    return f"{int(text[5:7])}월" if _MONTH_RE.match(text) else ""


def _day_label(day: Any) -> str:
    """날짜 글자를 ``"03/05(수)"`` 꼴로 바꾼다. 못 읽으면 글 그대로."""
    text = str(day or "")
    found = _DAY_RE.match(text)
    if not found:
        return text
    try:
        weekday = _WEEKDAYS[date(int(found.group(1)), int(found.group(2)), int(found.group(3))).weekday()]
    except ValueError:
        return text
    return f"{found.group(2)}/{found.group(3)}({weekday})"


def _units(value: Any) -> str:
    """자수 글 — ``2.5`` → ``"2.5자"``, ``3.0`` → ``"3자"``."""
    if value in (None, ""):
        return ""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return ""
    text = f"{number:.2f}".rstrip("0").rstrip(".")
    return f"{text}자"


def _positive(value: Any) -> bool:
    try:
        return float(value or 0) > 0
    except (TypeError, ValueError):
        return False


def _order_no(order_id: Any) -> str:
    return f"주문 {order_id}" if order_id not in (None, "") else ""


def _kst_md(value: Any) -> str:
    """UTC 시각 → KST "03/05" (시안 ⑤ "12/01 마감함" 꼴). 없으면 빈 글."""
    text = format_datetime_kst(value, "%m-%d") if value else None
    if not text:
        return ""
    month, day = text.split("-")
    return f"{month}/{day}"


def _counted(line: Mapping[str, Any]) -> bool:
    """합계에 든 줄인가(확인 필요가 걸렸거나 금액이 없는 줄은 사본에 남아도 돈에 들지 않는다)."""
    return line.get("amount") is not None and not line.get("checks")


# --------------------------------------------------------------------------
# 사본 → 화면 칸(보일 칸만 골라 낸다)
# --------------------------------------------------------------------------
def _product_row(line: Mapping[str, Any]) -> dict[str, str]:
    units = _units(line.get("units"))
    parts = [p for p in (_order_no(line.get("order_id")), units) if p]
    edited = line.get("overridden") or line.get("units_overridden")
    if units and line.get("unit_price") is not None and not edited:
        parts[-1] = f"{units} × {_int(line.get('unit_price')):,}원"   # 시안 ⑤ "3자 × 단가" — 고친 줄은 금액만(시안 그대로)
    return {"name": str(line.get("item_name") or "시공"), "meta": " · ".join(parts), "won": _won(line.get("amount"))}


def _decided_remake(day: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    return [r for r in day.get("remake_lines") or [] if isinstance(r, Mapping) and r.get("decided") and _int(r.get("amount"))]


def _work_rows(day: Mapping[str, Any]) -> tuple[list[dict[str, str]], int]:
    """제품 · AS 방문 · 재시공 줄과 그 금액의 합."""
    rows: list[dict[str, str]] = []
    total = 0
    for line in day.get("lines") or []:
        if isinstance(line, Mapping) and _counted(line):
            rows.append(_product_row(line))
            total += _int(line.get("amount"))
    for line in day.get("as_lines") or []:
        if isinstance(line, Mapping) and _counted(line) and not line.get("absent") and line.get("worker"):
            rows.append({"name": "AS 방문", "meta": _order_no(line.get("order_id")), "won": _won(line.get("amount"))})
            total += _int(line.get("amount"))
    for line in _decided_remake(day):   # 재시공 재방문 — 금액을 정한 줄만 돈에 든다
        names = ", ".join(str(i) for i in line.get("items") or [])
        rows.append({"name": "재시공", "meta": " · ".join(p for p in (_order_no(line.get("order_id")), names) if p),
                     "won": _won(line.get("amount"))})
        total += _int(line.get("amount"))
    return rows, total


def _day_view(day: Mapping[str, Any]) -> Optional[dict[str, Any]]:
    rows, total = _work_rows(day)
    jobs = len(rows)   # 시안 ⑤ 날짜 줄 "2건 · 12.6자" — 건수는 제품 · AS 방문 줄만(채움 · 운임 · 추가 금액 줄은 뺀다)
    if _int(day.get("fill")):
        floor = _units(day.get("min_units") or DEFAULT_MIN_DAY_UNITS)   # 그날 단가표 판의 최소 자수(옛 사본은 5자)
        rows.append({"name": f"{floor}까지 채움", "meta": f"{floor}에 모자란 만큼", "won": _won(day.get("fill"))})
        total += _int(day.get("fill"))
    if _int(day.get("freight")):
        km = day.get("far_km")
        rows.append({"name": "운임", "meta": f"가장 먼 곳 {km}km" if km else "", "won": _won(day.get("freight"))})
        total += _int(day.get("freight"))
    for extra in day.get("extras") or []:
        if isinstance(extra, Mapping) and _int(extra.get("amount")):
            rows.append({"name": "추가", "meta": _order_no(extra.get("order_id")), "won": _won(extra.get("amount"))})
            total += _int(extra.get("amount"))
    if not rows:
        return None
    # 하루 자수는 "최소 자수 포함" 값(채움이 붙은 날만 그날 최소 자수) — AS 방문만 있는 날은 자수 칸 없음
    filled = day.get("units_filled", day.get("units"))
    units = _units(filled) if _positive(filled) else ""
    return {"label": _day_label(day.get("day")), "jobs": f"{jobs}건" if jobs else "", "units": units,
            "won": _won(total), "rows": rows}


def _adjust_view(adjustments: Iterable[Any]) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for adj in adjustments or []:
        if not isinstance(adj, Mapping) or not _int(adj.get("amount")):
            continue
        source = _month_word(adj.get("source_month"))
        if adj.get("kind") == _KIND_CARRY:
            out.append({"name": "지난달 남은 금액", "meta": f"{source}에 모자랐던 돈" if source else "",
                        "won": _signed_won(adj.get("amount"))})
            continue
        what = str(adj.get("item_name") or _ADJ_WHAT.get(str(adj.get("kind") or ""), ""))
        parts = [p for p in (f"{source} 몫" if source else "", _order_no(adj.get("order_id")),
                             f"전에 {_won(adj.get('before'))} → 지금 {_won(adj.get('after'))}"
                             if adj.get("before") is not None and adj.get("after") is not None else "") if p]
        out.append({"name": f"지난달 조정 · {what}" if what else "지난달 조정", "meta": " · ".join(parts),
                    "won": _signed_won(adj.get("amount"))})
    return out


def _summary_rows(person: Mapping[str, Any], days: list[Mapping[str, Any]]) -> list[dict[str, str]]:
    """무엇으로 얼마를 벌었는지 — 0원인 줄은 빼되 첫 줄은 늘 보인다."""
    fill = sum(_int(d.get("fill")) for d in days)
    as_total = sum(_int(a.get("amount")) for d in days for a in d.get("as_lines") or []
                   if isinstance(a, Mapping) and _counted(a) and not a.get("absent") and a.get("worker"))
    remake_total = sum(_int(r.get("amount")) for d in days for r in _decided_remake(d))
    construction = _int(person.get("construction"))
    floors = {_units(d.get("min_units") or DEFAULT_MIN_DAY_UNITS) for d in days if _int(d.get("fill"))}
    fill_name = f"{floors.pop()}까지 채움" if len(floors) == 1 else "최소 자수까지 채움"   # 판마다 다르면 숫자 없이
    parts = [("시공비", construction - fill - as_total - remake_total, False), ("AS 방문", as_total, False),
             ("재시공", remake_total, False),
             (fill_name, fill, False), ("운임", _int(person.get("freight")), False),
             ("추가", _int(person.get("extras")), False), ("지난달 조정", _int(person.get("adjustment")), True)]
    return [{"name": name, "won": _signed_won(value) if signed else _won(value)}
            for index, (name, value, signed) in enumerate(parts) if value or index == 0]


def _tax_rows(row: Any, gross: int, tax_type: str) -> list[dict[str, str]]:
    """떼거나 더하는 세금 줄. 합계가 0 이하면 뗄 세금이 없다 — "소득세 −0원" 줄을 만들지 않는다."""
    if gross <= 0:
        return []
    if tax_type == TAX_WITHHOLD:
        return [{"name": "소득세 3%", "won": f"− {_int(row.tax_income):,}원"},   # 시안 ⑤ "− 30,480원" — 기호 뒤 한 칸
                {"name": "지방소득세 0.3%", "won": f"− {_int(row.tax_local):,}원"}]
    if tax_type == TAX_VAT:
        return [{"name": "부가세 10%", "won": f"+ {_int(row.vat):,}원"}]
    return []


def _statement_view(row: Any) -> dict[str, Any]:
    """명세 행 하나 → 화면 칸. 돈 칸(합계 · 세금 · 받을 돈)은 행에 굳힌 값을 그대로 쓴다(엑셀 · PC 탭과 같은 숫자)."""
    person = dict(row.lines) if isinstance(row.lines, Mapping) else {}   # 얕은 사본 — 행의 JSON 을 고치지 않는다
    person["days"] = [d for d in person.get("days") or [] if isinstance(d, Mapping) and "day" in d]
    add_filled_units(person)   # 옛 사본에는 units_filled 가 없다 — PC 탭과 같은 함수로 다시 센다
    days = person["days"]
    gross, net = _int(row.gross), _int(row.net)
    tax_type = row.tax_type if row.tax_type in _TAX_LABELS else TAX_NONE

    paid = row.status == STATUS_PAID
    paid_day = _kst_md(row.paid_at) if paid else ""
    return {
        "tax_label": _TAX_LABELS[tax_type],
        "closed_text": f"{_kst_md(row.closed_at)} 마감함" if row.closed_at else "마감함",
        "paid": paid,
        "paid_text": f"돈 드림 · {paid_day}" if paid_day else ("돈 드림" if paid else "돈 드리기 전"),
        "summary": _summary_rows(person, days),
        "gross": _won(gross),
        "taxes": _tax_rows(row, gross, tax_type),
        "net_label": "세금계산서 금액" if tax_type == TAX_VAT else "받을 금액",
        "net": _won(net),
        "short_note": (f"이번 달은 받을 금액이 없습니다. 모자란 {abs(gross):,}원은 다음 달 시공비에서 뺍니다."
                       if gross < 0 else ""),
        "day_count": len(days),
        "unit_total": _units(person.get("units_filled")) or "0자",
        "days": [v for v in (_day_view(d) for d in days) if v],
        "adjustments": _adjust_view(person.get("adjustments") or []),
    }
