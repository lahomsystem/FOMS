"""고객에게 보내기 창에 보일 값의 규칙."""

from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, NamedTuple

from foms.areas.drawing_base.service.confirm_drawing_gate import normalize_stage_code
from foms.areas.drawing_confirm.service.customer_send import (
    RoundInfo,
    drawing_round_info,
    empty_customer_send_view,
    round_text,
    share_doc_label,
)
from foms.areas.drawing_confirm.service.customer_send_bar import build_customer_send_bar
from foms.areas.drawing_confirm.service.customer_sent_state import (
    FALLBACK_SMS_LABEL,
    Send,
    SentState,
    in_window,
    load_send_records,
    read_sent_state,
)
from foms.areas.drawing_confirm.service.handover_view import apply_handover_to_bar, build_handover_view
from foms.areas.drawing_confirm.service.revision_edit import (
    can_edit_revision_request,
    edit_revision_prefill,
    editable_revision_request,
)
from foms.areas.drawing_confirm.service.revision_source import request_rounds
from foms.core.settings import env_bool
from foms.services import kakao_alimtalk as ka
from foms.services.datetime_kst import format_datetime_kst, get_today_kst, parse_datetime_utc
from foms.services.erp_policy import STAGE_NAME_TO_CODE
from foms.services.orders.quest_approve_authz import quest_approve_allowed
from foms.services.orders.quest_transition_service import find_stage_quest_for_approve
from foms.services.share_consult import consult_template_id

#: ``foms/api/share.py`` 의 ``_BOTH_TEMPLATE_ENV_PREFIX`` 와 같아야 한다(시험이 지킨다). service 는 주소 쪽 코드를
#: 부를 수 없어 같은 값을 따로 적어 둔다.
BOTH_TEMPLATE_ENV_PREFIX = "SOLAPI_TEMPLATE_SHARE_BOTH_ID_"

#: "알림톡으로" · "회사 문자로"(받침 있는 말 뒤에는 '으로').
_CHANNEL_WITH = {"알림톡": "알림톡으로", "회사 문자": "회사 문자로", "카톡 실패 → 문자": "카톡이 안 돼 문자로"}
_FALLBACK_SMS_LABEL = FALLBACK_SMS_LABEL

_ERROR_LABELS = {
    "invalid_phone": "번호 오류", "auth": "인증 오류", "balance": "잔액 부족",
    "template_mismatch": "템플릿 오류", "length_exceeded": "길이 초과", "unknown": "알 수 없는 오류",
}
LINK_ONLY_NOTE = "링크를 만들었어요(직접 보낸 경우 보냈는지는 기록되지 않아요)"
_SALES_ROLES = ("ADMIN", "MANAGER", "STAFF")
_CODE_TO_STAGE_NAME = {v: k for k, v in STAGE_NAME_TO_CODE.items()}


def _when(dt: datetime.datetime | None) -> str:
    """오늘이면 "HH:MM", 아니면 "MM-DD HH:MM"(KST)."""
    if dt is None:
        return ""
    today = get_today_kst().strftime("%m-%d")
    day = format_datetime_kst(dt, "%m-%d") or ""
    return format_datetime_kst(dt, "%H:%M" if day == today else "%m-%d %H:%M") or ""


def _when_long(dt: datetime.datetime | None) -> str:
    text = _when(dt)
    return f"오늘 {text}" if text and len(text) == 5 else text


def can_approve_after_confirm(user: Any, order: Any, sd: Any) -> bool:
    """확정한 뒤 이 사람이 고객컨펌을 승인할 수 있나.

    단계가 도면이나 고객컨펌일 때만 참일 수 있다. 생산으로 넘어간 뒤 고쳐 다시 확정할 때는 거짓이다.
    퀘스트는 승인 주소와 같은 함수로 골라, 화면과 서버의 답이 어긋나지 않는다.
    """
    if user is None:
        return False
    stage = normalize_stage_code(((sd or {}).get("workflow") or {}).get("stage") if isinstance(sd, Mapping)
                                 else None)
    if stage not in ("DRAWING", "CONFIRM"):
        return False
    quest, _ = find_stage_quest_for_approve(sd or {}, _CODE_TO_STAGE_NAME.get("CONFIRM", "CONFIRM"), "CONFIRM")
    return bool(quest_approve_allowed(user, order, "CONFIRM", quest))


def _views_part(views: int, last_viewed: datetime.datetime | None) -> str:
    if views > 0:
        return f" · 링크 열림 {views}번"
    if last_viewed is not None:
        return f" · 링크 열림 · 마지막 {_when(last_viewed)}"
    return ""


def failed_text(attempt: Send | None, when: str | None = None) -> str:
    """마지막 시도가 성공이 아닐 때 화면에 적는 글. 시도가 없거나 보냈으면 "".

    Args:
        attempt: 마지막 시도.
        when: 시도한 때를 적을 글. 안 주면 도면 작업실에서 쓰는 꼴로 적는다.
    """
    if attempt is None or attempt.status == "sent":
        return ""
    when = _when(attempt.at) if when is None else when
    if attempt.status == "in_flight":
        return f"{when} {attempt.channel} 보내는 중이었음(결과 모름)"
    if attempt.error == "network":
        return f"{when} {attempt.channel} 결과 확인 안 됨"
    return f"{when} {attempt.channel} 실패 · {_ERROR_LABELS.get(attempt.error, attempt.error or '사유 모름')}"


def _history_without_last_transfer(sd: Mapping[str, Any]) -> dict[str, Any]:
    history = [h for h in (sd.get("drawing_transfer_history") or []) if isinstance(h, Mapping)]
    idx = max((i for i, h in enumerate(history) if h.get("action") == "TRANSFER"), default=None)
    if idx is not None:
        history = history[:idx] + history[idx + 1:]
    return {"drawing_transfer_history": history}


def _cancel_warnings(sd: Mapping[str, Any], info: RoundInfo, detail: str) -> tuple[str, str]:
    rt = round_text(info.round)
    after = drawing_round_info(_history_without_last_transfer(sd))
    if after.transfer_count == 0:
        consequence = "취소하면 고객 화면에서도 도면이 사라져요."
    elif after.round == info.round:
        consequence = "취소하면 고객 화면에서도 이번에 더 올린 도면이 빠지고 앞 전달본이 다시 보여요."
    else:
        consequence = f"취소하면 고객 화면에서도 {rt}가 사라지고 {round_text(after.round)}가 다시 보여요."
    base = f"영업이 이 {rt} 도면을 고객에게 이미 보냈어요({detail}). {consequence} "
    # PC·모바일 둘 다 전달 취소 창에 [영업에게 먼저 알리기](긴급 호출 창) 버튼이 있다.
    text = base + "영업에게 먼저 알리려면 [영업에게 먼저 알리기]를 누르세요. 그래도 전달을 취소할까요?"
    return text, text


def _prev_summary(sd: Mapping[str, Any], info: RoundInfo, sends: tuple[Send, ...],
                  times: dict[int, list[str]], round_dt: datetime.datetime | None) -> str:
    if info.round < 2:
        return ""
    prev = info.round - 1
    prev_times = times.get(prev) or [""]
    cur_times = times.get(info.round) or []
    hi = (parse_datetime_utc(cur_times[0]) if cur_times and cur_times[0] else None) or round_dt
    history = [h if isinstance(h, Mapping) else {} for h in (sd.get("drawing_transfer_history") or [])]
    rounds = request_rounds(history)
    # 수정 요청은 출처(고객·영업)로 나누지 않고 한 줄로 센다.
    requests = sum(1 for r in rounds.values() if r == prev)
    sent = any(s.status == "sent" and (s.tagged_round == prev if s.tagged_round_at is not None
                                       else in_window(s.at, prev_times[0], hi)) for s in sends)
    parts = [f"{prev}차", "보냄" if sent else "안 보냄"]
    if requests:
        parts.append(f"수정요청 {requests}건")
    return " · ".join(parts)


def _steps(*, arrival_label: str, file_count: int, round_dt: datetime.datetime | None,
           sent: Send | None, link_only_at: datetime.datetime | None, views: int,
           last_viewed: datetime.datetime | None, drawing_status: str,
           earlier: Send | None = None) -> list[dict[str, str]]:
    answered = drawing_status in ("RETURNED", "CONFIRMED")
    delivered = sent is not None or link_only_at is not None
    steps = [{"label": arrival_label, "sub": f"도면 {file_count}장", "when": _when(round_dt), "state": "done"}]
    if sent is not None:
        steps.append({"label": "고객에게 보냄", "sub": sent.channel, "when": _when(sent.at), "state": "done"})
    elif link_only_at is not None:
        steps.append({"label": "링크를 만들었어요", "sub": "직접 보낸 경우 보냈는지는 기록되지 않아요",
                      "when": _when(link_only_at), "state": "done"})
    else:
        sub = (f"추가 전달분 아직 안 보냄 · 앞 전달분 {_when(earlier.at)} {earlier.channel} 보냄" if earlier
               else "아직 안 보냄")
        steps.append({"label": "고객에게 보내기", "sub": sub, "when": "",
                      "state": "wait" if answered else "now"})
    view_sub = (f"{views}번 · 마지막 {_when(last_viewed)}" if views and last_viewed
                else (f"{views}번" if views else (f"마지막 {_when(last_viewed)}" if last_viewed else "")))
    steps.append({"label": "링크 열림", "sub": view_sub, "when": _when(last_viewed),
                  "state": "done" if (answered and delivered) else ("now" if delivered else "wait")})
    answer_sub = {"RETURNED": "수정요청", "CONFIRMED": "확정"}.get(drawing_status, "고치기 또는 OK")
    steps.append({"label": "고객 답", "sub": answer_sub, "when": "", "state": "done" if answered else "wait"})
    return steps


class _Basis(NamedTuple):
    """화면값 여러 칸이 함께 쓰는 값."""

    sd: Mapping[str, Any]
    status: str  # 도면 상태(대문자)
    info: RoundInfo
    round_dt: datetime.datetime | None  # 이번 회차 도면이 온 시각
    file_count: int
    sales_side: bool
    can_send: bool
    arrival_label: str


def _basis(sd: Any, drawing_status: str, sales_side: bool) -> _Basis:
    """주문 문서에서 여러 칸이 함께 쓸 값을 한 번만 셈한다."""
    sd = sd if isinstance(sd, Mapping) else {}
    status = (drawing_status or "").upper()
    info = drawing_round_info(sd)
    file_count = len([f for f in (sd.get("drawing_current_files") or []) if f])
    arrival_label = ((f"{info.round}차 추가 전달 도착" if info.is_append else f"{info.round}차 도착")
                     if info.round else "")
    return _Basis(
        sd=sd, status=status, info=info,
        round_dt=parse_datetime_utc(info.round_at) if info.round_at else None,
        file_count=file_count, sales_side=sales_side,
        can_send=bool(sales_side and status in ("TRANSFERRED", "CONFIRMED") and file_count > 0),
        arrival_label=arrival_label,
    )


def _order_fields(basis: _Basis, user: Any) -> dict[str, Any]:
    """발송 기록을 읽지 않고 주문만으로 정하는 칸들(회차 · 번호 · 문서 이름)."""
    sd, info, round_dt, can_send = basis.sd, basis.info, basis.round_dt, basis.can_send
    phone = ka.extract_valid_phone(dict(sd))
    brand = ka.resolve_brand(dict(sd))
    return {
        "round": info.round, "round_text": round_text(info.round), "round_at": info.round_at,
        "is_append": info.is_append,
        "arrived_at_text": format_datetime_kst(round_dt, "%m-%d %H:%M") or "" if round_dt else "",
        "arrival_label": basis.arrival_label, "can_send": can_send, "has_phone": bool(phone),
        "phone_masked": ka._mask_phone(phone) if phone else "",
        "can_change_phone": can_send,
        "can_save_phone": bool(can_send and env_bool("FOMS_INLINE_EDIT_ENABLED")
                               and str(getattr(user, "role", "") or "").upper() in _SALES_ROLES),
        "doc_label_drawing": share_doc_label(sd, "drawing"), "doc_label_bundle": share_doc_label(sd, "bundle"),
        "bundle_both_template": bool(ka._env(BOTH_TEMPLATE_ENV_PREFIX + brand)),
        # '상담 먼저' 템플릿이 켜져 있으면 알림톡은 링크 없이 가고, 계약서만 보내기·따로 보내기를 고른다.
        "consult_template": bool(consult_template_id(brand)),
    }


def _sent_fields(basis: _Basis, state: SentState) -> dict[str, Any]:
    """발송 기록으로 정하는 칸들."""
    earlier, link_only_at = state.earlier, state.link_only_at
    views_part = _views_part(state.views, state.last_viewed)
    return {
        "sent_this_round": state.sent is not None, "views": state.views,
        "sent_earlier_text": f"{_when(earlier.at)} {earlier.channel}" if earlier else "",
        "last_attempt_state": state.attempt_state,
        "last_viewed_text": _when(state.last_viewed),
        "link_only_text": f"{_when(link_only_at)} {LINK_ONLY_NOTE}" if link_only_at else "",
        "failed_text": failed_text(state.latest_attempt),
        "prev_summary": _prev_summary(basis.sd, basis.info, state.sends, state.round_times, basis.round_dt),
        "steps": _steps(arrival_label=basis.arrival_label, file_count=basis.file_count, round_dt=basis.round_dt,
                        sent=state.sent, link_only_at=link_only_at, views=state.views,
                        last_viewed=state.last_viewed, drawing_status=basis.status, earlier=earlier),
        "sent_text": _sent_text(state),
        "status_line": _status_line(basis, state, views_part),
        "turn_hint": _turn_hint(basis, state.sent, views_part),
        **_cancel_fields(basis, state, views_part),
    }


def _sent_text(state: SentState) -> str:
    """이번 회차에 언제 무엇으로 보냈고 링크를 열어 봤는지. 보내지 않았으면 ""."""
    sent, views, last_viewed = state.sent, state.views, state.last_viewed
    if sent is None:
        return ""
    views_sentence = (f"링크가 {views}번 열렸어요" if views
                      else (f"링크 열림 · 마지막 {_when(last_viewed)}" if last_viewed else "아직 링크가 안 열렸어요"))
    joiner = "보냈고 " if views else "보냈어요 · "
    return f"{_when_long(sent.at)} {_CHANNEL_WITH.get(sent.channel, sent.channel)} {joiner}{views_sentence}"


def _status_line(basis: _Basis, state: SentState, views_part: str) -> str:
    """영업이 고객에게 보냈는지 알리는 한 줄."""
    sent, earlier = state.sent, state.earlier
    if sent is not None:
        said = f"보냄 {_when(sent.at)} {sent.channel}{views_part}"
    elif state.latest_attempt is not None:
        said = failed_text(state.latest_attempt)
    elif earlier is not None:
        said = f"보냄 {_when(earlier.at)} {earlier.channel}{views_part} · 추가 전달분은 아직 안 보냄"
    elif state.link_only_at is not None:
        said = f"링크만 만듦 {_when(state.link_only_at)}{views_part}"
    else:
        said = "아직 안 보냄"
    return f"영업 → 고객 · {round_text(basis.info.round)} {said}"


def _cancel_fields(basis: _Basis, state: SentState, views_part: str) -> dict[str, str]:
    """고객에게 이미 보낸 도면의 전달을 취소하려 할 때 알릴 글. 알릴 것이 없으면 빈 사전."""
    # 이번 도면을 보내려다 실패했으면 앞 전달분을 보냈더라도 알리지 않는다.
    told = state.sent or (state.earlier if state.latest_attempt is None else None)
    if told is None or basis.status != "TRANSFERRED":
        return {}
    pc, mobile = _cancel_warnings(basis.sd, basis.info, f"{_when(told.at)} {told.channel}{views_part}")
    return {"cancel_warning_text_pc": pc, "cancel_warning_text_mobile": mobile}


def _turn_hint(basis: _Basis, sent: Send | None, views_part: str) -> str:
    """영업에게 지금 할 일을 알리는 글. 도면이 와 있을 때만 있다."""
    if not basis.sales_side or basis.status != "TRANSFERRED":
        return ""
    if sent:
        return f"고객 답 기다리는 중 · {_when(sent.at)} {sent.channel}{views_part}"
    first = basis.info.round == 1 and not basis.info.is_append
    return ("1차 초안 도착" if first else basis.arrival_label) + " · 고객에게 보여 줄 차례"


def build_customer_send_view(
    db: Any, order: Any, sd: Mapping[str, Any], user: Any, *,
    drawing_status: str, sales_side: bool, can_confirm_receipt: bool, can_cancel_revision: bool,
    is_admin: bool, is_drawing_participant: bool, drawing_mobile_buttons: int,
) -> dict[str, Any]:
    """작업실 상세 ``customer_send`` 화면값(키는 ``empty_customer_send_view`` 와 같다)."""
    view = empty_customer_send_view()
    basis = _basis(sd, drawing_status, sales_side)
    sd = basis.sd
    view.update(_order_fields(basis, user))
    view.update(
        can_customer_ok=bool(can_confirm_receipt),
        can_approve_after_confirm=can_approve_after_confirm(user, order, sd),
    )
    if basis.info.round > 0:
        events, tokens = load_send_records(db, [int(order.id)])[int(order.id)]
        view.update(_sent_fields(basis, read_sent_state(sd, basis.info, events, tokens)))

    _idx, entry = editable_revision_request(sd)
    can_edit = can_edit_revision_request(user, entry, is_admin=is_admin, sales_side=sales_side)
    view["edit_revision"] = edit_revision_prefill(int(order.id), entry) if can_edit else {}
    bar = build_customer_send_bar(
        drawing_status=basis.status, stage_code=(sd.get("workflow") or {}).get("stage"), sales_side=sales_side,
        can_send=basis.can_send, sent_this_round=view["sent_this_round"], can_confirm_receipt=can_confirm_receipt,
        can_cancel_revision=can_cancel_revision, can_edit_revision=can_edit,
        can_approve_after_confirm=bool(view["can_approve_after_confirm"]),
        show_urgent_call=bool(is_drawing_participant), drawing_mobile_buttons=drawing_mobile_buttons,
    )
    # 고객컨펌 뒤 생산으로 넘기기 — 최종 도면을 다 안 올렸으면 [생산으로 넘기기]를 끈다.
    view["handover"] = build_handover_view(order, sd, drawing_status=basis.status)
    view["bar"] = apply_handover_to_bar(bar, view["handover"])
    return view


__all__ = [
    "BOTH_TEMPLATE_ENV_PREFIX", "LINK_ONLY_NOTE", "build_customer_send_view", "can_approve_after_confirm",
    "failed_text",
]
