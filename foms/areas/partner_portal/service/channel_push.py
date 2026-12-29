"""협력사가 발주방에 보내는 글."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.partner_portal.service.measure_ready import PRE_DRAWING_STAGES
from foms.areas.partner_portal.service.schedule_request import pending_request
from foms.services.auth.partner_scope import partner_approved
from foms.services.channel_as_message import format_schedule_date_korean
from foms.services.channel_measure_message import build_measure_push_text, slice_for_channel_push
from foms.services.orders.construction_type import partner_load_date

#: 협력사가 쓰는 PUSH 종류 → (이력 칸 — ERP 와 같다, 화면 이름).
KINDS = {
    "measurement": ("channeltalk_push", "영발"),
    "drawing": ("channeltalk_push_drawing", "발주"),
}

# 승인 단추 글자("이대로 만들어 주세요")를 그대로 쓰지 않는다 — 그 글자가 화면에 있으면 승인 차례로 읽힌다.
DRAWING_CLOSED_REASON = "생산으로 넘어간 뒤에 보낼 수 있습니다."
MEASURE_CLOSED_REASON = "실측 끝 · 도면 요청을 누르면 영발방으로 같이 갑니다."

#: 실측 예정 때 빈 영발이 먼저 나간 주문 — 실측 뒤 영발 첫 줄 · 재전송 메모(영발방에서 앞의 빈 글과 가른다).
MEASURE_DONE_PREFIX = "[실측 완료]"
MEASURE_DONE_NOTE = "[실측 완료] 치수와 내용을 넣었습니다"
_NO_CONSTRUCTION_LINE = "시공일 : 상담"
_KST = datetime.timezone(datetime.timedelta(hours=9))


def _sd(order: Any) -> dict:
    return order.structured_data if isinstance(order.structured_data, dict) else {}


def drawing_push_open(order: Any) -> bool:
    """발주 PUSH 를 열까 — 협력사가 확정한 도면을 저희가 최종으로 올려 생산으로 넘긴 뒤에만."""
    stage = (getattr(order, "erp_stage_code", None) or "").upper()
    return partner_approved(_sd(order)) and stage not in (*PRE_DRAWING_STAGES, "DRAWING", "CONFIRM")


def build_partner_push_text(order: Any, prefix: str = "") -> str:
    """영발 · 발주방에 보낼 글(두 방 같은 글 — ERP 와 같다). ``prefix`` 는 첫 줄로 붙인다."""
    sd = _sd(order)
    text = slice_for_channel_push(build_measure_push_text(sd, load_date=partner_load_date(order)))
    request = pending_request(sd, getattr(order, "erp_stage_code", None) or "")
    if request:
        wish = " ".join(v for v in (format_schedule_date_korean(request.get("date")), str(request.get("time") or "")) if v)
        text = text.replace(_NO_CONSTRUCTION_LINE, f"시공일 : 협력사 희망 {wish} · 확정 대기", 1)
    return f"{prefix}\n{text}" if prefix else text


def sent_label(raw: Any) -> str:
    """이력의 UTC 시각 → '10/29 14:05'(한국 시간). 읽지 못하면 빈 문자열."""
    try:
        at = datetime.datetime.fromisoformat(str(raw))
    except (TypeError, ValueError):
        return ""
    if at.tzinfo is None:
        at = at.replace(tzinfo=datetime.timezone.utc)
    at = at.astimezone(_KST)
    return f"{at.month}/{at.day} {at:%H:%M}"


def push_state(order: Any) -> dict[str, dict[str, Any]]:
    """종류별 {pushed, sent_label, open, reason} — 화면 버튼과 API 가 같은 판정을 쓴다."""
    sd = _sd(order)
    measured = (getattr(order, "erp_stage_code", None) or "").upper() not in PRE_DRAWING_STAGES
    state = {}
    for kind, (history_key, _label) in KINDS.items():
        history = sd.get(history_key) if isinstance(sd.get(history_key), dict) else {}
        is_open = measured if kind == "measurement" else drawing_push_open(order)
        state[kind] = {
            "pushed": bool(history.get("pushed")),
            "sent_label": sent_label(history.get("sent_at")) if history.get("pushed") else "",
            "open": is_open,
            "reason": "" if is_open else (MEASURE_CLOSED_REASON if kind == "measurement" else DRAWING_CLOSED_REASON),
        }
    return state
