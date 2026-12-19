"""도면팀이 태블릿 펜으로 최종 도면을 확인하고 저장하는 일(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

고객컨펌 단계에서 영업이 확정(CONFIRMED)한 주문의 도면 한 장에 도면팀이 펜으로 확인 표시를 적고 [최종 도면으로 저장]을 누르면,
원본 그림 + 펜 기록을 합친 PNG 를 ``orders/<id>/drawing/`` 에 올리고 그 장 자리에 바꿔 끼운다. 바꿔 끼우기는 [최종 도면 올리기]와
같은 전달 길(``perform_drawing_transfer`` · ``replace_of``)을 타므로 이력 ``TRANSFER`` 줄에 ``final_upload`` 가 서고
``previous_current_files`` 에 원본이 남는다 — 넘기기 게이트의 "올린 장"이 하나 늘고, 전달 취소로 원본이 돌아온다.

이 모듈은 스위치 · 거절 글 · 장 목록 · 검사 · 합친 그림 올리기만 맡는다. 전달(잠금 · 쓰기 · 커밋)은 API 층이 부른다.

* :func:`enabled` — 스위치 :data:`SWITCH_ENV`(기본 꺼짐)를 읽는 곳은 여기 하나다. 꺼지면 기다림 칸에 펜 단추가 없고 API 는 404 다.
"""

from __future__ import annotations

import io
from typing import Any, Optional

from foms.services.auth.partner_scope import is_partner_order, is_partner_sd
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.feature_flags import env_bool
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, is_confirm_stage
from foms.services.orders.final_drawing_gate import final_upload_keys
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_note_write import MAX_INK_BYTES, NoteRefusal, compose_note_png
from foms.services.production.part_board import is_part_thumb_image
from foms.services.storage import get_storage

SWITCH_ENV = "FOMS_DRAWING_FINAL_PEN"
#: 전달 이력 메모 — 이력 화면에 "펜으로 최종 확인"으로 보인다.
TRANSFER_NOTE = "펜으로 최종 확인"

MESSAGES = {
    "PEN_FORBIDDEN": "쓸 수 있는 권한이 없어요.",
    "NOTE_CHANGED": "다른 곳에서 먼저 저장했어요. 다시 열어 주세요.",
    "DRAWING_NOT_CURRENT": "도면이 바뀌었어요. 다시 열어 주세요.",
    "NOT_FINAL_STEP": "지금은 최종 도면을 저장하는 단계가 아니에요.",
    "NOT_AN_IMAGE": "그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.",
    "NOTE_TOO_LARGE": "기록이 너무 커요. 조금 줄여서 다시 저장해 주세요.",
    "BAD_REQUEST": "보낸 값이 맞지 않아요. 다시 해 주세요.",
    "SAVE_FAILED": "저장하지 못했어요. 잠시 뒤 다시 해 주세요.",
    "NOT_FOUND": "주문을 찾을 수 없어요.",
}
_STATUS = {"PEN_FORBIDDEN": 403, "NOTE_CHANGED": 409, "DRAWING_NOT_CURRENT": 409, "NOT_FINAL_STEP": 409,
           "NOT_AN_IMAGE": 400, "NOTE_TOO_LARGE": 413, "BAD_REQUEST": 400, "SAVE_FAILED": 500, "NOT_FOUND": 404}


class FinalPenRefusal(Exception):
    """거절 까닭(상태 · 코드 · 글) — API 가 ``{success: false, data: {code}, error: 글}`` 로 바꾼다."""

    def __init__(self, code: str) -> None:
        self.code, self.status, self.message = code, _STATUS[code], MESSAGES[code]
        super().__init__(self.message)


def enabled() -> bool:
    """도면팀 펜 최종 저장 스위치가 켜졌는지(환경 변수 ``FOMS_DRAWING_FINAL_PEN``, 없으면 꺼짐)."""
    return env_bool(SWITCH_ENV, False)


def is_final_step(order: Any) -> bool:
    """지금이 펜으로 최종 도면을 저장하는 단계인가 — 고객컨펌 단계 · 영업 확정(CONFIRMED) · 협력사 주문 아님.

    전달 길의 최종 도면 올림 판정(``final_drawing_gate.is_final_upload``)과 같은 세 조건이다.
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    if effective_drawing_status(sd, default="PENDING") != "CONFIRMED":
        return False
    if not is_confirm_stage(read_main_stage(order)):
        return False
    return not (is_partner_order(order) or is_partner_sd(sd))


def sheets(order: Any) -> list[dict[str, Any]]:
    """펜 화면 장 목록 — 지금 도면 순서 그대로 ``[{n, key, url, is_image, saved}]``(saved = 최종 도면으로 이미 저장한 장)."""
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    done = final_upload_keys(sd)
    return [
        {"n": n, "key": entry["key"], "url": f"/api/files/view/{entry['key']}",
         "is_image": is_part_thumb_image(entry), "saved": entry["key"] in done}
        for n, entry in enumerate(resolve_final_drawing_files(sd), start=1)
    ]


def clean_key(value: Any) -> str:
    """몸에 실린 도면 key(빈 글 · 너무 긴 글은 400)."""
    text = value.strip() if isinstance(value, str) else ""
    if not text or len(text) > 500:
        raise FinalPenRefusal("BAD_REQUEST")
    return text


def check_sheet(order: Any, key: str, seen_key: str) -> int:
    """저장할 장 검사 — 단계 409 → 지금 도면 409 → 연 뒤 바뀜 409 → 그림 400. 통과하면 도면 번호(1부터).

    Args:
        order: 잠가 읽은 주문 행.
        key: 펜으로 적은 장의 key(연 순간의 지금 도면).
        seen_key: 화면이 연 순간의 key(빈 글이면 ``key`` 와 같다고 본다).
    """
    if not is_final_step(order):
        raise FinalPenRefusal("NOT_FINAL_STEP")
    if seen_key and seen_key != key:
        raise FinalPenRefusal("NOTE_CHANGED")
    current = resolve_final_drawing_files(order.structured_data)
    for n, entry in enumerate(current, start=1):
        if entry["key"] == key:
            if not is_part_thumb_image(entry):
                raise FinalPenRefusal("NOT_AN_IMAGE")
            return n
    raise FinalPenRefusal("DRAWING_NOT_CURRENT")


def read_ink(ink: Optional[bytes]) -> bytes:
    """펜 기록 PNG 바이트 검사(없으면 400, 너무 크면 413)."""
    if not ink:
        raise FinalPenRefusal("BAD_REQUEST")
    if len(ink) > MAX_INK_BYTES:
        raise FinalPenRefusal("NOTE_TOO_LARGE")
    return ink


def store_final_picture(order_id: int, key: str, number: int, ink: bytes) -> str:
    """원본 그림 + 펜 기록을 합쳐 ``orders/<id>/drawing/drawing<n>_final_pen.png`` 로 올린다. 올린 key 를 돌려준다.

    Raises:
        FinalPenRefusal: 원본을 못 읽음 · 못 올림 500, 펜 기록이 PNG 가 아님 400.
    """
    storage = get_storage()
    raw = storage.read_file_bytes(key)
    if not raw:
        raise FinalPenRefusal("SAVE_FAILED")
    try:
        png = compose_note_png(raw, ink)
    except NoteRefusal as refusal:
        raise FinalPenRefusal(refusal.code if refusal.code in _STATUS else "SAVE_FAILED") from None
    result = storage.upload_file(io.BytesIO(png), f"drawing{number}_final_pen.png", f"orders/{int(order_id)}/drawing")
    new_key = str((result or {}).get("key") or "") if (result or {}).get("success") else ""
    if not new_key:
        raise FinalPenRefusal("SAVE_FAILED")
    return new_key


def transfer_files(new_key: str, number: int, old_key: str) -> list[dict[str, str]]:
    """전달 길에 넘길 파일 한 줄 — 그 장 자리에 바꿔 끼운다(``replace_of``, 시트 신원 없음 = 직접 올린 파일과 같은 규칙)."""
    return [{"key": new_key, "filename": f"도면{number}_최종.png", "replace_of": old_key}]


def discard_picture(key: str) -> None:
    """전달이 거절 · 실패한 뒤 올려 둔 합친 그림을 지운다(실패해도 응답에는 영향 없음)."""
    if key:
        get_storage().delete_file(key)


__all__ = [
    "MESSAGES",
    "SWITCH_ENV",
    "TRANSFER_NOTE",
    "FinalPenRefusal",
    "check_sheet",
    "clean_key",
    "discard_picture",
    "enabled",
    "is_final_step",
    "read_ink",
    "sheets",
    "store_final_picture",
    "transfer_files",
]
