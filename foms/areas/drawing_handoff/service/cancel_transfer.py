"""전달 취소의 규칙. 누가 취소할 수 있고, 취소하면 도면이 어느 모습으로 돌아가는지 정한다."""

from __future__ import annotations

import logging
from typing import Any, NamedTuple

from foms.areas.drawing_base.service.final_drawing_gate import is_final_upload_entry
from foms.areas.drawing_confirm.service.remove_one import drop_removed, removed_keys_since_latest_transfer
from foms.areas.drawing_confirm.service.revision import Refusal
from foms.services.erp_policy import can_modify_domain
from models import Order, User

logger = logging.getLogger(__name__)

#: 이력의 마지막 일이 이것이면 도면 상태가 이렇게 돌아간다. 남은 전달이 있으면 그때 보낸 도면이 아직 살아 있다.
STATUS_AFTER = {'REQUEST_REVISION': 'RETURNED', 'CONFIRM_RECEIPT': 'CONFIRMED', 'TRANSFER': 'TRANSFERRED'}


class CancelPlan(NamedTuple):
    """취소한 뒤의 도면 모습.

    ``final`` 은 확정한 뒤에 올린 최종 도면을 취소하는 것이라 도면 상태를 그대로 둔다는 뜻이다.
    ``new_keys`` 는 취소할 전달이 새로 올린 파일, ``leaves_nothing`` 은 돌아갈 도면이 한 장도 없다는 뜻이다.
    """

    final: bool
    status: str
    files: list[Any]
    last_transfer: dict[str, Any] | None
    history: list[Any]
    new_keys: set[str]
    removed: bool
    leaves_nothing: bool


def _latest_transfer_at(history: list[Any]) -> int | None:
    """이력에서 마지막 전달의 자리."""
    for at in range(len(history) - 1, -1, -1):
        entry = history[at]
        if isinstance(entry, dict) and entry.get('action') == 'TRANSFER':
            return at
    return None


def can_cancel_transfer(user: User, order: Order, s_data: dict[str, Any]) -> bool:
    """관리자, 이 주문의 도면 담당, 마지막으로 전달한 사람만 취소할 수 있다."""
    if user.role == 'ADMIN' or can_modify_domain(user, order, 'DRAWING_DOMAIN', False, None):
        return True
    history = list(s_data.get('drawing_transfer_history', []) or [])
    at = _latest_transfer_at(history)
    if at is None:
        return False
    try:
        return int(history[at].get('by_user_id')) == int(user.id)
    except Exception:  # noqa: BLE001 — 번호를 못 읽으면 취소할 수 없는 것으로 본다
        logger.warning('마지막 전달 실행자 번호를 못 읽음', exc_info=True)
        return False


def _file_key(file: dict[str, Any]) -> str:
    """파일의 이름표(없으면 빈 문자열)."""
    return (file.get('key') or '').strip()


def _files_before(transfer: dict[str, Any], current: list[Any], new_keys: set[str], mode: str) -> list[Any]:
    """그 전달을 하기 전의 도면. 전달할 때 적어 둔 것이 없으면(옛 이력) 지금 도면에서 새로 올린 것을 뺀다."""
    before = transfer.get('previous_current_files')
    if isinstance(before, list):
        return list(before)
    if mode == 'APPEND':
        return [f for f in current if isinstance(f, dict) and _file_key(f) not in new_keys]
    return []


def _state_before(history: list[Any], final: bool) -> tuple[str, dict[str, Any] | None]:
    """취소한 전달을 뺀 이력에서 돌아갈 도면 상태와, 살아 있는 마지막 전달을 찾는다."""
    if final:
        at = _latest_transfer_at(history)
        return 'CONFIRMED', None if at is None else history[at]
    for entry in reversed(history):
        action = entry.get('action') if isinstance(entry, dict) else None
        if isinstance(action, str) and action in STATUS_AFTER:
            return STATUS_AFTER[action], entry if action == 'TRANSFER' else None
    return 'PENDING', None


def plan_cancel(s_data: dict[str, Any]) -> CancelPlan | Refusal:
    """취소한 뒤의 도면 모습을 정한다. ``s_data`` 는 바꾸지 않는다."""
    history = list(s_data.get('drawing_transfer_history', []))
    last_entry = next((h for h in reversed(history) if isinstance(h, dict)), None)
    final = s_data.get('drawing_status') == 'CONFIRMED' and is_final_upload_entry(last_entry)
    if s_data.get('drawing_status') != 'TRANSFERRED' and not final:
        return Refusal("확정 대기('TRANSFERRED') 상태에서만 취소할 수 있습니다.", 400)
    current = list(s_data.get('drawing_current_files', []) or [])
    at = _latest_transfer_at(history)
    transfer = {} if at is None else history[at]
    mode = (transfer.get('mode') or 'APPEND').upper()
    new_keys = {_file_key(f) for f in (transfer.get('files') or []) if isinstance(f, dict)} - {''}
    before = _files_before(transfer, current, new_keys, mode)
    files = drop_removed(before, removed_keys_since_latest_transfer(history))  # 전달한 뒤에 뺀 도면은 되살리지 않는다
    if at is not None:
        history.pop(at)
    status, last_transfer = _state_before(history, final)
    return CancelPlan(
        final=final, status=status, files=files, last_transfer=last_transfer, history=history, new_keys=new_keys,
        removed=at is not None, leaves_nothing=bool(before) and not files and status != 'PENDING')
