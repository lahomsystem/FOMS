"""AS 방에 보낼 글을 짓는다."""

from __future__ import annotations

import re
from typing import Any

from foms.core.company import current_company
from foms.services.as_content_safety import as_content_html_to_text
from foms.services.orders.as_log import current_as_round, current_reception_entry, decorate_entry

__all__ = ["build_as_push_text", "format_schedule_date_korean"]
_ISO_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_NO_CONSTRUCTION_DATE = "상담"

# 이번 회차 기록에 싣는 양의 한도. 기록 한 건이 10,000자까지 되고 지워지지 않고 쌓이기만 해서,
# 한도가 없으면 오래된 AS 한 건이 채널톡 메시지 하나를 다 차지한다.
_ROUND_RECORD_LIMIT = 10
_ROUND_RECORD_CHARS = 1000
_ROUND_RECORD_LINE_MAX = 200

# 회차 기록에 싣지 않는 종류. 접수(reception)는 위의 `내용 :` 줄에 이미 있고,
# 시스템 기록(system)과 판정(verdict)은 우리끼리 보는 것이라 발주처에 보낼 내용이 아니다.
_ROUND_EXCLUDED_TYPES = frozenset({"reception", "system", "verdict"})


def format_schedule_date_korean(value: Any) -> str:
    """날짜를 ``8월 14일`` 처럼 한글로 바꾼다.

    쉼표로 이어 적은 날짜는 하나씩 바꾼다(``8월 14일, 8월 15일``). 날짜 꼴이 아니면
    적힌 그대로 돌려준다. 직원이 손으로 적은 ``미정`` 같은 말을 지우지 않으려는 것이다.

    Args:
        value: ``YYYY-MM-DD`` 하나, 또는 쉼표로 이은 여러 개.

    Returns:
        한글로 바꾼 날짜. 빈 값이면 빈 글.
    """
    raw = str(value or "").strip()
    if not raw:
        return ""
    parts: list[str] = []
    for chunk in raw.split(","):
        token = chunk.strip()
        if not token:
            continue
        match = _ISO_DATE_RE.match(token)
        parts.append(f"{int(match.group(2))}월 {int(match.group(3))}일" if match else token)
    return ", ".join(parts) if parts else raw


def _append_line(text: str, label: str, value: Any) -> str:
    """``label : value`` 한 줄을 덧붙인다. 값이 비면 줄을 만들지 않는다.

    값이 여러 줄이면 첫 줄에만 이름을 붙인다. 주문 화면이 글을 짓는 규칙
    (``erpAppendConversionTextLine``)과 같아야 어느 쪽에서 보내도 글이 같다.

    Args:
        text: 지금까지 지은 글.
        label: 줄 앞에 붙는 이름(예: ``고객명``).
        value: 보여 줄 값.

    Returns:
        한 줄을 덧붙인 글.
    """
    normalized = str(value or "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return text
    lines = normalized.split("\n")
    out = f"{text}{label} : {lines[0].strip()}\n"
    for line in lines[1:]:
        stripped = line.strip()
        if stripped:
            out += f"{stripped}\n"
    return out


def dict_at(container: Any, *keys: str) -> dict:
    """겹겹이 든 dict 를 따라 들어간다. 가는 길에 dict 가 아닌 것이 나오면 빈 dict 를 준다."""
    node = container if isinstance(container, dict) else {}
    for key in keys:
        node = node.get(key) if isinstance(node, dict) else None
        if not isinstance(node, dict):
            return {}
    return node


def _construction_worker_label(sd: dict) -> str:
    """시공자 이름을 ``홍길동, 김철수`` 처럼 잇는다.

    지금은 목록으로 저장하지만, 옛 주문에는 글자 하나나 dict 로 남아 있을 수 있어 모두 읽는다.

    Args:
        sd: 주문 structured_data.

    Returns:
        쉼표로 이은 시공자 이름. 없으면 빈 글.
    """
    raw = (sd.get("shipment") or {}).get("construction_workers")
    if isinstance(raw, str):
        items: list[Any] = raw.replace("\n", ",").split(",")
    elif isinstance(raw, list):
        items = raw
    else:
        return ""
    names: list[str] = []
    for item in items:
        if isinstance(item, dict):
            raw_name = item.get("name") or item.get("text") or item.get("value") or ""
        else:
            raw_name = item
        name = str(raw_name or "").strip()
        if name and name not in names:
            names.append(name)
    return ", ".join(names)


def _record_line(entry: dict) -> str:
    """AS 기록 한 건을 ``- 8/13 방안: 본문`` 한 줄로 줄인다.

    본문은 HTML 로 저장돼 있다. 채널톡은 태그를 글자로 보여 주므로 태그를 걷어 내고,
    줄 바꿈은 빈칸으로 바꾸고, 길면 자른다.

    Args:
        entry: ``decorate_entry`` 를 거친 AS 기록.

    Returns:
        한 줄로 줄인 글.
    """
    body = as_content_html_to_text(entry.get("text"), already_sanitized=True)
    body = " ".join(body.split())
    if len(body) > _ROUND_RECORD_LINE_MAX:
        body = body[:_ROUND_RECORD_LINE_MAX].rstrip() + "…"
    ts_abs = str(entry.get("ts_abs") or "")
    stamp = ""
    match = _ISO_DATE_RE.match(ts_abs[:10])
    if match:
        stamp = f"{int(match.group(2))}/{int(match.group(3))} "
    label = entry.get("type_label") or "메모"
    return f"- {stamp}{label}: {body}" if body else f"- {stamp}{label}"


def _records_of_round(entries: list, round_no: int) -> list[dict]:
    """그 회차의 기록 가운데 방에 실을 것만 오래된 것부터 준다. 시각이 같으면 적은 차례를 따른다."""
    picked: list[dict] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        if entry.get("deleted") is True or entry.get("legacy") is True:
            continue
        if entry.get("type") in _ROUND_EXCLUDED_TYPES:
            continue
        raw_round = entry.get("round")
        entry_round = raw_round if isinstance(raw_round, int) and raw_round >= 1 else 1
        if entry_round == round_no:
            picked.append(entry)
    return sorted(picked, key=lambda entry: str(entry.get("ts") or ""))


def _newest_lines(records: list[dict]) -> list[str]:
    """한도 안에 드는 만큼 기록을 줄로 바꾼다.

    새 기록부터 채우고 마지막에 차례를 되돌린다. 오래된 것부터 채우면 글자 한도에 걸릴 때
    가장 새 기록이 잘려 나간다.
    """
    lines: list[str] = []
    used = 0
    for entry in reversed(records[-_ROUND_RECORD_LIMIT:]):
        line = _record_line(decorate_entry(entry))
        if lines and used + len(line) + 1 > _ROUND_RECORD_CHARS:
            break
        lines.append(line)
        used += len(line) + 1
    lines.reverse()
    return lines


def _current_round_block(sd: dict) -> str:
    """이번 회차의 기록을 ``[N차 기록]`` 아래에 모은다.

    접수한 뒤에 쌓인 방안 · 통화 · 자재 · 메모까지 실어야 방에서 보는 글이 화면과 같다.
    지난 회차는 이미 끝난 일이라 싣지 않는다.

    Args:
        sd: 주문 structured_data.

    Returns:
        기록을 모은 글(맨 끝에 줄 바꿈 없음). 기록이 없으면 빈 글.
    """
    entries = (sd.get("shipment") or {}).get("as_log")
    if not isinstance(entries, list) or not entries:
        return ""
    round_no = current_as_round(sd)
    records = _records_of_round(entries, round_no)
    if not records:
        return ""
    lines = _newest_lines(records)
    omitted = len(records) - len(lines)
    head = f"[{round_no}차 기록]"
    if omitted > 0:
        return "\n".join([head, f"- 외 {omitted}건", *lines])
    return "\n".join([head, *lines])


def _paid_billing_label(sd: dict) -> str:
    """돈을 받는 AS 면 ``유상`` 과 금액을 준다. 무상이거나 아직 정하지 않았으면 빈 글이라 줄이 생기지 않는다."""
    billing = dict_at(sd, "shipment").get("as_billing")
    if not isinstance(billing, dict) or billing.get("type") != "paid":
        return ""
    amount = billing.get("amount")
    if isinstance(amount, int) and not isinstance(amount, bool) and amount > 0:
        return f"유상 ({amount:,}원)"
    return "유상"


def _as_content_text(sd: dict) -> str:
    """이번 AS 건의 접수 내용. 직원이 접수 기록을 고치면 ``as_content`` 는 옛 글로 남으므로 기록을 먼저 본다."""
    reception = current_reception_entry(sd)
    as_content = as_content_html_to_text(reception.get("text"), already_sanitized=True).strip() if reception else ""
    return as_content or str(dict_at(sd, "shipment").get("as_content") or "").strip()


def _customer_lines(order: Any, sd: dict) -> str:
    """고객명부터 연락처까지 다섯 줄. 주문 문서에 없으면 주문 표의 칸에서 읽는다."""
    customer = dict_at(sd, "parties", "customer")
    site = dict_at(sd, "site")

    customer_name = str(customer.get("name") or "").strip() or (getattr(order, "customer_name", "") or "")
    orderer_name = str(dict_at(sd, "parties", "orderer").get("name") or "").strip() or current_company().default_orderer
    phone = str(customer.get("phone") or "").strip() or (getattr(order, "phone", "") or "")
    address = (
        str(site.get("address_full") or site.get("address_main") or "").strip()
        or (getattr(order, "address", "") or "")
    )
    construction_date = (
        str(dict_at(sd, "schedule", "construction").get("date") or "").strip()
        or str(getattr(order, "erp_construction_date", "") or "").strip()
    )
    construction_label = format_schedule_date_korean(construction_date) or _NO_CONSTRUCTION_DATE

    text = _append_line("", "고객명", customer_name)
    text = _append_line(text, "발주사", orderer_name)
    text = _append_line(text, "시공일", construction_label)
    text = _append_line(text, "주  소", address)
    return _append_line(text, "연락처", phone)


def build_as_push_text(order: Any) -> str:
    """저장된 주문으로 AS 방에 보낼 글을 짓는다.

    주문 화면과 AS 화면이 함께 쓴다. 화면마다 따로 지으면 같은 주문이 다른 글로 나가므로 서버에서만 짓는다.
    기록은 이번 회차 것만 싣는다.

    Args:
        order: 보낼 주문.

    Returns:
        방에 보낼 글. AS 접수 내용이 없으면 빈 글이다. 부르는 쪽은 빈 글을 받으면 보내지 않는다.
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    as_content = _as_content_text(sd)
    if not as_content:
        return ""

    text = _customer_lines(order, sd)
    # 시공자는 위의 다섯 줄과 다른 덩어리다. 앞뒤로 한 줄을 비우고 쌍점 대신 붙임표를 쓴다.
    worker_label = _construction_worker_label(sd)
    if worker_label:
        text += f"\n시공자 - {worker_label}\n"
    text += "\n"
    text = _append_line(text, "비용", _paid_billing_label(sd))
    text = _append_line(text, "내용", as_content)
    round_block = _current_round_block(sd)
    if round_block:
        text = f"{text.rstrip()}\n\n{round_block}\n"
    return text.strip()
