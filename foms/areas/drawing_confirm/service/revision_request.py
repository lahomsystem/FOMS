"""도면 수정 요청을 받아 주문에 적고 도면팀에 알린다."""

from __future__ import annotations

import copy
import logging
from typing import Any, NamedTuple

from sqlalchemy.orm import Session

from foms.areas.drawing_base.service.fix import idents_for_keys
from foms.areas.drawing_base.service.gate_followups import (
    invalidate_after_drawing_revision,
    invalidate_customer_confirmation,
)
from foms.areas.drawing_confirm.queries.revision import add_drawing_team_notice, add_log
from foms.areas.drawing_confirm.service.revision import (
    Refusal,
    _order_customer_name,
    _order_label,
    put_document,
    written_at,
)
from foms.areas.drawing_confirm.service.revision_files import MAX_REVISION_FILES, normalize_revision_files
from foms.areas.drawing_confirm.service.revision_notify import KIND_REVISION, push_to_drawing_team, show_to_drawing_team
from foms.areas.drawing_confirm.service.revision_source import (
    notification_message_prefix,
    notification_title,
    parse_revision_source,
)
from foms.areas.drawing_fix.service.requests import numbers_label
from foms.services.erp_display import _can_modify_sales_domain
from foms.services.notifications.production_change import (
    apply_production_change_alert,
    finalize_production_change_alert,
)
from models import Notification, Order, User

logger = logging.getLogger(__name__)

DRAWING_REVISION_REQUEST_POLICY_ID = 'DRAWING_REVISION_REQUEST'


class RevisionRequest(NamedTuple):
    """화면이 보낸 수정 요청. ``sent`` 는 받은 본문 그대로다."""

    sent: dict[str, Any]
    note: Any
    files: list[dict[str, Any]]
    source_fields: dict[str, str]
    target_keys: list[str]


class SavedRequest(NamedTuple):
    """저장한 수정 요청에서 알림을 보낼 때 쓰는 것."""

    notice: Notification
    customer_name: str
    production_notice: list[Notification] | None
    production_notice_is_new: bool


def read_revision_request(order_id: int, data: dict[str, Any]) -> RevisionRequest | Refusal:
    """본문을 읽는다. 주문을 잠그기 전에 참고 파일과 요청 출처부터 거른다.

    참고 파일 칸이 없거나 비어 있으면 파일 없는 요청이다. 태블릿의 도면 검토 화면은 이 칸을 보내지 않는다.
    이 주문의 파일이 아닌 것이 하나라도 섞여 있으면 그것만 버리지 않고 요청을 거절한다.
    """
    note = data.get('note', '')
    raw_files = data.get('files')
    files: list[dict[str, Any]] = []
    if raw_files is not None:
        files, rejects = normalize_revision_files(order_id, raw_files)
        if rejects:
            too_many = isinstance(raw_files, list) and len(raw_files) > MAX_REVISION_FILES
            return Refusal(f'참고 파일은 {MAX_REVISION_FILES}개까지 올릴 수 있습니다.' if too_many
                           else '참고 파일 경로가 올바르지 않습니다. 파일을 다시 올려 주세요.', 400, 'INVALID_REVISION_FILE')
    source_fields, source_err = parse_revision_source(data)
    if source_err:
        return Refusal('요청 출처 값이 올바르지 않습니다.', 400, source_err)
    # 도면을 하나만 고르던 화면은 target_drawing_key 로 보낸다.
    only_key = (data.get('target_drawing_key') or '').strip()
    keys = data.get('target_drawing_keys') or []
    if only_key and only_key not in keys:
        keys = [only_key]
    return RevisionRequest(data, note, files, source_fields, keys)


def save_revision_request(
    db: Session, order: Order, order_id: int, asked: RevisionRequest, user: User, user_id: int | None,
) -> SavedRequest | Refusal:
    """잠근 주문에 수정 요청을 적고 알림 줄과 감사 기록을 만든다. 저장(commit)은 부른 쪽이 한다."""
    document = copy.deepcopy(order.structured_data or {})
    current_files = list(document.get('drawing_current_files', []) or [])
    if not _can_modify_sales_domain(user, order, document, False, None):
        message = '도면 수정 요청 권한이 없습니다. (지정된 주문 담당자만 가능)'
        if user.role == 'MANAGER':
            message += ' (긴급 오버라이드가 필요합니다.)'
        return Refusal(message, 403)
    targets = _chosen_drawings(current_files, asked.target_keys)
    if isinstance(targets, Refusal):
        return targets
    if document.get('drawing_status') not in ['TRANSFERRED', 'CONFIRMED']:
        return Refusal('도면 전달(확정 대기) 상태에서만 수정 요청 가능합니다.', 400)
    keys, numbers = targets
    _write_request(document, asked, keys, numbers, user, user_id)
    put_document(db, order_id, document, user_id=user.id, policy_id=DRAWING_REVISION_REQUEST_POLICY_ID,
                 payload=asked.sent)

    customer_name = _order_customer_name(document)
    notice = add_drawing_team_notice(
        db, order_id, kind=KIND_REVISION, title=notification_title(asked.source_fields),
        message=_notice_text(order_id, customer_name, asked, numbers), actor_id=user_id, actor_name=user.name)
    production_notice, is_new = _add_production_notice(db, order, user, user_id)
    add_log(db, user_id, f"주문 #{order_id} 도면 수정 요청")
    return SavedRequest(notice, customer_name, production_notice, is_new)


def tell_revision_request(db: Session, order: Order, order_id: int, saved: SavedRequest, user: User) -> None:
    """저장(commit)한 뒤 도면팀과 생산팀에 알리고 목록 화면이 새로 읽게 한다."""
    people = push_to_drawing_team(db, saved.notice)
    invalidate_after_drawing_revision(order)
    show_to_drawing_team(people, saved.notice, order_id, KIND_REVISION, user,
                         customer_name=saved.customer_name, interrupt=True)
    try:
        finalize_production_change_alert(db, saved.production_notice, created_new=saved.production_notice_is_new)
    except Exception as e:
        logger.warning("production change finalize (revision) failed: %s", e, exc_info=True)


def _number_of(current_files: list[Any], key: str) -> int | None:
    """그 도면이 몇 번째인가(1부터). 없으면 ``None``."""
    for number, drawing in enumerate(current_files, start=1):
        if ((drawing or {}).get('key') or '').strip() == key:
            return number
    return None


def _chosen_drawings(current_files: list[Any], keys: list[str]) -> tuple[list[str], list[int]] | Refusal:
    """고칠 도면의 (key 목록, 번호 목록). 도면이 한 장뿐이면 고르지 않아도 그 도면이다."""
    if not current_files:
        return keys, []
    if not keys and len(current_files) > 1:
        return Refusal('수정 요청할 도면 번호를 선택해주세요.', 400)
    if not keys:
        only_key = ((current_files[0] or {}).get('key') or '').strip()
        return ([only_key], [1]) if only_key else (keys, [])
    numbers = []
    for key in keys:
        number = _number_of(current_files, key)
        if number is None:
            return Refusal(f'선택한 수정 대상 도면을 찾을 수 없습니다: {key}', 400)
        numbers.append(number)
    return keys, numbers


def _write_request(
    document: dict[str, Any], asked: RevisionRequest, keys: list[str], numbers: list[int], user: User,
    user_id: int | None,
) -> None:
    """도면 상태를 '수정 요청됨'으로 바꾸고 이력에 요청을 한 줄 적는다. 고객 확인도 다시 받게 한다."""
    document['drawing_status'] = 'RETURNED'
    history = list(document.get('drawing_transfer_history', []))
    history.append({
        'action': 'REQUEST_REVISION',
        'by_user_id': user_id,
        'by_user_name': user.name,
        'at': written_at(),
        'note': asked.note,
        'files': asked.files,
        'files_count': len(asked.files),
        'target_drawing_keys': keys if keys else None,
        'target_drawing_numbers': numbers if numbers else None,
        'target_drawing_key': keys[0] if len(keys) == 1 else None,
        'target_drawing_number': numbers[0] if len(numbers) == 1 else None,
        # 생산 · 시공 단계에서 온 요청은 여기 적힌 도면만 막는다.
        'target_idents': idents_for_keys(document, keys) or None,
        **asked.source_fields,
    })
    invalidate_customer_confirmation(document, history[-1])
    document['drawing_transfer_history'] = history


def _notice_text(order_id: int, customer_name: str, asked: RevisionRequest, numbers: list[int]) -> str:
    """도면팀이 받는 알림 글."""
    text = (notification_message_prefix(asked.source_fields) + _order_label(order_id, customer_name)
            + " 도면 수정 요청이 접수됐어요.")
    if numbers:
        text += f" 대상: {numbers_label(numbers)}."
    text += f" 메모: {asked.note}"
    if asked.files:
        text += f" (첨부 {len(asked.files)}건)"
    return text


def _add_production_notice(
    db: Session, order: Order, user: User, user_id: int | None,
) -> tuple[list[Notification] | None, bool]:
    """생산에 넘어간 주문이면 생산팀 알림 줄도 만든다. 못 만들어도 수정 요청은 저장한다."""
    try:
        return apply_production_change_alert(
            db, order, "drawing", "도면 수정요청", actor_user_id=user_id, actor_name=user.name)
    except Exception as e:
        logger.warning("production change alert (revision) failed: %s", e, exc_info=True)
        return None, False
