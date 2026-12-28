"""수정 요청이 누구에게서 어떻게 왔는지(요청 출처 · 받은 경로)의 규칙."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from foms.services.orders.team_labels import team_label

logger = logging.getLogger(__name__)
SOURCE_CUSTOMER = "customer"
SOURCE_SALES = "sales"
REVISION_SOURCES: tuple[str, ...] = (SOURCE_CUSTOMER, SOURCE_SALES)

#: 받은 경로와 화면에 쓰는 이름. 고객이 도면을 확인해 준 경로에도 쓴다.
RECEIVED_VIA_LABELS: dict[str, str] = {"phone": "전화", "kakao": "카톡 답장", "store": "매장 방문"}
INVALID_REVISION_SOURCE = "INVALID_REVISION_SOURCE"

#: 고객이 확인해 준 내용을 적는 메모의 글자 수. 넘으면 자른다.
CUSTOMER_OK_NOTE_MAX = 200
_CUSTOMER_OK_KEYS = ("customer_ok", "customer_ok_via", "customer_ok_note")


def _blank(value: Any) -> bool:
    """값이 없거나 빈칸뿐인가."""
    return value is None or (isinstance(value, str) and not value.strip())


def parse_revision_source(data: Any) -> tuple[dict[str, str], str | None]:
    """본문에서 요청 출처와 받은 경로를 읽는다.

    Returns:
        ``(이력에 더할 칸, 오류 이름)``. 적지 않았으면 둘 다 비어 있고, 목록에 없는 값이면 오류 이름이 있다.
        받은 경로는 고객 요청에만 뜻이 있어 나머지에서는 버린다.
    """
    if not isinstance(data, Mapping):
        return {}, None
    source = data.get("source")
    via = data.get("received_via")
    if not _blank(source) and (not isinstance(source, str) or source.strip() not in REVISION_SOURCES):
        return {}, INVALID_REVISION_SOURCE
    if not _blank(via) and (not isinstance(via, str) or via.strip() not in RECEIVED_VIA_LABELS):
        return {}, INVALID_REVISION_SOURCE
    if _blank(source):
        return {}, None
    fields = {"source": source.strip()}
    if fields["source"] == SOURCE_CUSTOMER and not _blank(via):
        fields["received_via"] = via.strip()
    return fields, None


def is_customer_request(entry: Any) -> bool:
    """고객이 한 요청인가. 영업 의견과 출처가 없는 옛 요청은 아니다."""
    return isinstance(entry, Mapping) and entry.get("source") == SOURCE_CUSTOMER


def received_via_label(entry: Any) -> str:
    """받은 경로의 화면 이름. 없거나 모르는 값이면 빈 글자."""
    if not isinstance(entry, Mapping):
        return ""
    return RECEIVED_VIA_LABELS.get(str(entry.get("received_via") or ""), "")


def revision_source_tag(entry: Any, round_no: int) -> str:
    """고객 요청이면 "고객 요청 · 1차 · 카톡 답장", 아니면 빈 글자. 받은 경로를 모르면 뺀다."""
    if not is_customer_request(entry):
        return ""
    parts = ["고객 요청"]
    if round_no and round_no > 0:
        parts.append(f"{round_no}차")
    via = received_via_label(entry)
    if via:
        parts.append(via)
    return " · ".join(parts)


#: 요청 줄에 붙이는 짧은 팀 이름. 생산 화면의 "영업 홍길동"과 같은 말을 쓴다. 여기 없으면 팀 이름을 그대로 쓴다.
_SHORT_TEAM: dict[str, str] = {"SALES": "영업", "CS": "CS"}


def staff_request_tag(entry: Any, team: Any) -> str:
    """직원이 한 요청에 붙이는 "수정 요청 · 영업". 도면팀이 어느 팀의 요청인지 알아보게 한다.

    고객 요청에는 따로 붙는 말이 있어 빈 글자를 준다. 지워진 계정처럼 팀을 모를 때도 그렇다.
    """
    key = str(team or "").strip()
    if is_customer_request(entry) or not key:
        return ""
    return f"수정 요청 · {_SHORT_TEAM.get(key) or team_label(key)}"


def notification_title(fields: Any, *, edited: bool = False) -> str:
    """도면팀이 받는 알림의 제목."""
    customer = is_customer_request(fields)
    if edited:
        return "고객 요청 · 수정요청 고침" if customer else "도면 수정요청 고침"
    return "고객 요청 · 도면 수정" if customer else "도면 수정 요청"


def notification_message_prefix(fields: Any) -> str:
    """알림 글 앞에 붙이는 "[고객 요청 · 카톡 답장] ". 고객 요청이 아니면 빈 글자."""
    if not is_customer_request(fields):
        return ""
    via = received_via_label(fields)
    return f"[고객 요청 · {via}] " if via else "[고객 요청] "


def request_rounds(history: Any) -> dict[int, int]:
    """수정 요청이 있는 자리마다 몇 차 도면을 보고 한 요청인지 센다.

    요청 바로 앞의 도면 전달을 찾고, 그 전달보다 먼저 온 요청 수에 1 을 더한다. 전달하기 전에 온 요청은 0 이다.
    도면을 고객에게 보낼 때 세는 차수와 같다.
    """
    out: dict[int, int] = {}
    if not isinstance(history, list):
        return out
    requests_seen = 0
    round_now = 0
    for idx, h in enumerate(history):
        if not isinstance(h, Mapping):
            continue
        action = h.get("action")
        if action == "TRANSFER":
            round_now = 1 + requests_seen
        elif action == "REQUEST_REVISION":
            out[idx] = round_now
            requests_seen += 1
    return out


def attach_customer_ok(sd: Any, body: Any) -> None:
    """마지막 도면 확정 이력에 고객이 확인해 준 내용(``customer_ok``)을 붙인다.

    본문에 그 칸이 하나도 없으면 아무것도 하지 않는다. 목록에 없는 확인 경로는 버리고 경고를 남긴다.
    ``sd`` 를 바로 고치므로 주문 문서를 베껴서 넘긴다.
    """
    if not isinstance(sd, dict) or not isinstance(body, Mapping):
        return
    if not any(key in body for key in _CUSTOMER_OK_KEYS):
        return
    history = sd.get("drawing_transfer_history")
    if not isinstance(history, list):
        return
    target = next((h for h in reversed(history)
                   if isinstance(h, dict) and h.get("action") == "CONFIRM_RECEIPT"), None)
    if target is None:
        return
    via_raw = body.get("customer_ok_via")
    via = via_raw.strip() if isinstance(via_raw, str) and via_raw.strip() in RECEIVED_VIA_LABELS else None
    if via is None and not _blank(via_raw):
        logger.warning("customer_ok_via 목록 밖 값을 버림: %r", via_raw)
    note_raw = body.get("customer_ok_note")
    note = note_raw.strip()[:CUSTOMER_OK_NOTE_MAX] if isinstance(note_raw, str) else ""
    target["customer_ok"] = {
        "confirmed_by_customer": bool(body.get("customer_ok")),
        "via": via,
        "note": note,
    }


__all__ = [
    "CUSTOMER_OK_NOTE_MAX",
    "INVALID_REVISION_SOURCE",
    "RECEIVED_VIA_LABELS",
    "REVISION_SOURCES",
    "SOURCE_CUSTOMER",
    "SOURCE_SALES",
    "attach_customer_ok",
    "is_customer_request",
    "notification_message_prefix",
    "notification_title",
    "parse_revision_source",
    "received_via_label",
    "request_rounds",
    "revision_source_tag",
    "staff_request_tag",
]
