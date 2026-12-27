"""고객이 확인하기 전에 도면 한 장을 빼는 규칙."""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_base.service.transfer import clean_sheet_id
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, user_can_read_order

#: 할 수 있는 사람을 정한 규칙의 이름.
DRAWING_REMOVE_ONE_POLICY_ID = "DRAWING_REMOVE_ONE"

#: 뺄 수 있는 도면 상태.
REMOVABLE_STATUSES = frozenset({"TRANSFERRED", "RETURNED"})

#: 뺀 도면 줄에 적는 까닭(``drawing_excluded_files[].excluded_reason``).
EXCLUDED_REASON = "removed_before_confirm"

#: 도면 이력 줄의 ``action`` 과 ``type`` 두 칸에 적는 이름.
HISTORY_ACTION = "REMOVE"

#: 사유로 받는 가장 긴 글자 수. 알림과 기록에 그대로 실린다.
REASON_MAX_LEN = 200
MSG_AFTER_CONFIRM = "도면을 확정한 뒤에는 도면 한 장만 뺄 수 없어요. '확정 뒤 제품 취소'를 써 주세요."
MSG_WRONG_STATUS = "도면을 전달한 뒤나 수정 요청을 받은 뒤에만 도면 한 장을 뺄 수 있어요."
MSG_NOT_FOUND = "빼려는 도면을 찾을 수 없어요. 화면을 새로고침해 주세요."
MSG_LAST_ONE = "마지막 한 장은 뺄 수 없어요. 도면을 모두 거둘 때는 '전달 취소'를 써 주세요."
MSG_REASON_REQUIRED = "도면을 빼는 사유를 적어 주세요."
MSG_KEY_REQUIRED = "빼려는 도면을 알려 주세요."
MSG_NOT_MY_ORDER = "내 주문의 도면만 뺄 수 있어요."

#: 도면을 확정한 뒤의 상태. 생산과 시공 단계에서도 그대로 남는다.
_POST_CONFIRM_STATUSES = frozenset({"CONFIRMED"})


class DrawingRemoveError(ValueError):
    """도면을 뺄 수 없다. ``status`` 는 답의 상태 번호, ``code`` 는 화면이 까닭을 가리는 이름이다."""

    def __init__(self, message: str, *, status: int, code: str) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def _file_key(entry: Any) -> str:
    """도면 줄의 파일 자리. 없으면 빈 글자."""
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _current_files(sd: Any) -> list[dict[str, Any]]:
    """지금 도면 목록에서 파일이 있는 줄만."""
    raw = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    return [f for f in raw if isinstance(f, dict) and _file_key(f)] if isinstance(raw, list) else []


def clean_reason(value: Any) -> str:
    """사유 글을 앞뒤 공백 없이 :data:`REASON_MAX_LEN` 자까지만."""
    return str(value or "").strip()[:REASON_MAX_LEN]


def can_remove_drawing_before_confirm(user: Any, order: Any) -> bool:
    """[빼기] 단추를 보일지. 뺄 수 있는 상태이고, 도면이 두 장 이상이고, 이 사람이 뺄 수 있어야 한다.

    프리랜서 영업은 자기 주문에서만 뺀다. 주문 화면과 도면 작업실이 이 함수로 단추를 보이고,
    저장할 때 서버가 같은 세 가지를 다시 본다.
    """
    if user is None or order is None:
        return False
    sd = getattr(order, "structured_data", None)
    if effective_drawing_status(sd) not in REMOVABLE_STATUSES:
        return False
    if len(_current_files(sd)) < 2:
        return False
    if not evaluate_policy(POLICY_REGISTRY[DRAWING_REMOVE_ONE_POLICY_ID], user).allowed:
        return False
    return user_can_read_order(user, order)


def removed_keys_since_latest_transfer(history: Any) -> set[str]:
    """마지막으로 도면을 전달한 뒤에 뺀 도면들의 파일 자리.

    전달을 취소하면 전달하기 전의 목록으로 돌아가는데, 그 뒤에 뺀 도면까지 되살리면 안 되므로 이것으로 거른다.
    전달한 적이 없으면 이력 전체에서 찾는다.
    """
    rows = [h for h in history if isinstance(h, dict)] if isinstance(history, (list, tuple)) else []
    last_transfer = -1
    for idx, row in enumerate(rows):
        if row.get("action") == "TRANSFER":
            last_transfer = idx
    keys: set[str] = set()
    for row in rows[last_transfer + 1:]:
        if row.get("action") == HISTORY_ACTION or row.get("type") == HISTORY_ACTION:
            key = str(row.get("key") or "").strip()
            if key:
                keys.add(key)
    return keys


def drop_removed(files: Iterable[Any], removed_keys: set[str]) -> list[Any]:
    """``files`` 에서 뺀 도면(``removed_keys``)을 거른 목록. 차례는 그대로다."""
    return [f for f in files if _file_key(f) not in removed_keys]


def check_removable(sd: Any, key: str, reason: str) -> dict[str, Any]:
    """뺄 수 있는지 보고 그 도면의 줄을 돌려준다. 문서는 바꾸지 않는다.

    Raises:
        DrawingRemoveError: 사유나 도면을 안 적었거나(400), 그 도면이 없거나(404), 상태가 맞지 않거나 마지막 한 장이다(409).
    """
    status = effective_drawing_status(sd)
    if status in _POST_CONFIRM_STATUSES:
        raise DrawingRemoveError(MSG_AFTER_CONFIRM, status=409, code="DRAWING_REMOVE_AFTER_CONFIRM")
    if status not in REMOVABLE_STATUSES:
        raise DrawingRemoveError(MSG_WRONG_STATUS, status=409, code="DRAWING_REMOVE_WRONG_STATUS")
    if not str(key or "").strip():
        raise DrawingRemoveError(MSG_KEY_REQUIRED, status=400, code="DRAWING_REMOVE_KEY_REQUIRED")
    if not reason:
        raise DrawingRemoveError(MSG_REASON_REQUIRED, status=400, code="DRAWING_REMOVE_REASON_REQUIRED")
    current = _current_files(sd)
    target = next((f for f in current if _file_key(f) == key), None)
    if target is None:
        raise DrawingRemoveError(MSG_NOT_FOUND, status=404, code="DRAWING_REMOVE_NOT_FOUND")
    if len(current) < 2:
        raise DrawingRemoveError(MSG_LAST_ONE, status=409, code="DRAWING_REMOVE_LAST_ONE")
    return target


def apply_remove_one(
    sd: dict[str, Any],
    key: str,
    reason: str,
    *,
    actor_user_id: int | None,
    actor_name: str,
    at_iso: str,
) -> dict[str, Any]:
    """주문 문서의 사본 ``sd`` 에서 도면 한 장을 뺀다. 저장은 부른 쪽이 한다.

    Returns:
        ``removed`` 는 빠진 도면 줄, ``filename`` 은 그 이름, ``sheet_id`` 는 이어진 마법사 시트 번호,
        ``pending_entry`` 와 ``sheet`` 는 함께 지운 마법사 대기 그림과 시트(없으면 ``None``),
        ``remaining_keys`` 는 남은 도면의 파일 자리. 지운 것의 파일은 부른 쪽이 정리한다.

    Raises:
        DrawingRemoveError: :func:`check_removable` 과 같다.
    """
    target = check_removable(sd, key, reason)
    previous = [dict(f) for f in _current_files(sd)]
    remaining = [f for f in _current_files(sd) if _file_key(f) != key]
    sd["drawing_current_files"] = remaining
    excluded = dict(target, excluded_reason=EXCLUDED_REASON, excluded_at=at_iso)
    sd["drawing_excluded_files"] = list(sd.get("drawing_excluded_files") or []) + [excluded]

    sheet_id = clean_sheet_id(target.get("sheet_id"))
    pending_entry, sheet = _drop_wizard_sheet(sd.get("drawing_wizard"), sheet_id, actor_user_id, actor_name)

    filename = str(target.get("filename") or "").strip() or key.rsplit("/", 1)[-1]
    sd["drawing_transfer_history"] = list(sd.get("drawing_transfer_history") or []) + [{
        "type": HISTORY_ACTION, "action": HISTORY_ACTION,
        "key": key,
        "filename": filename,
        "reason": reason,
        "by": actor_name, "by_user_name": actor_name,
        "by_user_id": actor_user_id,
        "note": f"{filename} 뺌 · 사유: {reason}",
        "at": at_iso,
        "previous_current_files": previous,
    }]
    return {
        "removed": target,
        "filename": filename,
        "sheet_id": sheet_id or None,
        "pending_entry": pending_entry,
        "sheet": sheet,
        "remaining_keys": [_file_key(f) for f in remaining],
    }


def _drop_wizard_sheet(
    wizard: Any, sheet_id: str, actor_user_id: int | None, actor_name: str,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """뺀 도면을 그린 마법사 시트와 대기 그림을 지운다. 지운 대기 그림과 시트를 차례로 준다."""
    if not sheet_id or not isinstance(wizard, dict):
        return None, None
    entry = None
    pending = wizard.get("pending")
    if isinstance(pending, dict) and isinstance(pending.get(sheet_id), dict):
        entry = pending.pop(sheet_id)
    dropped: list[dict[str, Any]] = []
    sheets = wizard.get("sheets")
    if isinstance(sheets, list):
        dropped = [sheet for sheet in sheets if _is_sheet(sheet, sheet_id)]
        wizard["sheets"] = [sheet for sheet in sheets if not _is_sheet(sheet, sheet_id)]
    if entry is not None or dropped:
        # 마법사를 열어 둔 사람의 자동 저장이 지운 시트를 되살리지 않게 저장 시각을 바꾼다.
        # 마법사는 저장 시각이 다르면 옛 화면으로 보고 저장을 거절한다.
        wizard["updated_at"] = now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")
        wizard["updated_by"] = actor_user_id
        wizard["updated_by_name"] = actor_name
    return entry, dropped[-1] if dropped else None


def _is_sheet(sheet: Any, sheet_id: str) -> bool:
    """번호가 ``sheet_id`` 인 마법사 시트인가."""
    return isinstance(sheet, dict) and str(sheet.get("id") or "") == sheet_id
