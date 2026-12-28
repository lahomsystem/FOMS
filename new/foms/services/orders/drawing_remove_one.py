"""컨펌 전 도면 한 장 빼기 — 계산 부분(설계서 2026-12-08-drawing-remove-one-before-confirm).

도면을 영업에 넘긴 뒤(``TRANSFERRED``) 또는 수정 요청을 받은 뒤(``RETURNED``) 제품이 빠져도, 지금까지는 도면 한 장만
콕 집어 뺄 길이 없었다(첨부 탭 휴지통은 전달된 도면을 막는다). 이 모듈은 ``structured_data`` 사본을 제자리에서 바꾸는
순수 계산만 한다 — DB · 저장소 · 알림은 라우트(``foms/api/drawing/erp_orders_drawing_remove.py``)가 맡는다.

규칙:
- 허용 상태 ``TRANSFERRED`` · ``RETURNED``. ``CONFIRMED`` 이후는 '확정 뒤 제품 취소'를 쓴다.
- 빼고 나서 0장이 남으면 거절 — 전달 취소를 쓴다.
- 빠진 도면은 ``drawing_excluded_files`` 로 옮긴다(``apply_partial_confirm`` 과 같은 모양, 이유 ``removed_before_confirm``).
- 그 도면이 마법사 시트(``sheet_id``)이면 시트와 대기 그림을 함께 지운다(저장소 정리는 라우트가 한다).
- ``drawing_transfer_history`` 에 ``REMOVE`` 줄을 남긴다. 전달 취소가 빠진 도면을 되살리지 않게
  :func:`removed_keys_since_latest_transfer` 가 마지막 TRANSFER 줄 뒤의 REMOVE 줄 key 를 돌려준다.
"""
from __future__ import annotations

from typing import Any, Iterable

from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.confirm_drawing_gate import effective_drawing_status
from foms.services.orders.drawing_transfer import clean_sheet_id
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy, user_can_read_order

#: 정책 번호(``order_mutation_policy.POLICY_REGISTRY``).
DRAWING_REMOVE_ONE_POLICY_ID = "DRAWING_REMOVE_ONE"
#: 뺄 수 있는 도면 상태.
REMOVABLE_STATUSES = frozenset({"TRANSFERRED", "RETURNED"})
#: ``drawing_excluded_files[].excluded_reason`` 값.
EXCLUDED_REASON = "removed_before_confirm"
#: ``drawing_transfer_history[].action``(옛 줄과 같은 칸 이름) — ``type`` 에도 같은 값을 적는다.
HISTORY_ACTION = "REMOVE"
#: 사유 최대 글자 수(알림 · 기록에 그대로 실린다).
REASON_MAX_LEN = 200

MSG_AFTER_CONFIRM = "도면을 확정한 뒤에는 도면 한 장만 뺄 수 없어요. '확정 뒤 제품 취소'를 써 주세요."
MSG_WRONG_STATUS = "도면을 전달한 뒤나 수정 요청을 받은 뒤에만 도면 한 장을 뺄 수 있어요."
MSG_NOT_FOUND = "빼려는 도면을 찾을 수 없어요. 화면을 새로고침해 주세요."
MSG_LAST_ONE = "마지막 한 장은 뺄 수 없어요. 도면을 모두 거둘 때는 '전달 취소'를 써 주세요."
MSG_REASON_REQUIRED = "도면을 빼는 사유를 적어 주세요."
MSG_KEY_REQUIRED = "빼려는 도면을 알려 주세요."
MSG_NOT_MY_ORDER = "내 주문의 도면만 뺄 수 있어요."

#: 확정 이후 — 생산 · 시공 단계도 도면 상태는 ``CONFIRMED`` 로 남는다.
_POST_CONFIRM_STATUSES = frozenset({"CONFIRMED"})


class DrawingRemoveError(ValueError):
    """빼기를 할 수 없는 경우. ``status`` 는 HTTP 상태, ``code`` 는 화면이 가르는 짧은 이름."""

    def __init__(self, message: str, *, status: int, code: str):
        super().__init__(message)
        self.status = status
        self.code = code


def _file_key(entry: Any) -> str:
    return str(entry.get("key") or "").strip() if isinstance(entry, dict) else ""


def _current_files(sd: Any) -> list[dict]:
    raw = sd.get("drawing_current_files") if isinstance(sd, dict) else None
    return [f for f in raw if isinstance(f, dict) and _file_key(f)] if isinstance(raw, list) else []


def clean_reason(value: Any) -> str:
    """사유 글을 앞뒤 공백 없이 :data:`REASON_MAX_LEN` 자까지만."""
    return str(value or "").strip()[:REASON_MAX_LEN]


def can_remove_drawing_before_confirm(user: Any, order: Any) -> bool:
    """[빼기] 단추를 보일지 — 허용 상태이고, 지금 도면이 2장 이상이며, 이 사람이 뺄 수 있다.

    프리랜서 영업은 영업팀이라 정책은 통과하지만, 자기 주문(:func:`user_can_read_order`)에서만 뺀다(2026-12-08 사장님).

    화면(주문 화면 첨부 '도면' 칸 · 도면 작업실 도면 목록)은 이 한 함수로 단추를 가른다. 서버 라우트도 같은 세 가지를
    다시 판정하므로(상태 · 0장 · 권한) 화면이 틀려도 서버가 막는다.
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
    """이력에서 **마지막 TRANSFER 줄 뒤에** 남은 REMOVE 줄들의 key 모음.

    전달 취소는 마지막 TRANSFER 줄의 ``previous_current_files`` 로 되돌린다. 그 전달 뒤에 뺀 도면은 되살리면 안 되므로
    되돌릴 목록에서 이 key 들을 거른다. TRANSFER 줄이 없으면 이력 전체의 REMOVE 줄을 본다.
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
    """``files`` 에서 ``removed_keys`` 에 든 key 의 줄만 뺀 목록(순서 유지)."""
    return [f for f in files if _file_key(f) not in removed_keys]


def check_removable(sd: Any, key: str, reason: str) -> dict:
    """상태 · 사유 · key · 0장 규칙을 확인하고 빼려는 도면 줄을 돌려준다(바꾸지 않는다).

    Raises:
        DrawingRemoveError: 400(사유 · key 빔) · 404(그 key 없음) · 409(상태 · 마지막 한 장).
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
    """도면 한 장을 ``sd`` 사본에서 제자리로 뺀다(호출자가 ``deepcopy`` 한 dict · 저장은 호출자).

    Returns:
        ``{removed, sheet_id, pending_entry, sheet, remaining_keys}`` — ``removed`` 는 빠진 도면 줄, ``pending_entry`` ·
        ``sheet`` 는 함께 지운 마법사 대기 그림 · 시트(없으면 ``None``; 저장소 정리는 호출자가 이 값으로 한다).

    Raises:
        DrawingRemoveError: :func:`check_removable` 과 같다.
    """
    target = check_removable(sd, key, reason)
    previous = [dict(f) for f in _current_files(sd)]
    sd["drawing_current_files"] = [f for f in _current_files(sd) if _file_key(f) != key]

    excluded = list(sd.get("drawing_excluded_files") or [])
    excluded.append(dict(target, excluded_reason=EXCLUDED_REASON, excluded_at=at_iso))
    sd["drawing_excluded_files"] = excluded

    sheet_id = clean_sheet_id(target.get("sheet_id"))
    pending_entry = None
    removed_sheet = None
    if sheet_id:
        dw = sd.get("drawing_wizard")
        if isinstance(dw, dict):
            pending = dw.get("pending")
            if isinstance(pending, dict) and isinstance(pending.get(sheet_id), dict):
                pending_entry = pending.pop(sheet_id)
            sheets = dw.get("sheets")
            if isinstance(sheets, list):
                kept = []
                for sheet in sheets:
                    if isinstance(sheet, dict) and str(sheet.get("id") or "") == sheet_id:
                        removed_sheet = sheet
                        continue
                    kept.append(sheet)
                dw["sheets"] = kept
            if pending_entry is not None or removed_sheet is not None:
                # 열려 있던 마법사의 자동 저장이 옛 시트를 되살리지 않게 저장 시각을 바꾼다 —
                # 마법사 저장은 base_updated_at 이 이 값과 다르면 stale 로 거절한다(wizard.py 상태 저장).
                dw["updated_at"] = now_utc_naive().strftime("%Y-%m-%d %H:%M:%S")
                dw["updated_by"] = actor_user_id
                dw["updated_by_name"] = actor_name

    filename = str(target.get("filename") or "").strip() or key.rsplit("/", 1)[-1]
    history = list(sd.get("drawing_transfer_history") or [])
    history.append({
        "type": HISTORY_ACTION,
        "action": HISTORY_ACTION,
        "key": key,
        "filename": filename,
        "reason": reason,
        "by": actor_name,
        "by_user_name": actor_name,
        "by_user_id": actor_user_id,
        "note": f"{filename} 뺌 · 사유: {reason}",
        "at": at_iso,
        "previous_current_files": previous,
    })
    sd["drawing_transfer_history"] = history
    return {
        "removed": target,
        "filename": filename,
        "sheet_id": sheet_id or None,
        "pending_entry": pending_entry,
        "sheet": removed_sheet,
        "remaining_keys": [_file_key(f) for f in sd["drawing_current_files"]],
    }
