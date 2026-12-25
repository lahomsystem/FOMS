"""고객에게 도면 보내기의 규칙.

회차는 전달이 없으면 0 이고, 있으면 마지막 전달 앞의 수정 요청 수에 1 을 더한다. 수정 요청 없이 더 보낸 도면은
같은 회차의 추가 전달이다. 요청이나 전달을 취소하면 그 줄이 이력에서 빠지므로, 남은 줄만 세면 취소까지 맞는다.
"""

from __future__ import annotations

from typing import Any, Mapping, NamedTuple

from foms.areas.drawing_confirm.service.handover_view import empty_handover_view
from foms.core.settings import env_text
from foms.services import kakao_alimtalk as ka

# 버튼 이름들. PC 결정 바와 모바일 하단 바가 같은 목록을 그린다.
BAR_KEYS: tuple[str, ...] = (
    "send", "resend", "rev_customer", "rev_sales", "ok", "ok_no_customer", "rev_post",
    "approve_confirm", "production", "cancel_revision", "edit_revision", "urgent_call",
)

# 버튼 하나에 담는 칸. slot 은 모바일 바에 두면 "main", [더 보기]로 보내면 "more" 다.
BAR_ITEM_FIELDS: tuple[str, ...] = ("key", "label", "tone", "slot")

# 회차 이름 스위치가 꺼져 있을 때 고객에게 보이는 문서 이름.
_DEFAULT_DOC_LABEL_DRAWING = "도면"
_DEFAULT_DOC_LABEL_BUNDLE = "도면·계약서"


class RoundInfo(NamedTuple):
    round: int
    round_at: str
    transfer_count: int
    is_append: bool
    revisions_before: int


def _history(sd: Mapping[str, Any] | None) -> list[dict]:
    if not isinstance(sd, Mapping):
        return []
    raw = sd.get("drawing_transfer_history")
    if not isinstance(raw, list):
        return []
    return [h for h in raw if isinstance(h, dict)]


def _transfer_at(entry: Mapping[str, Any]) -> str:
    return str(entry.get("transferred_at") or entry.get("at") or "").strip()


def drawing_round_info(sd: Mapping[str, Any] | None) -> RoundInfo:
    """이력을 한 번 훑어 지금 회차를 정한다. 화면의 모든 "N차"와 고객 문서 이름이 이 값을 쓴다."""
    history = _history(sd)
    # 고객컨펌 단계 최종 도면 올림(``final_upload`` 가 있는 줄)은 영업 · 고객에게 가는 회차가 아니다 — 세지 않는다.
    transfer_idx = [i for i, h in enumerate(history) if h.get("action") == "TRANSFER" and not h.get("final_upload")]
    if not transfer_idx:
        return RoundInfo(round=0, round_at="", transfer_count=0, is_append=False, revisions_before=0)
    last = transfer_idx[-1]
    revisions_before = sum(1 for h in history[:last] if h.get("action") == "REQUEST_REVISION")
    is_append = False
    if len(transfer_idx) > 1:
        prev = transfer_idx[-2]
        is_append = not any(h.get("action") == "REQUEST_REVISION" for h in history[prev + 1:last])
    return RoundInfo(
        round=1 + revisions_before,
        round_at=_transfer_at(history[last]),
        transfer_count=len(transfer_idx),
        is_append=is_append,
        revisions_before=revisions_before,
    )


def round_text(round_no: int) -> str:
    """"2차"(0 이면 "")."""
    return f"{round_no}차" if round_no > 0 else ""


def empty_customer_send_view() -> dict[str, Any]:
    """``customer_send`` 의 모든 칸을 빈 값으로 채워 새로 만든다. 템플릿은 없는 칸을 읽으면 멈추므로 늘 다 있어야 한다."""
    return {
        # 회차
        "round": 0,
        "round_text": "",
        "round_at": "",
        "is_append": False,
        "arrived_at_text": "",
        "arrival_label": "",
        # 보내기 가능·번호
        "can_send": False,
        "has_phone": False,
        "phone_masked": "",
        "can_change_phone": False,
        "can_save_phone": False,
        # 이번 회차 발송·열람
        "sent_this_round": False,
        "sent_text": "",
        # 추가 전달 뒤: 같은 회차 앞 전달분을 보낸 시각·경로("11:52 알림톡"). 없으면 "".
        "sent_earlier_text": "",
        # 이번 회차 마지막 시도 결과 — "sent" | "failed" | "unsure"(network·보내는 중) | ""(시도 없음).
        "last_attempt_state": "",
        "link_only_text": "",
        "failed_text": "",
        "views": 0,
        "last_viewed_text": "",
        "status_line": "",
        "turn_hint": "",
        "steps": [],
        "prev_summary": "",
        # 시트 미리보기
        "doc_label_drawing": _DEFAULT_DOC_LABEL_DRAWING,
        "doc_label_bundle": _DEFAULT_DOC_LABEL_BUNDLE,
        "bundle_both_template": False,
        # 상담 먼저 알림톡 — 켜지면 [계약서만]·[한 번에/따로따로]가 보인다
        "consult_template": False,
        # 고객 OK · 컨펌
        "can_customer_ok": False,
        "can_approve_after_confirm": False,
        # 버튼 목록
        "bar": [],
        # 요청 고치기 미리 채움
        "edit_revision": {},
        # 전달 취소 경고
        "cancel_warning_text_pc": "",
        "cancel_warning_text_mobile": "",
        # 고객컨펌 뒤 생산으로 넘기기 — ``build_handover_view`` 가 채운다
        "handover": empty_handover_view(),
    }


CUSTOMER_SEND_KEYS: tuple[str, ...] = tuple(empty_customer_send_view())

# ── 고객 문서 이름(알림톡 ``#{문서종류}`` · 문자 본문 · 공유 화면 제목) ──────────
#: ``"1"`` 일 때만 켜진다. 없거나 다른 값이면 늘 같은 이름을 쓴다. 배포하지 않고도 되돌릴 수 있다.
SHARE_ROUND_DOC_LABEL_ENV = "FOMS_SHARE_ROUND_DOC_LABEL"

#: 스위치가 꺼져 있을 때의 문서 이름.
_FIXED_DOC_LABELS = {"drawing": _DEFAULT_DOC_LABEL_DRAWING, "estimate": "견적서",
                     "bundle": _DEFAULT_DOC_LABEL_BUNDLE}


def round_doc_label_enabled() -> bool:
    """회차 이름 스위치가 켜졌나. ``true`` 나 ``on`` 은 켜짐으로 보지 않으므로 ``env_bool`` 로 읽지 않는다."""
    return env_text(SHARE_ROUND_DOC_LABEL_ENV) == "1"


def share_doc_label(sd: Mapping[str, Any] | None, kind: str) -> str:
    """고객에게 보이는 문서 이름. 스위치가 켜지고 회차 2 이상이면 "수정 도면(N차)"."""
    fixed = _FIXED_DOC_LABELS.get(kind, "문서")
    if kind not in ("drawing", "bundle") or not round_doc_label_enabled():
        return fixed
    info = drawing_round_info(sd)
    if info.round < 2:
        return fixed
    drawing = f"수정 도면({info.round}차)"
    return drawing if kind == "drawing" else f"{drawing}·계약서"


def share_round_label(sd: Mapping[str, Any] | None) -> str:
    """공유 화면 제목 앞 회차("2차") — 스위치가 켜지고 회차 2 이상일 때만, 아니면 ""."""
    if not round_doc_label_enabled():
        return ""
    info = drawing_round_info(sd)
    return round_text(info.round) if info.round >= 2 else ""


# ── 발송 이벤트 표지 · 이번 발송 번호 ─────────────────────────────────────────────
#: 어느 화면에서 보냈는지로 받는 값. 여기에 없는 값은 기록하지 않는다.
SEND_SOURCE_SCREENS: tuple[str, ...] = ("drawing_tab",)

#: 보내기 창에서 바꾼 번호가 틀렸을 때의 오류 코드(발송 주소가 400 으로 답한다).
INVALID_PHONE = "INVALID_PHONE"


def send_event_tags(sd: Mapping[str, Any] | None, body: Any) -> dict[str, Any]:
    """발송 기록에 함께 적을 회차 표지 ``{round_at, round[, source_screen]}``.

    몇 차에 보냈는지는 시각이 아니라 이 표지로 가린다. 전달을 취소하면 마지막 전달이 이력에서 빠질 뿐이라,
    시각만 견주면 취소한 회차에 보낸 것이 앞 회차에 보낸 것으로 잡힌다.
    """
    info = drawing_round_info(sd)
    tags: dict[str, Any] = {"round_at": info.round_at, "round": info.round}
    screen = body.get("source_screen") if isinstance(body, Mapping) else None
    if isinstance(screen, str) and screen in SEND_SOURCE_SCREENS:
        tags["source_screen"] = screen
    return tags


def resolve_send_phone(sd: Mapping[str, Any] | None, body: Any) -> tuple[str | None, bool, str | None]:
    """이번에 보낼 고객 전화번호. 본문에 ``to_phone`` 이 있으면 이번에만 그 번호로, 없으면 주문에 적힌 번호로 보낸다.

    ``to_phone`` 도 주문에 적힌 번호와 같은 규칙(:func:`ka.extract_valid_phone`)으로 검사한다.

    Returns:
        ``(숫자만 남긴 번호, 바꾼 번호인가, 오류 코드)``. 바꾼 번호가 틀리면
        ``(None, False, "INVALID_PHONE")``, 주문에 쓸 수 있는 번호가 없으면 ``(None, False, "no_valid_phone")``.
    """
    raw = body.get("to_phone") if isinstance(body, Mapping) else None
    if raw is not None and not (isinstance(raw, str) and not raw.strip()):
        if not isinstance(raw, str):
            return None, False, INVALID_PHONE
        phone = ka.extract_valid_phone({"parties": {"customer": {"phone": raw}}})
        return (phone, True, None) if phone else (None, False, INVALID_PHONE)
    phone = ka.extract_valid_phone(dict(sd or {}))
    return (phone, False, None) if phone else (None, False, "no_valid_phone")
