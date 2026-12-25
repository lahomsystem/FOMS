"""주문 메모에 시공 메모 한 줄을 더한다."""

from __future__ import annotations

import copy
import uuid
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.order_rules.service.diff import diff_structured
from foms.areas.order_rules.service.field_change_writer import record_field_changes
from foms.areas.order_rules.service.mutation import execute_single_order_write
from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns
from foms.services.cs_agent.masking import MaskLeak, require_masked
from foms.services.datetime_kst import now_utc_naive
from foms.services.error_logging import log_handled_exception
from foms.services.notifications.drawing_order_change import (
    apply_drawing_order_change_alert,
    finalize_drawing_order_change_alert,
)

# 오류는 본체가 하나여야 옛 코드의 except 로도 잡힌다. 그래서 옛 모듈의 클래스를 불러 쓴다.
from foms.services.orders.construction_note import NoteInputError

#: ``structured_data.notes`` 안 시공 메모 칸 이름.
NOTE_KEY = "construction_note"

#: 한 줄 글 상한(할 일 목록 ``add_construction_note`` 의 넣을 값 상한과 같다).
NOTE_LIMIT = 200

#: REV-00 영수증의 범위 글(정책 표 이름이 아니다 — AS 전이의 ``STATE_AS_*`` 와 같은 쓰임).
NOTE_SCOPE = "CONSTRUCTION_NOTE_ADD"
_TEXT_NOTES = "주문 메모가 글 한 칸이라 시공 메모를 따로 더할 수 없어요 — 주문 화면에서 적어 주세요."


@dataclass
class NoteWrite:
    """쓰기 결과 — 실행기가 감사 · 커밋 · 알림 마무리에 쓴다(글은 담지 않는다)."""

    before_lines: int
    change_set_id: str
    change_count: int
    notifications: list[tuple[str, Any, bool]] = field(default_factory=list)


def clean_note_line(value: Any) -> str:
    """더할 한 줄 — 공백을 하나로 모으고 비지 않고 :data:`NOTE_LIMIT` 자 안이며 가림 검사 0 이어야 한다.

    Raises:
        NoteInputError: 위 조건 가운데 하나라도 어긋남(받은 글은 싣지 않는다).
    """
    text = " ".join(str(value or "").split())
    if not text:
        raise NoteInputError("더할 메모가 비었어요.")
    if len(text) > NOTE_LIMIT:
        raise NoteInputError(f"메모는 {NOTE_LIMIT}자까지예요.")
    try:
        return require_masked(text)
    except MaskLeak as exc:
        raise NoteInputError("손님 정보가 든 글은 메모로 더할 수 없어요.") from exc


def notes_block(sd: Any) -> Optional[dict[str, Any]]:
    """``structured_data.notes`` 칸 dict(없거나 비면 빈 dict). 글 한 칸처럼 dict 가 아닌 값이 들어 있으면 ``None``."""
    notes = sd.get("notes") if isinstance(sd, dict) else None
    if notes is None or (isinstance(notes, str) and not notes.strip()):
        return {}
    return notes if isinstance(notes, dict) else None


def note_lines(sd: Any) -> list[str]:
    """지금 시공 메모의 줄(앞뒤 공백을 뗀 빈 줄 빼고) — 메모 칸이 글 한 칸이면 빈 목록."""
    block = notes_block(sd) or {}
    return [line.strip() for line in str(block.get(NOTE_KEY) or "").splitlines() if line.strip()]


def note_problem(sd: Any, line: Any) -> Optional[str]:
    """이 주문 메모에 이 줄을 더할 수 없는 까닭(정한 말) — 메모 칸이 글 한 칸 · 글 규칙 · 이미 같은 줄. 더할 수 있으면 ``None``."""
    if notes_block(sd) is None:
        return _TEXT_NOTES
    try:
        clean = clean_note_line(line)
    except NoteInputError as exc:
        return str(exc)
    return "이미 같은 메모가 있어요." if clean in note_lines(sd) else None


def alert_drawing_team(
    db: Any, order: Any, old_sd: dict, sd: dict, *, apply_alert: Any, actor_id: Any, actor_name: str, failed_log: str,
) -> list[tuple[str, Any, bool]]:
    """도면팀 알림(apply). 알림 실패가 저장을 막지 않고 ``failed_log`` 로 기록만 한다. 시공일 저장도 같이 쓴다.

    ``apply_alert`` 는 부르는 모듈이 들고 있는 알림 함수다(시험이 모듈마다 바꿔 끼운다).
    """
    try:
        notif, created = apply_alert(
            db, order, old_sd, sd, actor_user_id=actor_id, actor_name=actor_name,
            old_notes=getattr(order, "notes", None), new_notes=getattr(order, "notes", None),
            old_is_regional=getattr(order, "is_regional", None), new_is_regional=getattr(order, "is_regional", None),
            old_construction_type=getattr(order, "construction_type", None),
            new_construction_type=getattr(order, "construction_type", None),
        )
        return [("drawing", notif, created)]
    except Exception:  # noqa: BLE001 — 도면팀 알림 실패가 저장을 막으면 안 된다(field_update 와 같다)
        log_handled_exception(failed_log)
        return []


def _alert_drawing_team(db: Any, order: Any, old_sd: dict, sd: dict, user: Any) -> list[tuple[str, Any, bool]]:
    """메모 저장의 도면팀 알림 — 쓰는 사람을 행위자로 적는다."""
    return alert_drawing_team(
        db, order, old_sd, sd, apply_alert=apply_drawing_order_change_alert, actor_id=getattr(user, "id", None),
        actor_name=getattr(user, "name", None) or "SYSTEM", failed_log="construction note drawing alert",
    )


def store_document_and_log(
    db: Any, order: Any, old_sd: dict, sd: dict, actor_user_id: Any,
) -> tuple[list, str, int]:
    """고친 문서를 주문에 대입하고 납작 칸 · 변경 원장까지 쓴다(커밋 없음). 시공일 저장도 같이 쓴다.

    Returns:
        (바뀐 칸 목록, 변경 묶음 번호, 원장 줄 수).
    """
    order.structured_data = sd
    flag_modified(order, "structured_data")
    sync_erp_flat_columns(order, sd)
    order.structured_updated_at = now_utc_naive()

    changes = diff_structured(old_sd, sd, max_changes=-1).changes
    change_set_id = str(uuid.uuid4())
    count = record_field_changes(db, changes, order_id=int(order.id), actor_user_id=actor_user_id,
                                 change_set_id=change_set_id)
    return changes, change_set_id, count


def _apply(db: Any, order: Any, user: Any, line: str) -> NoteWrite:
    """잠근 주문에 한 줄을 붙인다 — 깊은 복사 → 고침 → 도면팀 알림 → 대입 → flag_modified → 납작 칸 → 변경 원장."""
    old_sd = order.structured_data if isinstance(order.structured_data, dict) else {}
    block = notes_block(old_sd)
    if block is None:
        raise NoteInputError(_TEXT_NOTES)
    before = note_lines(old_sd)
    sd = copy.deepcopy(old_sd)
    notes = copy.deepcopy(block)
    existing = str(notes.get(NOTE_KEY) or "").rstrip()
    notes[NOTE_KEY] = f"{existing}\n{line}" if existing else line
    sd["notes"] = notes
    notifications = _alert_drawing_team(db, order, old_sd, sd, user)

    _changes, change_set_id, count = store_document_and_log(db, order, old_sd, sd, getattr(user, "id", None))
    return NoteWrite(before_lines=len(before), change_set_id=change_set_id, change_count=count,
                     notifications=notifications)


def add_construction_note(db: Any, order: Any, user: Any, *, line: Any) -> NoteWrite:
    """주문의 시공 메모 끝에 한 줄을 더한다(커밋 없음 — 감사 · 커밋 · 알림 마무리는 부르는 쪽).

    Args:
        db: 요청 · 작업 세션.
        order: 대상 주문(부르는 쪽이 ``lock_order_row`` 로 잠근 것 — 엔진이 같은 행을 다시 잠그고 판 번호를 올린다).
        user: 쓰는 사람(로그인 사용자) — 변경 원장 · 도면팀 알림의 행위자.
        line: 더할 한 줄(가림 검사를 지나야 한다).

    Returns:
        :class:`NoteWrite` — 변경 묶음 번호 · 원장 줄 수 · 알림 마무리 재료.

    Raises:
        NoteInputError: 글이 규칙을 어기거나 메모 칸이 글 한 칸.
    """
    clean = clean_note_line(line)
    captured: dict[str, NoteWrite] = {}

    def _write(locked: Any) -> None:
        captured["result"] = _apply(db, locked, user, clean)

    execute_single_order_write(db, order_id=int(order.id), actor_user_id=getattr(user, "id", None),
                               policy_id=NOTE_SCOPE, payload={"note": clean}, write=_write)
    return captured["result"]


def finalize_note_notifications(db: Any, result: NoteWrite) -> None:
    """커밋 뒤 — 도면팀 알림 푸시 · 배지(시공일 쓰기의 마무리와 같다). 실패는 기록만."""
    for _kind, notif, created in result.notifications:
        try:
            finalize_drawing_order_change_alert(db, notif, created_new=created)
        except Exception:  # noqa: BLE001 — 커밋은 끝났다, 알림 마무리 실패는 기록만
            log_handled_exception("construction note notify finalize")
