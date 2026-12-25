"""내 수수료 화면에 보일 글과 줄을 만든다."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any, Optional

from foms.areas.commission.schemas.numbers import as_int
from foms.areas.commission.service.closing import STATUS_PAID, closing_payload
from foms.areas.commission.service.export import DEAL_LABELS
from foms.areas.commission.service.read_model import (
    BASIS_COMPLETION,
    BASIS_MEASUREMENT,
    STATE_DONE,
    STATE_FORECAST,
    STATE_WAIT_COST,
)
from foms.areas.commission.service.statement_detail import order_details, shipping_changed
from foms.areas.commission.service import calc
from models import SalesCommissionClosing

RECENT_CLOSINGS = 6
#: 주문 번호를 받아 주문을 여는 주소를 준다. 주소는 routes 가 만든다.
OrderLink = Callable[[int], str]
_MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
_DATE_RE = re.compile(r"(\d{4})[-./](\d{1,2})[-./](\d{1,2})")


# --------------------------------------------------------------------------
# 화면 글 도우미
# --------------------------------------------------------------------------
def _shift_month(month: str, delta: int) -> str:
    index = int(month[:4]) * 12 + int(month[5:7]) - 1 + delta
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def _won(value: Optional[int]) -> str:
    return f"{int(value or 0):,}"


def _signed_won(value: Optional[int]) -> str:
    """조정 금액 — 더하면 "+6,000", 빼면 "−6,000"(계산식과 같은 빼기 기호)."""
    number = int(value or 0)
    sign = "+" if number > 0 else ("−" if number < 0 else "")
    return f"{sign}{abs(number):,}"


def _percent(bp: int) -> str:
    """basis point → "4%" · "4.5%" · "4.25%"."""
    return f"{bp / 100:.2f}".rstrip("0").rstrip(".") + "%"


def _short_date(text: Optional[str]) -> str:
    """날짜 글자(여러 날이면 첫 날)를 "2월 10일" 꼴로 바꾼다. 못 읽으면 원본 글 그대로, 비었으면 빈 글."""
    if not text:
        return ""
    found = _DATE_RE.search(text)
    if not found:
        return text
    return f"{int(found.group(2))}월 {int(found.group(3))}일"


def _status_text(row: dict[str, Any]) -> str:
    state, commission = row["state"], row["commission"]
    if state == STATE_DONE:
        return f"{_won(commission)}원"
    if state == STATE_FORECAST:
        return f"예상 {_won(commission)}원" if commission is not None else "예상"
    if state == STATE_WAIT_COST or row["install_cost"] is None:
        return "시공비 기다림"
    return "요율 정하는 중"


def _formula(row: dict[str, Any]) -> str:
    """``출고가 2,500,000 − 시공비 1,000,000 − 차감 0 = 1,500,000 × 4% = 60,000원`` (못 셀 때는 까닭 한 마디)."""
    shipping, install, deduction = row["shipping_price"], row["install_cost"], int(row["deduction_total"] or 0)
    if shipping is None:
        return "출고가가 아직 없어요."
    if install is None:
        return f"출고가 {_won(shipping)}원 · 시공비가 들어오면 계산해요."
    base = max(0, int(shipping) - int(install) - deduction)
    head = f"출고가 {_won(shipping)} − 시공비 {_won(install)} − 차감 {_won(deduction)} = {_won(base)}"
    if row["rate_bp"] is None or row["commission"] is None:
        return f"{head}원 · 요율이 정해지면 계산해요."
    return f"{head} × {_percent(int(row['rate_bp']))} = {_won(row['commission'])}원"


_CHANGED_NOTE = "마감 뒤 품목이 바뀌었어요. 바뀐 몫은 다음 달 조정 줄에 들어가요."


def _detail_view(order_id: Any, detail: Optional[dict[str, Any]], order_link: OrderLink,
                 *, changed: bool = False) -> Optional[dict[str, Any]]:
    """펼친 칸 세부내역 글(D31) — 품목 · 추가 금액 · 할인 · 출고가 · 확정 도면 · 주문 열기. 볼 수 없으면 None."""
    if not detail:
        return None
    extras = []
    if detail["free_amount"]:
        extras.append({"name": "추가 금액", "spec": detail["free_text"], "won": f"+{_won(detail['free_amount'])}"})
    if detail["discount"]:
        extras.append({"name": "할인", "spec": "", "won": f"−{_won(detail['discount'])}"})
    shipping = detail["shipping_price"]
    return {
        "lines": [{"name": it["name"], "spec": it["spec"], "won": _won(it["price"]), "cancelled": it["cancelled"]}
                  for it in detail["items"]],
        "extras": extras,
        "shipping": _won(shipping) if shipping is not None else "",
        "shipping_label": "지금 출고가" if changed else "출고가",
        "changed_note": _CHANGED_NOTE if changed else "",
        "drawings": detail["drawings"],
        "order_url": order_link(int(order_id)),
    }


def _row_view(row: dict[str, Any], basis: str, detail: Optional[dict[str, Any]], order_link: OrderLink) -> dict[str, Any]:
    date_text = row["construction_date"] if basis == BASIS_COMPLETION else row["measurement_date"]
    return {
        "customer_name": row["customer_name"],
        "date": _short_date(date_text),
        "deal": DEAL_LABELS.get(row["deal_type"], ""),
        "status": _status_text(row),
        "is_done": row["state"] == STATE_DONE,
        "formula": _formula(row),
        "deductions": [{"reason": d["reason"] or "사유 없음", "amount": _won(d["amount"])} for d in row["deductions"]],
        "detail": _detail_view(row["order_id"], detail, order_link),
    }


def _tax_line(total: int, tax_type: str, net: Optional[int] = None) -> str:
    """세금 뺀(부가세는 더한) 실제 금액 한 줄. 마감한 달은 굳힌 ``net`` 을 그대로 쓴다."""
    if total <= 0 or tax_type not in calc.TAX_TYPES or tax_type == calc.TAX_NONE:
        return ""
    if net is None:
        net = calc.tax_breakdown(total, tax_type)["net"]
    word = "부가세 더해" if tax_type == calc.TAX_VAT_10 else "세금 빼고"
    return f"{word} {_won(net)}원"


def _month_word(month: Optional[str]) -> str:
    """``"2030-02"`` → ``"2월"``. 못 읽으면 빈 글."""
    return f"{int(month[5:7])}월" if month and _MONTH_RE.match(month) else ""


def _line_view(line: dict[str, Any], detail: Optional[dict[str, Any]], order_link: OrderLink) -> dict[str, Any]:
    """마감 스냅샷 줄 하나 → 화면 줄(마감 때 굳힌 값 그대로, 다시 계산하지 않는다).

    조정 줄(``ADJUST`` — 지난 마감 뒤 차감 · 시공비 · 품목이 바뀌어 생긴 차액)은 금액에 + · − 를 붙인다.
    세부내역(D31)은 지금 주문이다 — 지금 출고가가 굳힌 출고가와 다르면 한 줄로 알린다.
    """
    deal = DEAL_LABELS.get(line.get("deal_type"), "")
    adjust = line.get("kind") == "ADJUST"
    month_word = _month_word(line.get("completion_month"))
    return {
        "customer_name": line.get("label") or "-",
        "date": f"{month_word} 시공" if month_word else "",
        "deal": f"조정 · {deal}" if adjust else deal,
        "status": f"{_signed_won(line.get('commission')) if adjust else _won(line.get('commission'))}원",
        "is_done": True,
        "formula": f"지난 마감 뒤 바뀐 몫 {_signed_won(line.get('commission'))}원" if adjust else _formula(line),
        "deductions": [],
        "detail": _detail_view(line.get("order_id"), detail, order_link,
                               changed=shipping_changed(detail, line.get("shipping_price"))),
    }


def _recent_view(rows: list[SalesCommissionClosing], link) -> list[dict[str, str]]:
    """"지난 지급" — 달 · 실지급 · 지급 완료/마감. 달을 누르면 그 달 확정 화면."""
    return [{
        "label": f"{row.month[:4]}년 {_month_word(row.month)}",
        "net": f"{_won(row.net)}원",
        "status": "지급 완료" if row.status == STATUS_PAID else "마감",
        "url": link(month=row.month, basis=BASIS_COMPLETION),
    } for row in rows[:RECENT_CLOSINGS]]


def month_heading(month: str, basis: str, last_month: str) -> str:
    """화면 맨 위 큰 글."""
    month_no = int(month[5:7])
    if basis == BASIS_MEASUREMENT:
        return f"{month_no}월 실측분 — 마감 전 줄은 예상이에요"
    if month == last_month:
        return "이번 10일 받을 돈"
    return f"{month_no}월 시공 완료분"


def closed_month_view(db, viewer: Any, closed: SalesCommissionClosing, heading: str,
                      order_link: OrderLink) -> dict[str, Any]:
    """마감한 달 — 굳힌 사본만 보인다(회계팀이 내려받는 파일과 같은 숫자)."""
    snap = closing_payload(closed)
    total = int(snap["gross"])
    lines = [line for line in snap["lines"] if isinstance(line, dict)]
    details = order_details(db, viewer, [line.get("order_id") for line in lines])
    return {
        "heading": f"{heading} · 확정",
        "total_text": f"{_won(total)}원",
        "tax_line": _tax_line(total, snap["tax_type"], net=int(snap["net"])),
        "paid_text": f"지급 완료 {_short_date(snap['paid_at'])}" if snap["status"] == STATUS_PAID else "",
        "pending_note": "",
        "rows": [_line_view(line, details.get(as_int(line.get("order_id")) or 0), order_link) for line in lines],
    }


def open_month_view(db, viewer: Any, data: dict[str, Any], heading: str, latest_closed: Optional[str],
                    order_link: OrderLink) -> dict[str, Any]:
    """마감 전 달 — 지금 주문으로 셈한 줄(:func:`commission_rows` 의 답)을 보인다."""
    rows, month, basis = data["rows"], data["summary"]["month"], data["summary"]["basis"]
    if basis == BASIS_MEASUREMENT:
        total = sum(int(r["commission"]) for r in rows
                    if r["commission"] is not None and r["state"] in (STATE_DONE, STATE_FORECAST))
    else:
        total = int(data["summary"]["total_commission"])
    # 이 달보다 늦은 마감이 있으면 이 달 몫은 이미 그 마감에 들어갔다. "마감 전" 이 아니다.
    unclosed = basis == BASIS_COMPLETION and (latest_closed is None or latest_closed < month)
    details = order_details(db, viewer, [r["order_id"] for r in rows])
    return {
        "heading": heading,
        "total_text": f"{_won(total)}원",
        "tax_line": _tax_line(total, data["freelancer"]["tax_type"]),
        "paid_text": "",
        "pending_note": "아직 마감 전이라 바뀔 수 있어요." if unclosed else "",
        "rows": [_row_view(r, basis, details.get(int(r["order_id"])), order_link) for r in rows],
    }
