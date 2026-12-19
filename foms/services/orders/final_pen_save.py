"""도면팀이 태블릿 펜으로 최종 도면을 확인하고 저장하는 일(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

고객컨펌 단계에서 영업이 확정(CONFIRMED)한 주문의 도면 한 장에 도면팀이 펜으로 확인 표시를 적고 [최종 도면으로 저장]을 누르면,
원본 그림 + 펜 기록을 합친 PNG 를 ``orders/<id>/drawing/`` 에 올리고 그 장 자리에 바꿔 끼운다. 바꿔 끼우기는 [최종 도면 올리기]와
같은 전달 길(``perform_drawing_transfer`` · ``replace_of``)을 타므로 이력 ``TRANSFER`` 줄에 ``final_upload`` 가 서고
``previous_current_files`` 에 원본이 남는다 — 넘기기 게이트의 "올린 장"이 하나 늘고, 전달 취소로 원본이 돌아온다.

이 모듈은 스위치 · 거절 글 · 장 목록 · 검사 · 합친 그림 올리기 · 새 줄의 신원 이어 주기(:func:`keep_identity`)만 맡는다.
전달(잠금 · 쓰기 · 커밋)은 API 층이 부른다.

* :func:`enabled` — 스위치 :data:`SWITCH_ENV`(기본 꺼짐)를 읽는 곳은 여기 하나다. 꺼지면 기다림 칸에 펜 단추가 없고 API 는 404 다.
"""

from __future__ import annotations

import copy
import io
from typing import Any, Callable, Optional

from foms.services.auth.partner_scope import is_partner_order, is_partner_sd
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.error_logging import log_handled_exception
from foms.services.feature_flags import env_bool
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, is_confirm_stage
from foms.services.orders.drawing_factory import DRAWING_FACTORY_KEY, sheet_factory
from foms.services.orders.final_drawing_gate import final_upload_keys
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_note_write import MAX_INK_BYTES, NoteRefusal, compose_note_png
from foms.services.production.part_board import is_part_thumb_image
from foms.services.storage import get_storage

SWITCH_ENV = "FOMS_DRAWING_FINAL_PEN"
#: 전달 이력 메모 — 이력 화면에 "펜으로 최종 확인"으로 보인다.
TRANSFER_NOTE = "펜으로 최종 확인"
#: 바꿔 끼운 장이 옛 장에서 이어받는 신원 칸 — 공장 지정(``sheet_id``) · 마법사 저장 창 지문(``sig``) · 확정 뒤 품목 취소(``item_uids``).
IDENTITY_FIELDS = ("sheet_id", "sig", "item_uids")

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
    """전달 길에 넘길 파일 한 줄 — 그 장 자리에 바꿔 끼운다(``replace_of``, 직접 올린 파일과 같은 자리 고르기 규칙).

    시트 신원은 여기 싣지 않는다(``sheet_id`` 를 실으면 같은 시트 자리 교체 규칙이 먼저 돌아 자리가 어긋날 수 있다) — 바꿔 끼운 뒤
    :func:`keep_identity` 가 같은 쓰기 안에서 옛 장의 신원 · 공장을 이어 준다.
    """
    return [{"key": new_key, "filename": f"도면{number}_최종.png", "replace_of": old_key}]


def current_entry(sd: Any, key: str) -> dict[str, Any]:
    """지금 도면 목록의 날 줄(정규화 전 — ``sig`` 같은 칸이 살아 있다) 사본. 없으면 ``{"key": key}``."""
    rows = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    for entry in rows if isinstance(rows, list) else []:
        if isinstance(entry, dict) and str(entry.get("key") or "").strip() == key:
            return copy.deepcopy(entry)
    return {"key": key}


def keep_identity(old_entry: dict[str, Any], new_key: str) -> Callable[[dict[str, Any]], None]:
    """전달 쓰기 직전(``prepare_structured``)에 부를 콜백 — 바꿔 끼운 새 줄이 옛 장의 신원과 공장을 그대로 이어받는다.

    * 신원 칸(:data:`IDENTITY_FIELDS` — 공장 지정 · 마법사 저장 창 지문 · 확정 뒤 품목 취소가 도면을 찾는 축)을 새 줄에 옮긴다.
    * 그래도 공장이 달라지면(옛 장의 공장이 직접 올린 파일 key 로 정해졌던 경우) 새 key 를 같은 공장 줄로 적는다
      (:func:`~foms.services.orders.drawing_fix.inherit_file_successors` 와 같은 꼴). 옛 key 줄은 두어 전달 취소 때 원본도 그대로다.

    생산 '바뀐 것' 표시가 읽는 ``file_successor`` 는 쓰지 않는다 — 생산 넘기기 전 단계라 공장이 볼 바뀜이 아니다.
    """
    def _prepare(sd: dict[str, Any]) -> None:
        rows = sd.get("drawing_current_files")
        index = next((i for i, entry in enumerate(rows) if isinstance(entry, dict) and entry.get("key") == new_key),
                     None) if isinstance(rows, list) else None
        if index is None:
            return
        before = sheet_factory(sd, old_entry)
        row = dict(rows[index])
        for name in IDENTITY_FIELDS:
            if old_entry.get(name) not in (None, "", [], {}):
                row[name] = copy.deepcopy(old_entry[name])
        sd["drawing_current_files"] = [*rows[:index], row, *rows[index + 1:]]
        if sheet_factory(sd, row) != before:
            raw = sd.get(DRAWING_FACTORY_KEY) if isinstance(sd.get(DRAWING_FACTORY_KEY), dict) else {}
            files = dict(raw.get("files") or {}) if isinstance(raw.get("files"), dict) else {}
            files[new_key] = before
            sd[DRAWING_FACTORY_KEY] = {**raw, "sheets": raw.get("sheets") or {}, "files": files}

    return _prepare


def keep_picked_identity(picks: dict[str, str], old_files: list[Any]) -> Callable[[dict[str, Any]], None]:
    """최종 도면 올림 전체(손 파일 · 펜 저장 공통)의 신원 잇기 — 파일마다 고른 도면(``replace_of``)의 신원 · 공장을 새 줄이 이어받는다.

    Args:
        picks: ``collect_picks`` 결과 ``{새 key: 바꿀 도면 key 또는 "NEW"}``. ``NEW`` · 지금 목록에 없는 key 는 건너뛴다(더하는 줄은 새 장).
        old_files: 전달 계산 전의 지금 도면 목록(날 줄).
    """
    steps = []
    for new_key, old_key in picks.items():
        if old_key == "NEW":
            continue
        for entry in old_files:
            if isinstance(entry, dict) and str(entry.get("key") or "").strip() == old_key:
                steps.append(keep_identity(copy.deepcopy(entry), new_key))
                break

    def _prepare(sd: dict[str, Any]) -> None:
        for step in steps:
            step(sd)

    return _prepare


def discard_picture(key: str) -> None:
    """전달이 거절 · 실패한 뒤 올려 둔 합친 그림을 지운다(실패해도 응답에는 영향 없음 — 남은 고아 파일은 로그로 찾는다)."""
    if not key:
        return
    try:
        get_storage().delete_file(key)
    except Exception:  # noqa: BLE001 — 지우기 실패가 거절 응답을 바꾸지 않는다
        log_handled_exception(f"final_pen_save.discard_picture key={key}")


__all__ = [
    "MESSAGES",
    "SWITCH_ENV",
    "TRANSFER_NOTE",
    "IDENTITY_FIELDS",
    "FinalPenRefusal",
    "check_sheet",
    "clean_key",
    "current_entry",
    "discard_picture",
    "enabled",
    "is_final_step",
    "keep_identity",
    "keep_picked_identity",
    "read_ink",
    "sheets",
    "store_final_picture",
    "transfer_files",
]
