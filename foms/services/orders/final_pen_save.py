"""도면팀이 태블릿 펜으로 최종 도면을 확인하고 저장하는 일(설계서 2026-12-19 태블릿 펜 §5 · §9 5단계).

고객컨펌 단계에서 영업이 확정(CONFIRMED)한 주문의 도면 한 장에 도면팀이 펜으로 확인 표시를 적고 [최종 도면으로 저장]을 누르면,
원본 그림 + 펜 기록을 합친 PNG 를 ``orders/<id>/drawing/`` 에 올리고 그 장 자리에 바꿔 끼운다. 바꿔 끼우기는 [최종 도면 올리기]와
같은 전달 길(``perform_drawing_transfer`` · ``replace_of``)을 타므로 이력 ``TRANSFER`` 줄에 ``final_upload`` 가 서고
``previous_current_files`` 에 원본이 남는다 — 넘기기 게이트의 "올린 장"이 하나 늘고, 전달 취소로 원본이 돌아온다.

이 모듈은 스위치 · 거절 글 · 장 목록 · 검사 · 합친 그림 올리기 · 새 줄의 신원 이어 주기(:func:`keep_identity`)만 맡는다.
전달(잠금 · 쓰기 · 커밋)은 API 층이 부른다.

다시 열어 고치기(사장님 12-21): 저장할 때 펜 기록 원본(``objects`` · ``base_w`` · ``base_h``)을 합친 그림 옆 작은 JSON
(``drawing<n>_final_pen.json`` — ``{key, base_key, objects, base_w, base_h}``)으로 올리고, 새 줄에는 표시 두 칸
(:data:`PEN_BASE_FIELD` = 처음 원본 key · :data:`PEN_NOTE_FIELD` = 그 JSON key)만 남긴다(:func:`mark_pen`). 다시 열면 원본을
바탕에 깔고 전에 쓴 기록을 다시 얹고(:func:`read_note`), 다시 저장하면 지금 장(합친 그림)이 아니라 처음 원본 위에 합친다
(:func:`base_of`) — 두 번 · 세 번 고쳐도 ``pen_base_key`` 는 처음 원본 그대로다. 표시가 없는 옛 장은 지금처럼 합친 그림이 바탕이다.

* :func:`enabled` — 스위치 :data:`SWITCH_ENV`(기본 꺼짐)를 읽는 곳은 여기 하나다. 꺼지면 기다림 칸에 펜 단추가 없고 API 는 404 다.
"""

from __future__ import annotations

import copy
import io
import json
from typing import Any, Callable, Optional

from foms.services.auth.partner_scope import is_partner_order, is_partner_sd
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.error_logging import log_handled_exception
from foms.services.feature_flags import env_bool
from foms.services.orders.confirm_drawing_gate import effective_drawing_status, is_confirm_stage
from foms.services.orders.drawing_factory import DRAWING_FACTORY_KEY, sheet_factory
from foms.services.orders.drawing_fix import unhandled_requests
from foms.services.orders.drawing_fix_transfer import FACTORY_REQUEST_OPEN, NOTE_REQUIRED
from foms.services.orders.drawing_fix_transfer import MESSAGES as FIX_MESSAGES
from foms.services.orders.drawing_transfer import is_drawing_hotfix_stage
from foms.services.orders.final_drawing_gate import final_upload_keys
from foms.services.orders.state_axes import read_main_stage
from foms.services.production.drawing_note_write import (
    MAX_INK_BYTES,
    NoteRefusal,
    clean_base,
    clean_objects,
    compose_note_png,
)
from foms.services.production.part_board import is_part_thumb_image
from foms.services.storage import get_storage

SWITCH_ENV = "FOMS_DRAWING_FINAL_PEN"
#: 전달 이력 메모 — 이력 화면에 "펜으로 최종 확인"으로 보인다.
TRANSFER_NOTE = "펜으로 최종 확인"
#: 바꿔 끼운 장이 옛 장에서 이어받는 신원 칸 — 공장 지정(``sheet_id``) · 마법사 저장 창 지문(``sig``) · 확정 뒤 품목 취소(``item_uids``).
IDENTITY_FIELDS = ("sheet_id", "sig", "item_uids")
#: 펜으로 저장한 장의 표시 칸 — 처음 원본 그림 key · 펜 기록 JSON key(다시 열면 원본 위에 기록을 다시 얹는다, 사장님 12-21).
PEN_BASE_FIELD = "pen_base_key"
PEN_NOTE_FIELD = "pen_note_key"

MESSAGES = {
    "PEN_FORBIDDEN": "쓸 수 있는 권한이 없어요.",
    "NOTE_CHANGED": "다른 곳에서 먼저 저장했어요. 다시 열어 주세요.",
    "DRAWING_NOT_CURRENT": "도면이 바뀌었어요. 다시 열어 주세요.",
    "NOT_FINAL_STEP": "지금은 최종 도면을 저장하는 단계가 아니에요.",
    "NOT_AN_IMAGE": "그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.",
    "NOTE_TOO_LARGE": "기록이 너무 커요. 조금 줄여서 다시 저장해 주세요.",
    "BAD_REQUEST": "보낸 값이 맞지 않아요. 다시 해 주세요.",
    "SAVE_FAILED": "저장하지 못했어요. 잠시 뒤 다시 해 주세요.",
    "NOTE_READ_FAILED": "전에 쓴 기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.",
    "NOT_FOUND": "주문을 찾을 수 없어요.",
    NOTE_REQUIRED: FIX_MESSAGES[NOTE_REQUIRED],
    FACTORY_REQUEST_OPEN: FIX_MESSAGES[FACTORY_REQUEST_OPEN],
}
_STATUS = {"PEN_FORBIDDEN": 403, "NOTE_CHANGED": 409, "DRAWING_NOT_CURRENT": 409, "NOT_FINAL_STEP": 409,
           "NOT_AN_IMAGE": 400, "NOTE_TOO_LARGE": 413, "BAD_REQUEST": 400, "SAVE_FAILED": 500,
           "NOTE_READ_FAILED": 500, "NOT_FOUND": 404, NOTE_REQUIRED: 400, FACTORY_REQUEST_OPEN: 400}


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


def is_fix_step(order: Any) -> bool:
    """생산 · 시공 단계에서 최종 도면을 펜으로 이어서 고치는 때인가(2026-12-28 사장님 "고쳐").

    저장하면 바로 반영 전달과 같은 규칙(메모 꼭 적기 · 작업 중 되묻기 · 영업 확인 없이 최종 도면)을 따른다.
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    return is_drawing_hotfix_stage(order) and effective_drawing_status(sd, default="PENDING") in ("CONFIRMED", "RETURNED")


def can_open(order: Any) -> bool:
    """펜 화면을 여는 단계인가 — 최종 도면을 확인하는 때이거나, 생산 · 시공 단계에서 고치는 때."""
    return is_final_step(order) or is_fix_step(order)


def fix_note(order: Any, body: dict[str, Any]) -> str:
    """전달 메모. 고치는 때는 공장에 남길 메모를 꼭 받고, 열린 공장 요청이 있으면 그림을 올리기 전에 거절한다."""
    if not is_fix_step(order):
        return TRANSFER_NOTE
    note = body.get("note")
    note = note.strip() if isinstance(note, str) else ""
    if not note:
        raise FinalPenRefusal(NOTE_REQUIRED)
    if unhandled_requests(order.structured_data):
        raise FinalPenRefusal(FACTORY_REQUEST_OPEN)
    return note


def blocked_text(order: Any) -> str:
    """고쳐도 보낼 수 없는 까닭(다 쓴 뒤에 막히지 않게 펜 화면을 열기 전에 알린다). 없으면 빈 글."""
    return MESSAGES[FACTORY_REQUEST_OPEN] if is_fix_step(order) and unhandled_requests(order.structured_data) else ""


def sheets(order: Any) -> list[dict[str, Any]]:
    """펜 화면 장 목록 — 지금 도면 순서 그대로 ``[{n, key, url, is_image, saved, pen[, base_url]}]``.

    saved = 최종 도면으로 이미 저장한 장. pen = 펜 기록 원본을 가진 장(다시 열면 ``base_url`` 원본 위에 기록을 다시 얹는다 —
    기록은 그 장을 열 때 ``?key=`` 로 따로 받는다, 장 목록은 저장소를 읽지 않는다).
    """
    sd = order.structured_data if isinstance(getattr(order, "structured_data", None), dict) else {}
    done = final_upload_keys(sd)
    rows = sd.get("drawing_current_files") if isinstance(sd.get("drawing_current_files"), list) else []
    marks = {str(row.get("key") or "").strip(): pen_marks(row) for row in rows if isinstance(row, dict)}
    out = []
    for n, entry in enumerate(resolve_final_drawing_files(sd), start=1):
        base, _note = marks.get(entry["key"]) or ("", "")
        sheet = {"n": n, "key": entry["key"], "url": f"/api/files/view/{entry['key']}",
                 "is_image": is_part_thumb_image(entry), "saved": entry["key"] in done, "pen": bool(base)}
        if base:
            sheet["base_url"] = f"/api/files/view/{base}"
        out.append(sheet)
    return out


def pen_marks(entry: Any) -> tuple[str, str]:
    """지금 도면 날 줄의 펜 표시 ``(처음 원본 key, 기록 JSON key)`` — 둘 다 있어야 표시가 있는 것이다(없으면 빈 글 둘)."""
    if not isinstance(entry, dict):
        return "", ""
    base, note = entry.get(PEN_BASE_FIELD), entry.get(PEN_NOTE_FIELD)
    if isinstance(base, str) and base.strip() and isinstance(note, str) and note.strip():
        return base.strip(), note.strip()
    return "", ""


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
    if not can_open(order):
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


def clean_note(body: dict[str, Any]) -> Optional[dict[str, Any]]:
    """몸의 펜 기록 원본 검사 — ``objects``(생산 펜과 같은 검사 · 한도, 빈 목록 = 다 지움) · ``base_w`` · ``base_h``.

    Returns:
        ``{objects, base_w, base_h}``. ``objects`` 칸이 아예 없으면 None(옛 화면 — 지금처럼 합친 그림만 저장, 표시 없음).

    Raises:
        FinalPenRefusal: 꼴이 틀림 400 ``BAD_REQUEST``, 개수 · 크기 한도를 넘음 413 ``NOTE_TOO_LARGE``.
    """
    objects = body.get("objects")
    if objects is None:
        return None
    try:
        cleaned = [] if isinstance(objects, list) and not objects else clean_objects(objects)
        return {"objects": cleaned, "base_w": clean_base(body.get("base_w")), "base_h": clean_base(body.get("base_h"))}
    except NoteRefusal as refusal:
        raise FinalPenRefusal(refusal.code if refusal.code in _STATUS else "BAD_REQUEST") from None


def base_of(order: Any, key: str) -> str:
    """다시 저장할 때 합칠 바탕 — 펜 표시가 있는 장은 처음 원본(``pen_base_key``), 없으면 그 장 그대로."""
    base, _note = pen_marks(current_entry(order.structured_data, key))
    return base or key


def read_note(order: Any, key: str) -> Optional[dict[str, Any]]:
    """그 장의 전에 쓴 기록 ``{objects, base_w, base_h}`` — 표시가 없는 장이면 None(합친 그림이 바탕, 얹을 기록 없음).

    JSON 의 ``key`` · ``base_key`` 가 지금 줄과 같아야 그 장의 기록이다(다른 길이 줄을 옮겨 적었으면 얹지 않는다).

    Raises:
        FinalPenRefusal: 지금 도면이 아님 409, 저장소에서 못 읽음 · 꼴이 틀림 500 ``NOTE_READ_FAILED``.
    """
    if not any(entry["key"] == key for entry in resolve_final_drawing_files(order.structured_data)):
        raise FinalPenRefusal("DRAWING_NOT_CURRENT")
    base, note_key = pen_marks(current_entry(order.structured_data, key))
    if not base:
        return None
    try:
        data = json.loads((get_storage().read_file_bytes(note_key) or b"").decode("utf-8"))
    except Exception:  # noqa: BLE001 — 못 읽음 · 깨진 글 모두 "못 불러옴"(빈 기록으로 열면 저장할 때 전에 쓴 것이 사라진다)
        log_handled_exception(f"final_pen_save.read_note key={note_key}")
        raise FinalPenRefusal("NOTE_READ_FAILED") from None
    if not isinstance(data, dict) or data.get("key") != key or data.get("base_key") != base \
            or not isinstance(data.get("objects"), list):
        raise FinalPenRefusal("NOTE_READ_FAILED")
    return {"objects": data["objects"], "base_w": data.get("base_w"), "base_h": data.get("base_h")}


def store_note(order_id: int, number: int, new_key: str, base_key: str, note: dict[str, Any]) -> str:
    """펜 기록 원본을 합친 그림 옆 ``orders/<id>/drawing/drawing<n>_final_pen.json`` 으로 올린다. 올린 key(못 올리면 500)."""
    body = json.dumps({"key": new_key, "base_key": base_key, **note}, ensure_ascii=False, separators=(",", ":"))
    result = get_storage().upload_file(io.BytesIO(body.encode("utf-8")), f"drawing{number}_final_pen.json",
                                       f"orders/{int(order_id)}/drawing")
    note_key = str((result or {}).get("key") or "") if (result or {}).get("success") else ""
    if not note_key:
        raise FinalPenRefusal("SAVE_FAILED")
    return note_key


def mark_pen(new_key: str, base_key: str, note_key: str) -> Callable[[dict[str, Any]], None]:
    """전달 쓰기 직전 콜백 — 바꿔 끼운 새 줄에 펜 표시 두 칸(처음 원본 · 기록 JSON)을 적는다(같은 쓰기 · 같은 잠금)."""
    def _prepare(sd: dict[str, Any]) -> None:
        rows = sd.get("drawing_current_files")
        if not isinstance(rows, list):
            return
        sd["drawing_current_files"] = [
            {**row, PEN_BASE_FIELD: base_key, PEN_NOTE_FIELD: note_key}
            if isinstance(row, dict) and row.get("key") == new_key else row
            for row in rows
        ]

    return _prepare


def store_final_picture(order_id: int, key: str, number: int, ink: bytes) -> str:
    """바탕 그림(``key`` — 처음 원본 또는 그 장) + 펜 기록을 합쳐 ``orders/<id>/drawing/drawing<n>_final_pen.png`` 로 올린다.
    올린 key 를 돌려준다.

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


def fix_prepare(order: Any, old_key: str, new_key: str,
                mark: Optional[Callable[[dict[str, Any]], None]]) -> Optional[Callable[[dict[str, Any]], None]]:
    """전달 쓰기 직전 콜백. 고치는 때는 펜 표시에 더해 옛 장의 신원(마법사 시트 · 품목)과 공장을 새 줄이 이어받는다.

    최종 도면을 확인하는 때는 전달 길이 신원을 잇는다. 전달 이력의 파일 줄에도 같은 신원을 적어야 공장의 '도면 바뀜'이
    그 장 카드에만 붙는다.
    """
    if not is_fix_step(order):
        return mark
    old_entry = current_entry(order.structured_data, old_key)
    same = {name: copy.deepcopy(old_entry[name]) for name in IDENTITY_FIELDS if old_entry.get(name) not in (None, "", [], {})}

    def _prepare(sd: dict[str, Any]) -> None:
        if mark is not None:
            mark(sd)
        keep_identity(old_entry, new_key)(sd)
        history = sd.get("drawing_transfer_history") or []
        for line in [*history[-2:], sd.get("last_drawing_transfer")]:
            if isinstance(line, dict) and isinstance(line.get("files"), list):
                line["files"] = [{**row, **same} if isinstance(row, dict) and row.get("key") == new_key else row
                                 for row in line["files"]]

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


def discard_picture(*keys: str) -> None:
    """전달이 거절 · 실패한 뒤 올려 둔 합친 그림 · 기록 JSON 을 지운다(실패해도 응답에는 영향 없음 — 남은 고아 파일은 로그로 찾는다)."""
    for key in keys:
        if not key:
            continue
        try:
            get_storage().delete_file(key)
        except Exception:  # noqa: BLE001 — 지우기 실패가 거절 응답을 바꾸지 않는다
            log_handled_exception(f"final_pen_save.discard_picture key={key}")


__all__ = [
    "MESSAGES",
    "SWITCH_ENV",
    "TRANSFER_NOTE",
    "IDENTITY_FIELDS",
    "PEN_BASE_FIELD",
    "PEN_NOTE_FIELD",
    "FinalPenRefusal",
    "base_of",
    "blocked_text",
    "can_open",
    "check_sheet",
    "clean_key",
    "clean_note",
    "current_entry",
    "discard_picture",
    "enabled",
    "fix_note",
    "fix_prepare",
    "is_final_step",
    "is_fix_step",
    "keep_identity",
    "keep_picked_identity",
    "mark_pen",
    "pen_marks",
    "read_ink",
    "read_note",
    "sheets",
    "store_final_picture",
    "store_note",
    "transfer_files",
]
