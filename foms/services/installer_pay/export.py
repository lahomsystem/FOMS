"""설치 시공비 — 엑셀 내려받기(설계서 §5.3.2 · §5.6.3 3-B). 기사님마다 장 한 장, 맨 앞에 '모두' 장.

달 화면 자료(:func:`~foms.services.installer_pay.month_view.month_view` 가 돌려주는 사전)를 받아 파일 바이트를 만든다.
DB 를 모르는 순수 함수다. 마감된 달의 사본(``lines`` 에 날마다 줄이 담긴 꼴)도 받는다 — 줄이 없으면 합계만 쓴다.

장 칸 배치(8칸): 구분 · 날짜 · 주문 · 제품 · 자수 · 1자 단가 · 금액 · 비고. 날마다 줄 뒤에 조정 줄(드린 달에 바뀐 금액 ·
지난달 남은 금액)을 하나씩 쓴다. 열린 달이면 '모두' 장 제목 밑에 '마감 전 — 숫자가 바뀔 수 있습니다'.
"""
from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence

from foms.services.installer_pay.manual_lines import day_manuals
from foms.services.installer_pay.workbook_writer import Cell, Sheet, build_workbook, clean_sheet_names

__all__ = ["ALL_SHEET_NAME", "OPEN_MARK", "TAX_LABELS", "build_export", "export_file_names"]

ALL_SHEET_NAME = "모두"
OPEN_MARK = "마감 전 — 숫자가 바뀔 수 있습니다"
_CARRY_LABEL = "지난달 남은 금액"
_ADJ_WHAT = {"as": "AS 방문", "manual": "직접 넣은 줄", "measure": "실측비", "monthly": "운영비용", "day": "그날 최소 자수 채움 · 운임 · 추가"}
TAX_LABELS = {"WITHHOLD_3_3": "3.3% 공제 드림", "VAT_10": "세금계산서(부가세 10%)", "NONE": "세금 없음"}
_NO_TAX_LABEL = "지급 방식 없음"
_EXCLUDED = "확인 필요(합계 제외)"
_EDITED = "직접 고침"
_MEASURE_LEFT = {"before": "실측 전(합계 제외)", "moved": "실측일이나 담당자가 바뀜(합계 제외)",
                 "no_origin": "거점 주소 없음(합계 제외)", "no_distance": "실측 거리 못 잼(합계 제외)"}
REMAKE_HALF = "재시공이라 절반"
_PERSON_WIDTHS = (12, 12, 10, 24, 8, 12, 14, 36)
_ALL_WIDTHS = (16, 20, 14, 14, 14, 14, 14, 14, 14, 12)
_PERSON_HEAD = ("구분", "날짜", "주문", "제품", "자수", "1자 단가", "금액", "비고")
_ALL_HEAD = ("이름", "지급 방식", "시공비", "추가 금액", "운임", "지난달 조정", "합계", "소득세 · 부가세", "지방세", "실지급액")


def export_file_names(month: str, worker: Optional[str] = None) -> tuple[str, str]:
    """(한글 파일 이름, ASCII 파일 이름). 한 사람만 받으면 한글 쪽에 이름이 붙는다."""
    safe = "".join(ch for ch in (worker or "") if ch not in '[]:*?/\\"<>|\r\n').strip()
    korean = f"설치시공비_{month}" + (f"_{safe}" if safe else "") + ".xlsx"
    return korean, f"installer-pay-{month}.xlsx"


def _won(value: Any, style: str = "money") -> Any:
    return None if value is None else Cell(int(value), style)


def _tax_numbers(person: Mapping[str, Any]) -> tuple[int, int, int, Optional[int]]:
    """(소득세, 지방세, 부가세, 실지급액 — 가불을 뺀 값). 계산 결과 꼴(``tax_income``)과 마감 사본 꼴(``income``)을 둘 다 읽는다."""
    tax = person.get("tax") if isinstance(person.get("tax"), Mapping) else {}
    income = int(tax.get("tax_income", tax.get("income", 0)) or 0)
    local = int(tax.get("tax_local", tax.get("local", 0)) or 0)
    vat = int(tax.get("vat", 0) or 0)
    pay = person.get("pay_after_advance", person.get("pay"))
    return income, local, vat, (None if pay is None else int(pay))


def _line_note(line: Mapping[str, Any]) -> tuple[str, bool]:
    """줄 비고와 '합계에서 빠졌는가'."""
    checks = [str(c) for c in line.get("checks") or []]
    parts = []
    if line.get("overridden") or line.get("units_overridden"):
        auto = line.get("auto_amount")
        parts.append(_EDITED + (f"(자동 {int(auto):,}원)" if auto is not None else ""))
    if line.get("date_fallback"):
        parts.append("시공일을 대신 잡음")
    if line.get("remake_half"):
        parts.append(REMAKE_HALF)
    excluded = bool(checks) or line.get("amount") is None
    if excluded:
        parts.append(_EXCLUDED + (": " + ", ".join(checks) if checks else ""))
    return " · ".join(parts), excluded


def _product_row(day: str, line: Mapping[str, Any]) -> list[Any]:
    note, excluded = _line_note(line)
    amount = None if excluded else _won(line.get("amount"))
    return ["시공", day, _order(line.get("order_id")), line.get("item_name") or "",
            Cell(line["units"], "units") if line.get("units") is not None else None,
            _won(line.get("unit_price")), amount, Cell(note, "warn") if excluded else note]


def _order(order_id: Any) -> str:
    return "" if order_id in (None, "") else f"#{order_id}"


def _as_row(day: str, line: Mapping[str, Any]) -> list[Any]:
    checks = [str(c) for c in line.get("checks") or []]
    if checks or line.get("amount") is None:
        return ["AS", day, _order(line.get("order_id")), "", None, None, None,
                Cell(_EXCLUDED + (": " + ", ".join(checks) if checks else ""), "warn")]
    note = "안 감" if line.get("absent") else ("확정" if line.get("confirmed") else "")
    return ["AS", day, _order(line.get("order_id")), "", None, None, _won(line["amount"]), note]


def _remake_row(day: str, line: Mapping[str, Any]) -> list[Any]:
    """재시공 재방문 줄 — 정하기 전이면 금액 없이 '합계에서 뺌'. 금액이 다른 시공자 줄에 실리면 그 사람을 적는다."""
    what = ", ".join(str(i) for i in line.get("items") or []) or "재시공"
    payer = str(line.get("payer") or "")
    if payer and payer != line.get("worker"):
        return ["재시공", day, _order(line.get("order_id")), what, None, None, None, f"금액은 {payer} 님 줄에서 정함"]
    if not line.get("decided"):
        return ["재시공", day, _order(line.get("order_id")), what, None, None, None,
                Cell("금액 정하기 전(합계 제외)", "warn")]
    return ["재시공", day, _order(line.get("order_id")), what, None, None, _won(line.get("amount")), ""]


def _manual_rows(day: str, line: Mapping[str, Any]) -> list[list[Any]]:
    """직접 넣은 줄 — 시공비 한 줄, 운임을 적었으면 운임 한 줄(금액 칸 합이 그 사람 합계와 맞게)."""
    head = [day, _order(line.get("order_id")), line.get("item_name") or ""]
    rows = [["시공", *head, Cell(line.get("units") or 0, "units"), None, _won(line.get("work")), "직접 넣은 줄"]]
    if line.get("freight"):
        rows.append(["운임", *head, None, None, _won(line.get("freight")), "직접 넣은 줄"])
    return rows


def _day_value_row(kind: str, day: str, value: Optional[int], held: Any, edited: bool, note: str) -> Optional[list]:
    """하루 채움 · 운임 한 줄. 값도 보류도 없으면 줄을 만들지 않는다."""
    if value is None and not held:
        return None
    if value is None:
        return [kind, day, "", "", None, None, None, Cell(f"{_EXCLUDED}: {held}", "warn")]
    if not value and not edited:
        return None
    return [kind, day, "", "", None, None, _won(value), _EDITED if edited else note]


def _day_rows(day: Mapping[str, Any]) -> list[list[Any]]:
    one = str(day.get("day") or "")
    rows = [_product_row(one, line) for line in day.get("lines") or []]
    rows += [_as_row(one, line) for line in day.get("as_lines") or []]
    rows += [_remake_row(one, line) for line in day.get("remake_lines") or []]
    rows += [row for line in day_manuals(day) for row in _manual_rows(one, line)]
    fill = _day_value_row("하루 채움", one, day.get("fill"), day.get("fill_held"), bool(day.get("fill_overridden")), "")
    km = day.get("far_km")
    freight = _day_value_row("운임", one, day.get("freight"), day.get("freight_held"),
                             bool(day.get("freight_overridden")), f"{km}km" if km else "")
    rows += [r for r in (fill, freight) if r]
    rows += [["추가 금액", one, _order(x.get("order_id")), "", None, None, _won(x.get("amount")), ""]
             for x in day.get("extras") or []]
    return rows


def _branch_rows(person: Mapping[str, Any]) -> list[list[Any]]:
    """지사만 — 실측한 집마다 한 줄과 그 달 운영비용 한 줄. '실측 전'은 아직 드릴 돈이 아니라 금액을 비운다."""
    branch = person.get("branch") if isinstance(person.get("branch"), Mapping) else None
    if branch is None:
        return []
    rows: list[list[Any]] = []
    for m in branch.get("measures") or []:
        notes = [f"{m['km']}km" if m.get("km") is not None and m.get("mode") not in ("amt", "off") else "",
                 "취소된 주문" if m.get("cancelled") else "", _EDITED if m.get("mode") else ""]
        note: Any = " · ".join(n for n in notes if n)
        if m.get("amount") is None:
            note = Cell(_MEASURE_LEFT.get(str(m.get("status")), _EXCLUDED), "warn")
        rows.append(["실측비", str(m.get("day") or ""), _order(m.get("order_id")), m.get("customer_name") or "", None, None,
                     _won(m.get("amount")) if m.get("amount") is not None else None, note])
    if monthly := branch.get("monthly"):
        rows.append(["운영비용", "", "", "", None, None, _won(monthly.get("amount")), _EDITED if monthly.get("entry_id") else ""])
    return rows


def _month_word(month: Any) -> str:
    text = str(month or "")
    return f"{int(text[5:7])}월" if len(text) >= 7 and text[5:7].isdigit() else text


def _adjust_rows(person: Mapping[str, Any]) -> list[list[Any]]:
    """조정 줄 — 드린 달에 바뀐 금액(전 → 지금)과 지난달에 다 빼지 못한 금액."""
    rows: list[list[Any]] = []
    for a in person.get("adjustments") or []:
        if not isinstance(a, Mapping):
            continue
        source = _month_word(a.get("source_month"))
        if a.get("kind") == "carry":
            rows.append([_CARRY_LABEL, "", "", "", None, None, _won(a.get("amount")), f"{source}에 모자란 돈"])
            continue
        what = a.get("item_name") or _ADJ_WHAT.get(str(a.get("kind") or ""), "")
        note = f"{source} · 전에 {int(a.get('before') or 0):,}원 → 지금 {int(a.get('after') or 0):,}원"
        rows.append(["조정", str(a.get("day") or ""), _order(a.get("order_id")), what, None, None,
                     _won(a.get("amount")), note])
    return rows


def _advance_rows(person: Mapping[str, Any]) -> list[list[Any]]:
    """가불 줄 — 지난달에서 넘어온 가불 · 이 달 가불(빼는 금액이라 음수) · 다음 달로 넘기는 가불. 메모는 비고 칸에."""
    rows: list[list[Any]] = []
    if int(person.get("advance_carry_in") or 0):
        rows.append(["지난달 남은 가불", "", "", "", None, None, _won(-int(person["advance_carry_in"])), ""])
    for a in person.get("advances") or []:
        if isinstance(a, Mapping):
            rows.append(["가불", str(a.get("date") or ""), "", "", None, None, _won(-int(a.get("amount") or 0)),
                         str(a.get("memo") or "")])
    if int(person.get("advance_carry_out") or 0):
        rows.append(["다음 달로 넘기는 가불", "", "", "", None, None, _won(int(person["advance_carry_out"])),
                     "이 달 실지급액보다 가불이 많아 다음 달에서 뺍니다"])
    return rows


def _sum_rows(person: Mapping[str, Any]) -> list[list[Any]]:
    income, local, vat, pay = _tax_numbers(person)
    tax_type = person.get("tax_type")
    branch = person.get("branch") if isinstance(person.get("branch"), Mapping) else None
    inside = f"실측비 {int(branch['measure_total']):,}원 · 운영비용 {int(branch['monthly_total']):,}원 포함" if branch else ""
    rows = [["시공비 합", "", "", "", None, None, _won(person.get("construction"), "money_bold"), inside],
            ["운임 합", "", "", "", None, None, _won(person.get("freight"), "money_bold"), ""],
            ["추가 합", "", "", "", None, None, _won(person.get("extras"), "money_bold"), ""]]
    if person.get("adjustment"):
        rows.append(["지난달 조정", "", "", "", None, None, _won(person["adjustment"], "money_bold"), ""])
    rows.append([Cell("합계", "bold"), "", "", "", None, None, _won(person.get("total"), "money_bold"), ""])
    if tax_type == "WITHHOLD_3_3":
        rows += [["소득세", "", "", "", None, None, _won(income), ""], ["지방세", "", "", "", None, None, _won(local), ""]]
    elif tax_type == "VAT_10":
        rows.append(["부가세", "", "", "", None, None, _won(vat), ""])
    rows += _advance_rows(person)
    if pay is None:
        rows.append([Cell("실지급액", "bold"), "", "", "", None, None, None, Cell(_NO_TAX_LABEL, "warn")])
    else:
        rows.append([Cell("실지급액", "bold"), "", "", "", None, None, _won(pay, "money_bold"), ""])
    return rows


def _person_days(person: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    """날마다 줄 — 달 화면은 ``days``, 마감 사본은 ``lines`` 에 같은 꼴이 들어 있으면 그것을 쓴다."""
    days = person.get("days")
    if not isinstance(days, list):
        days = person.get("lines")
    return [d for d in days or [] if isinstance(d, Mapping) and "day" in d]


def _person_sheet(month: str, person: Mapping[str, Any], name: str) -> Sheet:
    tax_label = TAX_LABELS.get(str(person.get("tax_type") or ""), _NO_TAX_LABEL)
    rows: list[list[Any]] = [[Cell(f"설치 시공비 {month}", "title")], ["달", month], ["이름", person.get("worker") or ""],
                             ["지급 방식", tax_label], [], [Cell(h, "head") for h in _PERSON_HEAD]]
    for day in _person_days(person):
        rows += _day_rows(day)
    rows += _branch_rows(person)
    rows += _adjust_rows(person)
    rows.append([])
    rows += _sum_rows(person)
    return Sheet(name=name, rows=rows, widths=_PERSON_WIDTHS)


def _all_sheet(month: str, people: Sequence[Mapping[str, Any]], closed: bool) -> Sheet:
    mark = [] if closed else [Cell(OPEN_MARK, "warn")]
    rows: list[list[Any]] = [[Cell(f"설치 시공비 {month} · 모두", "title")], mark, [Cell(h, "head") for h in _ALL_HEAD]]
    for p in people:
        income, local, vat, pay = _tax_numbers(p)
        rows.append([p.get("worker") or "", TAX_LABELS.get(str(p.get("tax_type") or ""), _NO_TAX_LABEL),
                     _won(p.get("construction")), _won(p.get("extras")), _won(p.get("freight")),
                     _won(p.get("adjustment")), _won(p.get("total")), _won(income + vat), _won(local), _won(pay)])
    keys = ("construction", "extras", "freight", "adjustment", "total")
    sums = [sum(int(p.get(k) or 0) for p in people) for k in keys]
    pays = sum(_tax_numbers(p)[3] or 0 for p in people)
    rows.append([Cell("합계", "bold"), "", *[Cell(v, "money_bold") for v in sums],
                 Cell(sum(_tax_numbers(p)[0] + _tax_numbers(p)[2] for p in people), "money_bold"),
                 Cell(sum(_tax_numbers(p)[1] for p in people), "money_bold"), Cell(pays, "money_bold")])
    return Sheet(name=ALL_SHEET_NAME, rows=rows, widths=_ALL_WIDTHS)


def build_export(view: Mapping[str, Any]) -> bytes:
    """달 화면 자료 → .xlsx 바이트. 기사님이 없어도 '모두' 장은 만든다."""
    month = str(view.get("month") or "")
    people = [p for p in view.get("people") or [] if isinstance(p, Mapping)]
    names = clean_sheet_names([ALL_SHEET_NAME] + [str(p.get("worker") or "") for p in people])
    sheets = [_all_sheet(month, people, bool(view.get("closed")))]
    sheets += [_person_sheet(month, p, n) for p, n in zip(people, names[1:])]
    return build_workbook(sheets, names=names)
