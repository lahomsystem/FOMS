"""생산 도면 펜 기록 쓰기 — 받는 값 검사 · 합치기 · 저장 · 지우기(설계서 2026-11-28 생산 도면 펜 기록 §3-2 · §3-3 · §6-5 · §8,
사람마다 한 장은 설계서 2026-12-19 태블릿 펜 §5-1).

한 도면에 사람마다 기록 한 줄(``owner_user_id``). 저장 · 지우기는 늘 **로그인한 사람의 줄만** 다룬다 — 몸에 남의 ``owner`` 를 실으면
403 ``PEN_FORBIDDEN``(남의 기록은 고칠 길이 없다). 버전 견줌도 내 줄끼리만이라, 남이 저장해도 내 저장은 막히지 않고 같은 사람이
두 태블릿에서 함께 저장할 때만 409 ``NOTE_CHANGED`` 다.

API(``foms/api/production/drawing_notes.py``)는 스위치 · 로그인 · 몸 읽기 · tx(커밋 · 되감기)만 하고 여기를 부른다.

저장은 세 걸음(설계서 2026-12-19 image-work-off-web §6.2): ① 잠금 없이 먼저 보기(거절이면 바로 답 · 통과하면 rollback 으로 연결 반납)
② 트랜잭션 밖에서 값 검사 · 원본 읽기 · 합치기(``run_cpu`` 진짜 스레드) · 올리기 ③ 주문 줄을 잠그고 도면 · 버전을 다시 견준 뒤 쓰기.
아래는 ③이 쓰는 한 tx 의 순서다(§8).

저장 한 tx(§8): 쓰기 문(:func:`~foms.services.production.pen_record.can_write`, 403 ``PEN_FORBIDDEN``) → 주문 줄 잠금(``FOR UPDATE`` —
같은 주문의 저장 · 지우기를 줄 세운다) → 살아 있는 ERP 주문 · 읽기 범위(아니면 404) → key 가 지금 확정 도면(409
``DRAWING_NOT_CURRENT``) · 그림 도면(400 ``NOT_AN_IMAGE``) → 내 줄과 버전 견줌(409 ``NOTE_CHANGED``) → 값 검사(400 ``BAD_REQUEST`` · 413 ``NOTE_TOO_LARGE``) → 원본 읽기 + 흰 바탕에 얹고 펜 기록 투명 PNG 를 원본 크기로 맞춰
겹침 → 저장소 ``orders/<주문>/production/`` 에 PNG → 첨부 한 줄('생산' · ``도면2_생산기록_김재단.png``) → 같은 도면의 앞 그림은 지운
표시(``deleted_at``) + 파일 지우기 예약(``STORAGE_DELETE`` — 첨부 삭제와 같은 유예 · 같은 dedupe 열쇠라 복구 API 가 되살린다) →
기록 줄 upsert(``version`` +1) → 이벤트 ``PRODUCTION_DRAWING_NOTE_SAVED`` → 감사 한 줄.

지우기(15번 답 "그림도 지움"): 같은 문 · 잠금 · 확정 도면 · 버전 견줌 → 기록 줄 삭제 + 그림 지운 표시 · 지우기 예약 → 이벤트
``PRODUCTION_DRAWING_NOTE_DELETED`` → 감사. 이벤트 payload 는 ``drawing_key`` · ``drawing_no`` · ``version`` · ``count``(기록 개수) ·
``attachment_id`` · ``owner_user_id`` 만이고 기록 원본은 싣지 않는다.

저장소에 올린 새 그림은 tx 가 되감기면 고아가 된다 — :class:`NoteJob` 이 올린 key 를 모으고 API 가 :func:`discard_uploads` 로 바로 지운다.
"""

from __future__ import annotations

import datetime
import io
import json
import math
import time
from typing import Any, Optional

from foms.services.audit_message_display import describe_order_action
from foms.services.datetime_kst import now_utc_naive
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.files.cpu_offload import run_cpu
from foms.services.files.purge_policy import ATTACHMENT_PURGE_GRACE
from foms.services.orders.audit_order_context import order_audit_context
from foms.services.orders.order_mutation_policy import user_can_read_order
from foms.services.orders.revision import lock_order_row
from foms.services.production import pen_record
from foms.services.production.drawing_note_job import MESSAGES, NoteJob, NoteRefusal
from foms.services.production.drawing_notes_read import note_at, note_view_url, replaced_drawing
from foms.services.production.part_board import is_part_thumb_image
from foms.services.production.part_mark_notes import actor_name
from foms.services.sidefx_outbox import enqueue_side_effect
from foms.services.storage import get_storage
from models import Order, OrderAttachment, OrderEvent, ProductionDrawingNote, SecurityLog

SAVED_EVENT = "PRODUCTION_DRAWING_NOTE_SAVED"
DELETED_EVENT = "PRODUCTION_DRAWING_NOTE_DELETED"
STORAGE_DELETE = "STORAGE_DELETE"

#: 받는 값(§3-2 — 위자드 저장 꼴과 칸 이름이 같다).
NOTE_TYPES = ("pen", "arrow", "text", "rect")
INK_COLORS = ("#e11d1d", "#1c62d6", "#000000")
# 형광펜 노랑 · 초록 · 분홍(12-20 질문 창 답) — 노랑은 옛 기록 색 그대로. 굵기는 밀대 8 ~ 40, 돋보기 칸은 ÷ 배율(0.05 칸 · 최소 0.2)
HIGHLIGHT_COLORS = ("#ffd400", "#22e06b", "#ff5fb4")
HIGHLIGHT_COLOR, HIGHLIGHT_WIDTH, HIGHLIGHT_OPACITY = HIGHLIGHT_COLORS[0], 24, 0.4
HIGHLIGHT_WIDTH_MAX = 40
# 화이트(12-20 "두 가지 다") — 붓 = 흰 불투명 선(밀대 4 ~ 60), 네모 = 흰색으로 꽉 채운 {type:'rect'}
WHITE_COLOR, WHITE_WIDTH_MAX = "#ffffff", 60
# 펜 · 화살표 굵기: 1 ~ 9 를 0.5 씩(12-16 사장님 "밀대 하나" · "가장 가늘게 1" — 옛 단추 3 · 5 · 9 도 이 안)
STROKE_WIDTH_MIN, STROKE_WIDTH_MAX, STROKE_WIDTH_STEP = 0.2, 9, 0.05
MAX_OBJECTS = 20000  # 사실상 끝없이(12-17 사장님 "무한대로 저장") — 기록 원본 8MB 가 진짜 막이다
MAX_POINTS = 2000  # 한 선의 점(x, y 한 쌍) 수
MAX_NOTE_BYTES = 8 * 1024 * 1024  # 검사한 기록 원본(빈칸 없는 JSON) 전체
MAX_TEXT_CHARS = 40
_YIELD_EVERY = 200  # 객체 이 수마다 한 번 양보
FONT_SIZE_RANGE = (8, 200)
COORD_LIMIT = 100_000
BASE_RANGE = (1, 10_000)
#: 펜 기록 투명 PNG(태블릿이 원본 긴 변 · 최대 2,956px 로 그린다) · 원본 그림의 한계.
MAX_INK_BYTES = 10 * 1024 * 1024  # 플랫폼 본문 캡(request_limits ``pen_note``)이 이보다 크다
MAX_INK_SIDE = 4096
MAX_BASE_PIXELS = 40_000_000


# --------------------------------------------------------------------------- #
# 받는 값 검사(§3-2)
# --------------------------------------------------------------------------- #
def _number(value: Any) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or abs(value) > COORD_LIMIT:
        raise NoteRefusal("BAD_REQUEST")
    return value


def _choice(value: Any, allowed: tuple) -> Any:
    """색(대소문자 무시) · 굵기 값이 허용 목록 안인지 — 목록의 값을 돌려준다."""
    probe = value.strip().lower() if isinstance(value, str) else value
    if isinstance(probe, bool):
        raise NoteRefusal("BAD_REQUEST")
    for item in allowed:
        if probe == item:
            return item
    raise NoteRefusal("BAD_REQUEST")


def _width(value: Any, top: float = STROKE_WIDTH_MAX) -> Any:
    """굵기 — 0.2 ~ ``top``(펜 · 화살표 9 · 형광펜 40 · 화이트 60) 사이 0.05 칸 값만(돋보기 칸은 굵기 ÷ 배율로 기록).
    정수면 정수로 돌려준다(옛 기록 3 · 5 · 9 와 같은 꼴)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) \
            or not STROKE_WIDTH_MIN <= value <= top:
        raise NoteRefusal("BAD_REQUEST")
    steps = value / STROKE_WIDTH_STEP
    if abs(steps - round(steps)) > 1e-6:
        raise NoteRefusal("BAD_REQUEST")
    v = round(round(steps) * STROKE_WIDTH_STEP, 2)
    return int(v) if v == int(v) else v


def _points(value: Any, *, exact: Optional[int] = None) -> list:
    if not isinstance(value, list) or len(value) < 2 or len(value) % 2:
        raise NoteRefusal("BAD_REQUEST")
    if exact is not None and len(value) != exact:
        raise NoteRefusal("BAD_REQUEST")
    if len(value) // 2 > MAX_POINTS:
        raise NoteRefusal("NOTE_TOO_LARGE")
    return [_number(v) for v in value]


def _pen(obj: dict[str, Any]) -> dict[str, Any]:
    """펜 · 형광펜 · 화이트 붓 — 형광펜은 세 색 · 굵기 0.2 ~ 40 · 투명 0.4 로만, 화이트 붓은 흰색 · 굵기 0.2 ~ 60 · 불투명."""
    stroke = _choice(obj.get("stroke"), (*INK_COLORS, *HIGHLIGHT_COLORS, WHITE_COLOR))
    out = {"type": "pen", "points": _points(obj.get("points")), "stroke": stroke}
    opacity = obj.get("opacity")
    if stroke in HIGHLIGHT_COLORS:
        out["strokeWidth"] = _width(obj.get("strokeWidth"), HIGHLIGHT_WIDTH_MAX)
        if opacity is not None and (isinstance(opacity, bool) or not isinstance(opacity, (int, float))
                                    or abs(opacity - HIGHLIGHT_OPACITY) > 1e-6):
            raise NoteRefusal("BAD_REQUEST")
        out["opacity"] = HIGHLIGHT_OPACITY
        return out
    out["strokeWidth"] = _width(obj.get("strokeWidth"), WHITE_WIDTH_MAX if stroke == WHITE_COLOR else STROKE_WIDTH_MAX)
    if opacity is not None and (isinstance(opacity, bool) or opacity != 1):
        raise NoteRefusal("BAD_REQUEST")
    return out


def _arrow(obj: dict[str, Any]) -> dict[str, Any]:
    return {"type": "arrow", "points": _points(obj.get("points"), exact=4),
            "stroke": _choice(obj.get("stroke"), INK_COLORS), "strokeWidth": _width(obj.get("strokeWidth"))}


def _text(obj: dict[str, Any]) -> dict[str, Any]:
    text = obj.get("text").strip() if isinstance(obj.get("text"), str) else ""
    size = _number(obj.get("fontSize"))
    if not text or len(text) > MAX_TEXT_CHARS or not FONT_SIZE_RANGE[0] <= size <= FONT_SIZE_RANGE[1]:
        raise NoteRefusal("BAD_REQUEST")
    return {"type": "text", "x": _number(obj.get("x")), "y": _number(obj.get("y")), "text": text,
            "fill": _choice(obj.get("fill"), INK_COLORS), "fontSize": size}


def _rect(obj: dict[str, Any]) -> dict[str, Any]:
    """화이트 네모 — 왼쪽 위 x · y 와 0 보다 큰 너비 · 높이, 색은 흰색만."""
    w, h = _number(obj.get("w")), _number(obj.get("h"))
    if w <= 0 or h <= 0:
        raise NoteRefusal("BAD_REQUEST")
    return {"type": "rect", "x": _number(obj.get("x")), "y": _number(obj.get("y")), "w": w, "h": h,
            "fill": _choice(obj.get("fill"), (WHITE_COLOR,))}


_CLEANERS = {"pen": _pen, "arrow": _arrow, "text": _text, "rect": _rect}


def clean_objects(objects: Any) -> list[dict[str, Any]]:
    """기록 원본 검사 — 종류 넷(펜 · 화살표 · 글 · 흰 네모)과 정한 색 · 굵기만 받고, 정한 칸만 남긴 새 목록을 돌려준다(모르는 칸은 버린다).

    Raises:
        NoteRefusal: 꼴이 틀림 · 빈 목록 400 ``BAD_REQUEST``, 300개 · 한 선 2,000점 · 전체 400KB 를 넘음 413 ``NOTE_TOO_LARGE``.
    """
    if not isinstance(objects, list) or not objects:
        raise NoteRefusal("BAD_REQUEST")
    if len(objects) > MAX_OBJECTS:
        raise NoteRefusal("NOTE_TOO_LARGE")
    cleaned = []
    size = 2 + (len(objects) - 1)  # 바깥 대괄호 + 객체 사이 쉼표 — 끝에서 한 번에 재지 않고 객체마다 더한다(GIL 을 오래 쥐지 않게)
    for index, obj in enumerate(objects, 1):
        kind = obj.get("type") if isinstance(obj, dict) else None
        if kind not in _CLEANERS:
            raise NoteRefusal("BAD_REQUEST")
        item = _CLEANERS[kind](obj)
        size += len(json.dumps(item, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        if size > MAX_NOTE_BYTES:
            raise NoteRefusal("NOTE_TOO_LARGE")
        cleaned.append(item)
        if index % _YIELD_EVERY == 0:
            time.sleep(0)  # gevent 로 패치된 web 에서는 다른 요청에 양보, 아니면 아무 일 없음
    return cleaned


def clean_base(value: Any) -> int:
    """좌표 기준 크기(가로 1478 기준 · 세로는 그림 비율) — 1 ~ 10,000 정수."""
    if isinstance(value, bool) or not isinstance(value, int) or not BASE_RANGE[0] <= value <= BASE_RANGE[1]:
        raise NoteRefusal("BAD_REQUEST")
    return value


# --------------------------------------------------------------------------- #
# 합치기(§3-3)
# --------------------------------------------------------------------------- #
def compose_note_png(raw: bytes, ink: bytes) -> bytes:
    """원본 그림 바이트 + 펜 기록 투명 PNG → 원본 크기 · 흰 바탕 PNG 바이트.

    원본은 EXIF 회전을 풀고 **흰 바탕에 얹는다**(투명 칸이 검정이 되는 함정 — 작은 그림 길과 같은 까닭). 펜 기록은 원본 크기로
    맞춰(크기가 다르면 늘이거나 줄여) 알파로 겹친다(형광펜 0.4 가 그대로 비친다).

    Raises:
        NoteRefusal: 펜 기록이 PNG 가 아니거나 · 너무 큼 400 ``BAD_REQUEST``, 원본을 그림으로 못 읽음 500 ``SAVE_FAILED``.
    """
    from PIL import Image, ImageOps

    try:
        with Image.open(io.BytesIO(ink)) as source:
            if source.format != "PNG" or max(source.size) > MAX_INK_SIDE:
                raise NoteRefusal("BAD_REQUEST")
            layer = source.convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise NoteRefusal("BAD_REQUEST") from None
    try:
        with Image.open(io.BytesIO(raw)) as source:
            if source.size[0] * source.size[1] > MAX_BASE_PIXELS:
                raise NoteRefusal("SAVE_FAILED")
            base = ImageOps.exif_transpose(source).convert("RGBA")
    except (OSError, ValueError, Image.DecompressionBombError):
        raise NoteRefusal("SAVE_FAILED") from None
    canvas = Image.new("RGB", base.size, (255, 255, 255))
    canvas.paste(base, mask=base.getchannel("A"))  # 투명 칸 = 흰색
    del base
    if layer.size != canvas.size:
        layer = layer.resize(canvas.size, Image.Resampling.LANCZOS)
    canvas.paste(layer, mask=layer.getchannel("A"))
    out = io.BytesIO()
    canvas.save(out, "PNG")
    return out.getvalue()


# --------------------------------------------------------------------------- #
# tx 몸통
# --------------------------------------------------------------------------- #
def _find_order(db: Any, order_id: int, *, lock: bool) -> Optional[Order]:
    """주문 한 줄 — ``lock`` 이면 ``FOR UPDATE`` 잠금(최신 행), 아니면 잠금 없이 읽기만."""
    if lock:
        return lock_order_row(db, order_id)
    return db.query(Order).filter(Order.id == order_id).populate_existing().first()


def _locked_entry(db: Any, user: Any, job: NoteJob, *, lock: bool = True,
                  allow_replaced: bool = False) -> tuple[Order, dict[str, Any], int]:
    """쓰기 문 → (잠금) → 주문 · 확정 도면 · 그림 도면 검사. ``(주문, 확정 도면 항목, 도면 번호)``.

    ``lock=False`` 는 저장의 첫 걸음(잠금 없이 미리 보기)이다. 거절 순서와 글은 잠그는 길과 같다.
    ``allow_replaced`` 는 저장만 쓴다. 쓰는 사이 도면이 바뀌었으면 거절하지 않고 바뀌기 전 도면을 돌려준다.
    """
    if not pen_record.can_write(user) or job.owner not in (None, int(user.id)):
        raise NoteRefusal("PEN_FORBIDDEN")  # 남의 줄은 고칠 수도 지울 수도 없다(설계서 2026-12-19 §5-1)
    order = _find_order(db, job.order_id, lock=lock)
    if (order is None or order.status == "DELETED" or order.deleted_at is not None or not order.is_erp_order
            or not user_can_read_order(user, order)):
        raise NoteRefusal("NOT_FOUND")
    sd = order.structured_data or {}
    found = next(((n, e) for n, e in enumerate(resolve_final_drawing_files(sd), 1) if e["key"] == job.key), None)
    job.replaced = found is None
    if found is None and allow_replaced:
        found = replaced_drawing(sd, job.key)
    if found is None:
        raise NoteRefusal("DRAWING_NOT_CURRENT")
    number, entry = found
    if not is_part_thumb_image(entry):
        raise NoteRefusal("NOT_AN_IMAGE")
    return order, entry, number


def _note_row(db: Any, order_id: int, key: str, owner_id: int) -> Optional[ProductionDrawingNote]:
    """그 도면에서 그 사람의 줄(사람마다 한 줄 — 유일 제약 ``(order_id, drawing_key, owner_user_id)``)."""
    return (db.query(ProductionDrawingNote)
            .filter_by(order_id=order_id, drawing_key=key, owner_user_id=owner_id).one_or_none())


def _compare(row: Optional[ProductionDrawingNote], seen: int) -> None:
    """내 줄의 본 버전(새 기록이면 0)이 지금 값과 다르면 409 — 같은 사람이 다른 태블릿에서 먼저 저장했다."""
    now = int(row.version) if row is not None else 0
    if now != seen:
        raise NoteRefusal("NOTE_CHANGED")


def _saved_already(db: Any, row: Optional[ProductionDrawingNote], job: NoteJob) -> Optional[dict[str, Any]]:
    """저장은 됐는데 답을 못 받아 똑같은 내용을 다시 보낸 것이면 그때의 답. 아니면 None."""
    if row is None or int(row.version) != job.seen_version + 1:
        return None
    if (row.objects, int(row.base_w), int(row.base_h)) != (
            clean_objects(job.objects), clean_base(job.base_w), clean_base(job.base_h)):
        return None
    picture = db.get(OrderAttachment, row.attachment_id) if row.attachment_id else None
    if picture is None or picture.deleted_at is not None:
        return None
    return _saved_reply(row, picture.storage_key, job)


def _saved_reply(row: ProductionDrawingNote, storage_key: str, job: NoteJob) -> dict[str, Any]:
    """저장한 뒤의 답. ``replaced`` 가 참이면 화면이 이전 기록으로 저장했다고 알린다."""
    return {"note": {"id": int(row.id), "owner_id": int(row.owner_user_id), "version": int(row.version),
                     "view_url": note_view_url(storage_key), "by": row.owner_name or "", "at": note_at(row.updated_at)},
            "replaced": job.replaced}


def _retire_picture(db: Any, user: Any, attachment_id: Optional[int], event_id: int, now: datetime.datetime) -> None:
    """앞 그림(또는 지운 기록의 그림)을 지운 표시로 돌리고 파일 지우기를 예약한다(첨부 삭제와 같은 유예 · dedupe 열쇠)."""
    old = db.get(OrderAttachment, attachment_id) if attachment_id else None
    if old is None or old.deleted_at is not None:
        return
    old.deleted_at, old.deleted_by_user_id = now, user.id
    for object_key in (k for k in (old.storage_key, old.thumbnail_key) if k):
        enqueue_side_effect(db, source_domain="ORDER_EVENT", source_id=event_id, effect_type=STORAGE_DELETE,
                            payload={"object_key": object_key, "order_id": int(old.order_id), "attachment_id": int(old.id)},
                            dedupe_key=f"attachment:{old.id}:{object_key}", available_at=now + ATTACHMENT_PURGE_GRACE, now=now)


def _event_and_audit(db: Any, user: Any, order: Order, kind: str, payload: dict[str, Any], note: str,
                     now: datetime.datetime) -> OrderEvent:
    """이벤트 한 줄(기록 원본 없음) + 감사 한 줄 — 같은 tx."""
    event = OrderEvent(order_id=order.id, event_type=kind, payload=payload, created_by_user_id=user.id, created_at=now)
    db.add(event)
    db.flush()
    context = order_audit_context(order)
    db.add(SecurityLog(user_id=user.id, action=kind, target_type="order", target_id=int(order.id),
                       message=describe_order_action(order_id=order.id, action=kind, note=note, **context),
                       detail={**payload, **context}))
    return event


def _store_picture(job: NoteJob, number: int, png: bytes) -> str:
    """합친 그림을 ``orders/<주문>/production/`` 에 올린다(파일 이름은 영문 — 저장소 key 에 한글이 빠지지 않게)."""
    result = get_storage().upload_file(io.BytesIO(png), f"drawing{number}_production.png", f"orders/{job.order_id}/production")
    key = str((result or {}).get("key") or "") if (result or {}).get("success") else ""
    if not key:
        raise NoteRefusal("SAVE_FAILED")
    job.uploaded.append(key)
    return key


def _ready_to_save(db: Any, user: Any, job: NoteJob, *, lock: bool) -> tuple[
        Order, dict[str, Any], int, Optional[ProductionDrawingNote], Optional[dict[str, Any]]]:
    """저장해도 되는지 본다. ``(주문, 도면, 번호, 내 줄, 이미 저장된 답)`` 이고, 마지막이 있으면 더 쓸 것이 없다."""
    order, entry, number = _locked_entry(db, user, job, lock=lock, allow_replaced=True)
    row = _note_row(db, job.order_id, job.key, int(user.id))
    saved = _saved_already(db, row, job)
    if saved is None:
        _compare(row, job.seen_version)
    return order, entry, number, row, saved


def save_note(db: Any, user: Any, job: NoteJob) -> dict[str, Any]:
    """저장의 세 걸음(잠금 없이 보기 → 잠금 밖에서 합치기 · 올리기 → 잠그고 다시 보기 · 쓰기). 커밋은 API 가 한다.

    Returns:
        ``{"note": {id, owner_id, version, view_url, by, at}, "replaced": 이전 기록으로 남겼는지}``(id = 기록 줄 id — 수정 요청 pen_note 가 쓴다).

    Raises:
        NoteRefusal: 거절(§6-5). sqlalchemy ``IntegrityError``: 같은 사람의 동시 첫 저장(API 가 409 ``NOTE_CHANGED`` 로 바꾼다).
    """
    # 1걸음 — 잠금 없이 먼저 보기. 거절이면 지금과 같은 답, 통과하면 DB 연결을 풀에 돌려준다(합치는 몇 초 동안 쥐지 않게)
    _order, _entry, number, _row, saved = _ready_to_save(db, user, job, lock=False)
    if saved is not None:
        return saved
    db.rollback()
    # 2걸음 — 트랜잭션 밖에서 무거운 일(값 검사 · 원본 읽기 · 합치기 · 올리기). DB 를 쓰지 않는다
    objects = clean_objects(job.objects)
    base_w, base_h = clean_base(job.base_w), clean_base(job.base_h)
    if not job.ink:
        raise NoteRefusal("BAD_REQUEST")
    raw = get_storage().read_file_bytes(job.key)
    if not raw:
        raise NoteRefusal("OLD_DRAWING_UNREADABLE" if job.replaced else "SAVE_FAILED")
    png = run_cpu(compose_note_png, raw, job.ink)  # 순수 계산(바이트 → 바이트)만 진짜 스레드에서
    storage_key = _store_picture(job, number, png)
    # 3걸음 — 잠그고 다시 보기(도면이 그대로인지 · 버전이 그대로인지). 거절이면 올린 그림은 API 가 지운다
    order, entry, number, row, saved = _ready_to_save(db, user, job, lock=True)
    if saved is not None:
        discard_uploads(job)  # 앞서 보낸 같은 저장이 그사이 끝났다
        return saved
    now, name = now_utc_naive(), actor_name(user)
    picture = OrderAttachment(order_id=order.id, filename=picture_name(number, name), file_type="image", category="production",
                              file_size=len(png), storage_key=storage_key, thumbnail_key=None, user_id=user.id)
    db.add(picture)
    db.flush()
    previous = row.attachment_id if row is not None else None
    values = {"objects": objects, "base_w": base_w, "base_h": base_h, "sheet_id": entry.get("sheet_id"), "drawing_no": number,
              "attachment_id": picture.id, "updated_by_user_id": user.id, "updated_by_name": name, "updated_at": now,
              "owner_name": name}
    if row is None:
        row = ProductionDrawingNote(order_id=order.id, drawing_key=job.key, version=1, created_by_user_id=user.id,
                                    created_at=now, owner_user_id=user.id, **values)
        db.add(row)
    else:
        for column, value in values.items():
            setattr(row, column, value)
        row.version = int(row.version) + 1
    db.flush()  # 같은 사람의 동시 첫 저장이면 여기서 유일 제약(IntegrityError)
    payload = {"drawing_key": job.key, "drawing_no": number, "version": int(row.version), "count": len(objects),
               "attachment_id": picture.id, "owner_user_id": int(user.id)}
    event = _event_and_audit(db, user, order, SAVED_EVENT, payload,
                             f"도면 {number} · 기록 {len(objects)}개 · {int(row.version)}번째 저장", now)
    _retire_picture(db, user, previous, event.id, now)
    return _saved_reply(row, storage_key, job)


def delete_note(db: Any, user: Any, job: NoteJob) -> dict[str, Any]:
    """내 기록 지우기 한 tx 의 커밋 전까지 — 내 줄 삭제 + 그림 지운 표시 · 지우기 예약 + 이벤트 · 감사(남의 줄은 그대로).

    기록이 이미 없으면 할 일이 없다(200 · 이벤트 없음). 지웠는데 답을 못 받아 다시 누른 때도 그렇다.

    Returns:
        ``{"note": None}``.
    """
    order, _entry, number = _locked_entry(db, user, job)
    row = _note_row(db, job.order_id, job.key, int(user.id))
    if row is None:
        return {"note": None}
    _compare(row, job.seen_version)
    now = now_utc_naive()
    count = len(row.objects) if isinstance(row.objects, list) else 0
    payload = {"drawing_key": job.key, "drawing_no": number, "version": int(row.version), "count": count,
               "attachment_id": row.attachment_id, "owner_user_id": int(user.id)}
    attachment_id = row.attachment_id
    db.delete(row)
    event = _event_and_audit(db, user, order, DELETED_EVENT, payload, f"도면 {number} · 기록 {count}개", now)
    _retire_picture(db, user, attachment_id, event.id, now)
    return {"note": None}


def read_note(db: Any, user: Any, order_id: int, key: str, owner: Optional[int] = None) -> dict[str, Any]:
    """쓰기 화면을 열 때 한 번 — 문(생산 첫 화면을 볼 수 있음 · 주문 읽기 범위)은 API 가 본 뒤, 주문 · 확정 도면 · 그림 도면 검사.

    ``owner`` 가 None 이면 내 기록, 있으면 그 사람 기록(남의 기록은 보기만 — 고치는 길은 없다).

    Returns:
        ``{"note": {owner_id, objects, base_w, base_h, version, by, at} 또는 None}``.
    """
    order = (db.query(Order).filter(Order.id == order_id, Order.active_filter(), Order.is_erp_order.is_(True)).first())
    if order is None or not user_can_read_order(user, order):
        raise NoteRefusal("NOT_FOUND")
    entry = next((e for e in resolve_final_drawing_files(order.structured_data or {}) if e["key"] == key), None)
    if entry is None:
        raise NoteRefusal("DRAWING_NOT_CURRENT")
    if not is_part_thumb_image(entry):
        raise NoteRefusal("NOT_AN_IMAGE")
    row = _note_row(db, order_id, key, int(user.id) if owner is None else int(owner))
    if row is None:
        return {"note": None}
    return {"note": {"owner_id": int(row.owner_user_id), "objects": row.objects if isinstance(row.objects, list) else [], "base_w": int(row.base_w),
                     "base_h": int(row.base_h), "version": int(row.version), "by": row.owner_name or row.updated_by_name or "",
                     "at": note_at(row.updated_at)}}


def picture_name(number: int, name: Optional[str]) -> str:
    """합친 그림 첨부 이름 ``도면{n}_생산기록_{이름}.png`` — 주문 첨부 목록에서 누구 것인지 보이게(이름이 없으면 이름 칸 없이)."""
    who = "".join(ch for ch in str(name or "").strip() if ch not in '/\\:*?"<>|')[:40]
    return f"도면{number}_생산기록_{who}.png" if who else f"도면{number}_생산기록.png"


def discard_uploads(job: NoteJob) -> None:
    """되감은 요청이 저장소에 올린 그림을 바로 지운다(줄이 없으니 고아 — 실패해도 응답에는 영향 없음)."""
    storage = get_storage()
    for key in job.uploaded:
        storage.delete_file(key)
    job.uploaded.clear()


__all__ = [
    "DELETED_EVENT",
    "MESSAGES",
    "NoteJob",
    "NoteRefusal",
    "SAVED_EVENT",
    "clean_base",
    "clean_objects",
    "compose_note_png",
    "delete_note",
    "discard_uploads",
    "picture_name",
    "read_note",
    "save_note",
]
