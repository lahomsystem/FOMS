"""주문 한 건에서 정산에 쓰는 돈 · 완료일 · 담당 · 채널을 읽는다.

함수가 받는 `doc` 은 `foms.core.order_doc.read_doc` 을 거친 주문 문서다. DB 는 읽지 않는다.
"""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.settlement.schemas import AgingCode, DeductionEntry, OrderMoney
from foms.areas.settlement.service.period import day_to_date
from foms.core import money
from foms.core.company import current_company
from foms.core.order_doc import deposit_amount, shipping_price

__all__ = [
    "AGING_BUCKETS",
    "BRAND_GENERAL",
    "BRAND_OWN",
    "NAVER_CHANNEL",
    "aging_bucket",
    "as_billing_paid_amount",
    "brand_channel_of",
    "completion_date_of",
    "completion_date_or_none",
    "completion_day_key",
    "completion_month_key",
    "customer_name",
    "deduction_entries",
    "elapsed_days",
    "is_paid",
    "is_receivable",
    "manager_display_name",
    "order_money",
    "payment_of",
    "valid_deductions",
]

NAVER_CHANNEL = "NAVER"

#: 매출 비중의 두 칸. 화면이 이 값을 그대로 읽는다.
BRAND_GENERAL = "GENERAL"
BRAND_OWN = "LAHOM"  # noqa: FOMS1 — 화면이 읽는 채널 값이라 바꾸면 매출 비중 칸이 비어 보인다

#: 못 받은 돈이 며칠 밀렸는지 나눈 칸과 화면에 보이는 이름. 화면도 이 차례로 보여 준다.
AGING_BUCKETS: tuple[tuple[AgingCode, str], ...] = (
    ("LE7", "7일 이하"),
    ("D8_30", "8~30일"),
    ("D31_60", "31~60일"),
    ("D61_90", "61~90일"),
    ("D91_PLUS", "91일 이상"),
)


def order_money(doc: dict[str, Any]) -> OrderMoney:
    """출고가 · 예약금 · 잔금 · 더 받은 돈.

    출고가를 모르면 잔금도 `None` 이다. 0원으로 바꾸면 "모름"과 "다 받음"을 가릴 수 없다.
    할인은 출고가에서 이미 뺐으므로 잔금에서 다시 빼지 않는다.
    """
    price = shipping_price(doc)
    deposit = deposit_amount(doc)
    return {
        "shipping_price": price,
        "deposit": deposit,
        "balance": None if price is None else money.balance(price, deposit or 0),
        "overpaid": 0 if price is None else money.overpaid(price, deposit or 0),
    }


def payment_of(doc: dict[str, Any]) -> dict[str, Any]:
    """결제 정보. 비어 있거나 모양이 틀리면 빈 묶음이다."""
    payment = doc.get("payment")
    return payment if isinstance(payment, dict) else {}


def is_paid(doc: dict[str, Any]) -> bool:
    """잔금을 다 받았다고 표시했는지. "Y" 처럼 참 · 거짓이 아닌 값도 비어 있지 않으면 받은 것으로 본다."""
    return bool(payment_of(doc).get("balance_confirmed"))


def is_receivable(*, paid: bool, balance: int | None) -> bool:
    """받을 돈이 남은 주문인지. 잔금을 모르면 아니다."""
    return not paid and isinstance(balance, int) and balance > 0


def valid_deductions(doc: Any) -> list[dict[str, Any]]:
    """취소하지 않은 공제만 적힌 차례대로 고른다."""
    settlement = doc.get("settlement") if isinstance(doc, dict) else None
    entries = settlement.get("deductions") if isinstance(settlement, dict) else None
    if not isinstance(entries, list):
        return []
    return [entry for entry in entries if isinstance(entry, dict) and not entry.get("voided_at")]


def deduction_entries(doc: dict[str, Any]) -> list[DeductionEntry]:
    """취소하지 않은 공제의 부서와 금액. 음수로 저장된 금액을 양수로 바꾸고, 정수가 아니면 0 으로 센다."""
    entries: list[DeductionEntry] = []
    for deduction in valid_deductions(doc):
        amount = deduction.get("amount")
        department = str(deduction.get("department") or "").strip().upper()
        entries.append((department, abs(amount) if isinstance(amount, int) else 0))
    return entries


def as_billing_paid_amount(billing: Any) -> int | None:
    """손님에게 받기로 확정한 AS 비용. 무상이거나 아직 확정하지 않았으면 None 이다.

    확정 표시는 `True` 만 인정한다. 금액이 정수가 아니거나 0 이하면 0 이다.
    """
    if not isinstance(billing, dict):
        return None
    if str(billing.get("type") or "free").lower() != "paid" or billing.get("confirmed") is not True:
        return None
    amount = billing.get("amount")
    return amount if isinstance(amount, int) and amount > 0 else 0


def manager_display_name(doc: dict[str, Any], manager_name: Any) -> str:
    """담당자 이름. 주문 문서에 없으면 주문의 담당자 칸을 쓰고, 거기에도 없으면 "-" 이다."""
    name = _party_name(doc, "manager")
    text = str(name).strip() if name else ""
    if text:
        return text
    fallback = str(manager_name).strip() if manager_name else ""
    return fallback or "-"


def customer_name(doc: dict[str, Any], column_name: Any) -> str:
    """손님 이름. 주문 문서에 없으면 주문의 손님 이름 칸을 쓰고, 거기에도 없으면 "-" 이다."""
    in_doc = str(_party_name(doc, "customer") or "").strip()
    return in_doc or str(column_name or "").strip() or "-"


def brand_channel_of(doc: Any, channel: Any) -> str:
    """매출 비중에서 어느 칸에 넣을지.

    발주사 이름에 우리 브랜드 낱말이 있거나 네이버 주문이면 우리 브랜드다. 네이버 주문은 발주사가
    비어 있거나 다르게 적혀 있어도 그렇다.
    """
    if str(channel or "").strip().upper() == NAVER_CHANNEL:
        return BRAND_OWN
    orderer = str(_party_name(doc, "orderer") or "")
    return BRAND_OWN if current_company().brand_keyword in orderer else BRAND_GENERAL


def _party_name(doc: Any, role: str) -> Any:
    """주문 문서에 적힌 담당자 · 손님 · 발주사의 이름 값. 없거나 모양이 틀리면 None 이다."""
    parties = doc.get("parties") if isinstance(doc, dict) else None
    party = parties.get(role) if isinstance(parties, dict) else None
    return party.get("name") if isinstance(party, dict) else None


def completion_date_of(doc: dict[str, Any]) -> Any:
    """시공일에 적힌 값 그대로. 요약과 제품별 매출이 쓴다.

    일정의 모양이 틀리면 오류를 낸다. 실무 목록은 오류 없이 넘어가는 `completion_date_or_none` 을 쓴다.

    Raises:
        AttributeError: 일정이나 시공 자리에 묶음이 아닌 값이 들어 있다.
    """
    return ((doc.get("schedule") or {}).get("construction") or {}).get("date")


def completion_date_or_none(doc: dict[str, Any]) -> Any:
    """시공일에 적힌 값 그대로. 일정의 모양이 틀려도 오류 없이 None 이다. 실무 목록이 쓴다."""
    schedule = doc.get("schedule")
    construction = schedule.get("construction") if isinstance(schedule, dict) else None
    return construction.get("date") if isinstance(construction, dict) else None


def completion_month_key(completion_date: Any) -> str:
    """시공일이 든 달("YYYY-MM"). 읽을 수 없으면 빈 글자다.

    날짜가 여러 개 적혀 있으면 첫 날짜의 달이다. 그래서 주문 하나가 두 달에 잡히지 않는다.
    """
    return _date_text(completion_date)[:7]


def completion_day_key(completion_date: Any) -> str:
    """시공한 날("YYYY-MM-DD"). 읽을 수 없거나 달력에 없는 날이면 빈 글자다.

    날짜가 여러 개 적혀 있으면 첫 날짜다.
    """
    first = _date_text(completion_date).split(",")[0].strip()
    if len(first) < 10 or first[7] != "-":
        return ""
    day = first[:10]
    return day if day_to_date(day) is not None else ""


def _date_text(value: Any) -> str:
    """"YYYY-" 로 시작하는 글자면 앞뒤 빈칸을 떼어 돌려주고, 아니면 빈 글자다."""
    text = value.strip() if isinstance(value, str) else ""
    return "" if len(text) < 7 or text[4] != "-" else text


def elapsed_days(day_key: str, today: datetime.date) -> int | None:
    """시공한 날부터 오늘까지 지난 날수. 시공일을 모르면 None 이다."""
    if not day_key:
        return None
    try:
        completed = datetime.date.fromisoformat(day_key)
    except ValueError:
        return None
    return (today - completed).days


def aging_bucket(days: int) -> AgingCode:
    """며칠 밀린 미수인지 나눈 칸. 시공일이 아직 오지 않은 주문은 가장 짧은 칸에 넣는다."""
    if days <= 7:
        return "LE7"
    if days <= 30:
        return "D8_30"
    if days <= 60:
        return "D31_60"
    if days <= 90:
        return "D61_90"
    return "D91_PLUS"
