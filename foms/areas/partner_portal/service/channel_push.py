"""협력사가 발주방에 보내는 글."""

from __future__ import annotations

import datetime
from typing import Any

from foms.areas.partner_portal.queries.channel_push import stage_entries
from foms.areas.partner_portal.service.measure_ready import PRE_DRAWING_STAGES
from foms.areas.partner_portal.service.schedule_request import pending_request
from foms.core.settings import env_bool, is_production
from foms.services.auth.partner_scope import partner_approved
from foms.services.channel_as_message import format_schedule_date_korean
from foms.services.channel_measure_message import build_measure_push_text, slice_for_channel_push
from foms.services.orders.construction_type import partner_load_date
from models import OrderEvent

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

#: 도면 단계로 들어온 뒤 화면이 영발을 보내기를 기다리는 시간. 이만큼 지나도 없으면 서버가 보낸다.
CATCH_UP_AFTER = datetime.timedelta(minutes=10)

#: 들어온 지 이보다 오래된 주문은 챙기지 않는다 — 지난 주문이 뒤늦게 영발방에 나가지 않게.
CATCH_UP_WITHIN = datetime.timedelta(hours=24)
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


def measure_catch_up_on() -> bool:
    """빠진 영발을 서버가 챙겨 보낼까. 운영에서만 켜져 있다 — 스테이징도 영발방 번호가 진짜 직원 방이다."""
    return env_bool("FOMS_PARTNER_MEASURE_CATCH_UP", default=is_production())


def _entered_drawing(event: OrderEvent) -> bool:
    """협력사가 주문을 도면 단계로 넣은 기록인가 — 바로 저장했거나 "실측 끝 · 도면 요청"을 눌렀다."""
    payload = event.payload if isinstance(event.payload, dict) else {}
    if event.event_type == "ORDER_CREATED":
        return payload.get("status") == "DRAWING"
    return payload.get("to") == "DRAWING" and payload.get("source_screen") == "partner_portal"


def unsent_measure_orders(db, now: datetime.datetime) -> list[tuple[int, int | None]]:
    """도면 단계로 들어온 지 10분이 지났는데 영발이 없는 협력사 주문(먼저 들어온 것부터).

    Args:
        db: 세션(읽기만 한다).
        now: 지금(UTC, 시간대 표시 없음 — ``order_events.created_at`` 과 같은 꼴).

    Returns:
        ``[(주문 번호, 그 주문을 도면 단계로 넣은 사람 번호)]``.
    """
    found: dict[int, int | None] = {}
    for order, event in stage_entries(db, now - CATCH_UP_WITHIN, now - CATCH_UP_AFTER):
        state = push_state(order)["measurement"]
        if _entered_drawing(event) and state["open"] and not state["pushed"]:
            found[order.id] = event.created_by_user_id
    return list(found.items())
