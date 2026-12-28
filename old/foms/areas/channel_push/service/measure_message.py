"""실측방 · 발주방에 보낼 주문 글을 짓는다."""

from __future__ import annotations

import re
from typing import Any

from foms.areas.channel_push.service.as_message import _append_line, dict_at, format_schedule_date_korean
from foms.services.erp_display import erp_deposit_amount_from_structured, erp_shipping_price_from_structured
from foms.services.estimate_service import _extract_free_input_text
from foms.services.orders.balance_payment_method import balance_confirmed_suffix
from foms.services.orders.drawing_confirm_partial import drop_cancelled
from foms.services.orders.manager_names import order_manager_label

__all__ = ["build_measure_push_text", "slice_for_channel_push"]
_DEFAULT_ORDERER = "라홈"  # noqa: FOMS1 — 발주사를 적지 않은 주문이 방에 나가는 글이다. 글자까지 옛것과 같아야 한다
_NO_CONSTRUCTION_DATE = "상담"
_FREE_INPUT_SUFFIX = "(총견적 포함)"
_TRAILING_NEWLINES_RE = re.compile(r"\n+$")

#: 영발방과 발주방에 보낼 때 빼는 줄. 주문 화면의 ``erpSliceConversionTextForChannelPush`` 와 같은 규칙이다.
_STARS_LINE_RE = re.compile(r"^\s*★★\s*$")
_MEASURE_ONLY_LINE_RE = re.compile(r"^\s*(실측일\s*:|시\s*간\s*:|(실측|주소|연락처) 특이사항\s*:)")
_FREE_INPUT_LABEL_RE = re.compile(r"^(.+?)[:：]\s*(.+)$")
_TRUTHY_STRINGS = frozenset({"true", "1", "yes", "on"})

#: 주문 화면이 특이사항을 적는 칸. 폰에서 등록한 주문과 옛 주문은 ``notes`` 가 글자 하나일 수 있어 dict 일 때만 읽는다.
_NOTE_KEYS = ("measurement_note", "construction_note", "address_note", "phone_note")


def _text(value: Any) -> str:
    """값을 앞뒤 빈칸 없는 글자로 바꾼다. None 은 빈 글이다."""
    return str(value or "").strip()


def _bool_flag(value: Any) -> bool:
    """체크 칸의 값을 참 · 거짓으로 읽는다. 주문 화면의 ``_erpBoolConfirmed`` 와 같은 규칙이다."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value == 1
    if isinstance(value, str):
        return value.strip().lower() in _TRUTHY_STRINGS
    return False


def _coerce_amount(value: Any) -> int:
    """금액을 원 단위 정수로 바꾼다. 주문 화면의 ``erpCoerceAmount`` 와 같은 규칙이다.

    글자는 숫자만 골라 읽는다(``1,200,000원`` → ``1200000``).

    Args:
        value: 숫자, 숫자가 든 글자, 또는 ``{'amount': ...}``.

    Returns:
        0 이상의 금액. 음수면 0.
    """
    if value is None:
        return 0
    if isinstance(value, bool):
        return 0
    if isinstance(value, dict):
        return _coerce_amount(value.get("amount") or value.get("raw") or 0)
    if isinstance(value, (int, float)):
        return int(round(value)) if value > 0 else 0
    digits = re.sub(r"[^0-9]", "", str(value))
    return int(digits) if digits else 0


def _format_money(amount: int) -> str:
    """금액에 쉼표와 ``원`` 을 붙인다(``1,200,000원``)."""
    return f"{amount:,}원"


def _notes_map(sd: dict) -> dict[str, str]:
    """특이사항 넷을 읽는다.

    Args:
        sd: 주문 structured_data.

    Returns:
        ``_NOTE_KEYS`` 마다 적힌 글. 적지 않은 것은 빈 글이다.
    """
    notes = sd.get("notes")
    if not isinstance(notes, dict):
        return {key: "" for key in _NOTE_KEYS}
    return {key: _text(notes.get(key)) for key in _NOTE_KEYS}


def _append_money_line(text: str, label: str, amount: Any, suffix: str = "") -> str:
    """``label : 1,200,000원`` 한 줄을 덧붙인다. 0원이면 줄을 만들지 않는다.

    Args:
        text: 지금까지 지은 글.
        label: 줄 앞에 붙는 이름(예: ``출고가``).
        amount: 금액. 숫자도 글자도 된다.
        suffix: 금액 뒤에 붙일 말(예: ``(결제 완)``).

    Returns:
        한 줄을 덧붙인 글.
    """
    value = _coerce_amount(amount)
    if value <= 0:
        return text
    return f"{text}{label} : {_format_money(value)}{suffix}\n"


def _append_extra_input_line(text: str, value: Any) -> str:
    """품목의 추가 입력을 덧붙인다. 여러 줄이면 첫 줄에만 이름을 붙인다.

    Args:
        text: 지금까지 지은 품목 글.
        value: 직원이 적은 추가 입력.

    Returns:
        추가 입력을 덧붙인 글.
    """
    raw = _text(value)
    if not raw:
        return text
    lines = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    first = lines[0].strip()
    if not first:
        return text
    out = f"{text}추가 입력 : {first}\n"
    for line in lines[1:]:
        stripped = line.strip()
        if stripped:
            out += f"{stripped}\n"
    return out


def _format_free_input_line(line: str) -> str:
    """자유 입력 한 줄을 보기 좋게 다듬는다(``배송비:50000`` → ``배송비 : 50,000원``).

    금액으로 읽히지 않는 줄은 적힌 그대로 둔다. ``현장 협의`` 같은 말에서 숫자만 골라내면 뜻이 사라진다.

    Args:
        line: 자유 입력 한 줄.

    Returns:
        다듬은 줄. 빈 줄이면 빈 글.
    """
    trimmed = line.strip()
    if not trimmed:
        return ""
    match = _FREE_INPUT_LABEL_RE.match(trimmed)
    if match:
        label = match.group(1).strip()
        amount_part = match.group(2).strip()
        if amount_part.endswith("원"):
            return f"{label} : {amount_part}"
        amount = _coerce_amount(amount_part)
        return f"{label} : {_format_money(amount)}" if amount > 0 else trimmed
    if trimmed.endswith("원"):
        return trimmed
    amount = _coerce_amount(trimmed)
    return _format_money(amount) if amount > 0 else trimmed


def _append_free_input_block(text: str, value: Any) -> str:
    """자유 입력을 덧붙인다. 줄마다 끝에 ``(총견적 포함)`` 을 붙인다.

    Args:
        text: 지금까지 지은 글.
        value: 직원이 적은 자유 입력.

    Returns:
        자유 입력을 덧붙인 글. 적은 것이 없으면 받은 글 그대로다.
    """
    raw = _text(value).replace("\r\n", "\n").replace("\r", "\n")
    if not raw:
        return text
    lines = [_format_free_input_line(line) for line in raw.split("\n")]
    kept = [f"{line}{_FREE_INPUT_SUFFIX}" for line in lines if line]
    if not kept:
        return text
    return text + "\n".join(kept) + "\n"


def _header_block(sd: dict, load_date: Any = "") -> str:
    """실측 정보와 고객 · 현장 정보를 짓는다. 줄의 차례는 주문 화면이 짓는 글과 같다.

    Args:
        sd: 주문 structured_data.
        load_date: 협력사 지방 주문의 상차일(``YYYY-MM-DD``). 비면 줄을 뺀다.

    Returns:
        품목 앞에 오는 글.
    """
    notes = _notes_map(sd)
    measure = dict_at(sd, "schedule", "measurement")
    construction = dict_at(sd, "schedule", "construction")
    customer = dict_at(sd, "parties", "customer")
    site = dict_at(sd, "site")

    text = "★★\n" if _bool_flag(dict_at(sd, "flags").get("factory2")) else ""
    text = _append_line(text, "실측일", format_schedule_date_korean(measure.get("date")))
    text = _append_line(text, "시   간", _text(measure.get("time")))
    text = _append_line(text, "실측 특이사항", notes["measurement_note"])
    if text:
        text += "\n"
    text = _append_line(text, "고객명", _text(customer.get("name")))
    text = _append_line(
        text, "발주사", _text(dict_at(sd, "parties", "orderer").get("name")) or _DEFAULT_ORDERER
    )
    construction_date = format_schedule_date_korean(construction.get("date")) or _NO_CONSTRUCTION_DATE
    text = _append_line(text, "시공일", construction_date)
    text = _append_line(text, "상차일", format_schedule_date_korean(_text(load_date)))
    text = _append_line(text, "시공 특이사항", notes["construction_note"])
    text = _append_line(text, "시공시간", _text(construction.get("time")))
    text = _append_line(
        text, "주  소", _text(site.get("address_full")) or _text(site.get("address_main"))
    )
    text = _append_line(text, "주소 특이사항", notes["address_note"])
    text = _append_line(text, "연락처", _text(customer.get("phone")))
    text = _append_line(text, "연락처 특이사항", notes["phone_note"])
    if text and not text.endswith("\n\n"):
        text += "\n"
    return text


def _spec_label(item: dict) -> str:
    """품목의 규격을 한 줄로 만든다.

    직원이 적은 ``spec`` 이 있으면 그것을 쓴다. 없으면 가로 · 깊이 · 높이를 ``2400*600*2400`` 처럼
    잇고, 규격이 여럿이면 쉼표로 나눈다. 적지 않은 치수는 건너뛴다.

    Args:
        item: 품목 하나.

    Returns:
        규격. 없으면 빈 글.
    """
    raw_spec = _text(item.get("spec"))
    if raw_spec:
        return raw_spec
    rows = item.get("spec_rows")
    if not isinstance(rows, list):
        return ""
    parts: list[str] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        axes = [
            _text(row.get("spec_width")),
            _text(row.get("spec_depth")),
            _text(row.get("spec_height")),
        ]
        joined = "*".join(axis for axis in axes if axis)
        if joined:
            parts.append(joined)
    return ", ".join(parts)


def _item_block(item: dict) -> str:
    """품목 하나의 글을 짓는다. 적지 않은 것은 줄을 만들지 않는다.

    Args:
        item: 품목 하나.

    Returns:
        품목 글(끝에 줄 바꿈 하나). 적은 것이 하나도 없으면 빈 글.
    """
    block = ""
    block = _append_line(block, "제품명", _text(item.get("product_name")))
    block = _append_line(block, "규 격", _spec_label(item))
    block = _append_line(block, "내 부", _text(item.get("internal")))
    block = _append_line(block, "색 상", _text(item.get("color")))
    block = _append_line(block, "옵 션", _text(item.get("option_detail")))
    block = _append_line(block, "손잡이", _text(item.get("handle")))
    block = _append_line(block, "기 타", _text(item.get("misc")))
    block = _append_money_line(block, "항목 견적", item.get("price"))
    return _append_extra_input_line(block, item.get("extra_input"))


def _items_block(text: str, sd: dict) -> str:
    """품목을 차례로 덧붙인다. 품목이 둘 이상이면 앞에 ``1.`` · ``2.`` 를 붙인다.

    번호를 붙일지는 빈 품목까지 센 수로 정하고, 번호는 글이 나오는 품목만 센다. 주문 화면도 그렇게 한다.

    Args:
        text: 지금까지 지은 글.
        sd: 주문 structured_data.

    Returns:
        품목을 덧붙인 글.
    """
    items = drop_cancelled(sd.get("items"))  # 취소한 품목은 뺀다
    if not items:
        return text
    item_count = len(items)
    visible = 0
    for raw in items:
        block = _item_block(raw) if isinstance(raw, dict) else ""
        if not block:
            continue
        visible += 1
        if item_count >= 2:
            text += f"{visible}.\n"
        text += block + "\n"
    return text


def _shipping_price(sd: dict, totals: dict) -> int:
    """출고가. 저장된 ``totals.shipping_price`` 가 없으면 품목과 자유 입력을 더하고 할인을 빼서 셈한다."""
    direct = _coerce_amount(totals.get("shipping_price"))
    if direct > 0:
        return direct
    derived = erp_shipping_price_from_structured(sd)
    return int(derived) if derived else 0


def _deposit_amount(sd: dict, totals: dict) -> int:
    """예약금. ``totals.deposit_amount`` 가 없으면 ``payment.deposit`` 을 읽는다."""
    direct = _coerce_amount(totals.get("deposit_amount"))
    if direct > 0:
        return direct
    stored = erp_deposit_amount_from_structured(sd)
    return int(stored) if stored else 0


def _final_amount(totals: dict, shipping: int, deposit: int) -> int:
    """잔금. 저장된 값이 없으면 출고가에서 예약금을 뺀다."""
    for key in ("final_amount", "balance_amount"):
        if key in totals:
            return _coerce_amount(totals.get(key))
    return max(0, shipping - deposit)


def _footer_block(text: str, sd: dict) -> str:
    """담당자와 금액을 덧붙인다. 줄의 차례와 조건은 주문 화면이 짓는 글과 같다.

    Args:
        text: 품목까지 지은 글.
        sd: 주문 structured_data.

    Returns:
        끝까지 지은 글.
    """
    payment = dict_at(sd, "payment")
    totals = dict_at(sd, "totals")
    shipping = _shipping_price(sd, totals)
    deposit = _deposit_amount(sd, totals)
    final_amount = _final_amount(totals, shipping, deposit)

    footer_start = len(text)
    text = _append_line(text, "담당자", order_manager_label(sd))  # 담당자가 여럿이면 모두 적는다
    if len(text) > footer_start:
        text += "\n"
    text = _append_money_line(text, "출고가", shipping)
    text = _append_money_line(text, "예약금(선금)", deposit)
    text = _append_free_input_block(text, _free_input_text(sd))
    suffix = balance_confirmed_suffix(payment)
    text = _append_money_line(text, "잔금", final_amount, suffix)
    text = _append_line(text, "잔금메모", _text(payment.get("balance_note")))
    cash_receipt = _text(payment.get("cash_receipt"))
    if cash_receipt and final_amount > 0:
        text += "\n"
    return _append_line(text, "현금영수증", cash_receipt)


def _free_input_text(sd: dict) -> str:
    """자유 입력으로 적은 글을 읽는다. 옛 주문은 ``payments`` 에 들어 있다."""
    return _extract_free_input_text(sd)


def build_measure_push_text(sd: dict, *, load_date: Any = "") -> str:
    """실측방에 보낼 글을 짓는다.

    주문 화면이 짓는 글(``erpGenerateConversionText``)과 글자까지 같아야 한다. 쓰다 만 주문을 보낼 때도
    그렇다고 따로 적지 않는다. 어디서 보냈는지에 따라 글이 다르면 받는 사람이 헷갈린다.

    Args:
        sd: 주문 structured_data. 쓰다 만 주문이면 같은 모양으로 바꾼 것.
        load_date: 협력사 지방 주문의 상차일. 주문 문서 밖의 칸(``Order.shipping_scheduled_date``)이라
            부르는 쪽이 넘긴다. 비면 ``상차일`` 줄을 뺀다.

    Returns:
        방에 보낼 글. 아무것도 적지 않은 주문이라도 발주사와 시공일 두 줄은 기본값으로 나온다. 그래서
        보낼 만큼 적었는지는 부르는 쪽이 일정이나 연락처를 보고 따로 정해야 한다.
    """
    data = sd if isinstance(sd, dict) else {}
    text = _header_block(data, load_date)
    text = _items_block(text, data)
    text = _footer_block(text, data)
    return _TRAILING_NEWLINES_RE.sub("", text)


def slice_for_channel_push(text: str) -> str:
    """영발방과 발주방에 보낼 글에서 실측할 때만 쓰는 줄을 뺀다.

    실측일 · 시간과 실측 · 주소 · 연락처 특이사항은 시공하는 사람에게 필요 없다. ``★★`` 표시는 맨 위에 남긴다.
    주문 화면의 ``erpSliceConversionTextForChannelPush`` 와 같은 규칙이고, 실측방에 보낼 때는 부르지 않는다.
    """
    raw = str(text or "").strip()
    if not raw:
        return ""
    lines = raw.split("\n")
    has_stars = any(_STARS_LINE_RE.match(line) for line in lines)
    body = "\n".join(
        line for line in lines if not _STARS_LINE_RE.match(line) and not _MEASURE_ONLY_LINE_RE.match(line)
    ).lstrip("\n").strip()
    if not has_stars:
        return body
    return f"★★\n{body}" if body else "★★"
