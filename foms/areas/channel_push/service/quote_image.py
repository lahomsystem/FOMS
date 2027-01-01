"""견적 그림을 견적서 방으로 보낸다."""

from __future__ import annotations

import logging
import os
from typing import Any

from foms.areas.channel_push.queries.push_order import active_order
from foms.areas.channel_push.queries.push_slot import _try_claim_push_slot
from foms.areas.channel_push.schemas.limits import (
    _MAX_CHANGE_NOTE_LEN,
    _MIN_CHANGE_NOTE_LEN,
    _PUSH_SLOT_BUSY_MESSAGE,
    _RETIRED_GROUP_MESSAGE,
)
from foms.areas.channel_push.service.dispatch import dispatch_order_event
from foms.areas.channel_push.service.manual_push import _ensure_dispatch_sent
from foms.areas.channel_push.service.policy import (
    ChannelGroupRetiredError,
    ChannelGroupUnconfiguredError,
    get_routing_group_id,
)
from foms.areas.channel_push.service.push_failure import push_failure
from foms.areas.channel_push.service.push_record import _audit_channel_push, _record_push_metadata
from foms.core.channeltalk import is_configured
from foms.core.files import get_storage

__all__ = ["push_quote_image"]

logger = logging.getLogger("foms.api.channel.channel_integration")

#: 화면에 줄 답과 상태 번호.
Answer = tuple[dict[str, Any], int]

_ESTIMATE_PUSH_HISTORY_KEY = 'channeltalk_push_estimate'
_MAX_ESTIMATE_IMAGE_BYTES = 15 * 1024 * 1024

# PNG 파일은 늘 이 바이트로 시작한다. 보낸 쪽이 적은 종류(mimetype)는 믿을 수 없어 내용을 본다.
_PNG_MAGIC = b'\x89PNG\r\n\x1a\n'


def _safe_delete_estimate_upload(storage, key):
    """
    보내지 못한 그림을 보관함에서 지운다.

    지우다 실패해도 예외를 내지 않고 로그만 남긴다. 화면에는 보내지 못한 까닭이 나가야 한다.

    Args:
        storage: 파일 보관함.
        key (str): 지울 파일의 자리.
    """
    if not key:
        return
    try:
        storage.delete_file(key)
    except Exception as exc:  # noqa: BLE001 — 지우지 못한 것은 로그로 남기고, 보내지 못한 까닭을 그대로 알린다
        logger.warning("[채널톡 견적서푸쉬] 업로드 오브젝트 정리 실패 (key=%s): %s", key, exc)


def _refused(message: str, status: int) -> Answer:
    """까닭을 ``message`` 와 ``error`` 두 칸에 적은 답."""
    return {'success': False, 'message': message, 'error': message}, status


def _bad_request(message: str) -> Answer:
    """잘못 보낸 값을 알리는 답. ``error`` 칸이 없다."""
    return {'success': False, 'message': message}, 400


def _refuse_upload(order_id: str | None, image: Any) -> Answer | None:
    """주문 번호와 그림이 제대로 왔는지 본다. 괜찮으면 None."""
    if not order_id:
        return _bad_request('order_id가 없습니다.')
    if image is None or not image.filename:
        return _bad_request('견적서 이미지가 없습니다.')
    if (image.mimetype or '') != 'image/png':
        return _bad_request('견적서 이미지는 PNG 형식만 지원합니다.')

    image.stream.seek(0, os.SEEK_END)
    image_size = image.stream.tell()
    image.stream.seek(0)
    if image_size <= 0:
        return _bad_request('견적서 이미지가 비어 있습니다.')
    if image_size > _MAX_ESTIMATE_IMAGE_BYTES:
        return _bad_request('견적서 이미지가 너무 큽니다 (최대 15MB).')

    magic = image.stream.read(len(_PNG_MAGIC))
    image.stream.seek(0)
    if magic != _PNG_MAGIC:
        return _bad_request('견적서 이미지가 올바른 PNG 형식이 아닙니다.')
    return None


def _find_room() -> tuple[str, Answer | None]:
    """견적서 방 번호를 찾는다. 보낼 수 없으면 둘째 값에 답이 든다."""
    if not is_configured():
        return '', _refused('채널톡 환경변수(CHANNEL_APP_SECRET, CHANNEL_ID)가 서버에 설정되지 않았습니다.', 503)
    try:
        group_id = get_routing_group_id('manual', {'push_kind': 'estimate'})
    except ChannelGroupUnconfiguredError as exc:
        logger.warning("[채널톡 견적서푸쉬] 방 번호 미설정 — 안 보냄 (env=%s)", exc.env_name)
        return '', _refused(f'{exc.env_name} 환경변수가 설정되지 않았습니다.', 503)
    except ChannelGroupRetiredError as exc:
        logger.info("[채널톡 견적서푸쉬] retired group blocked (group_id=%s)", exc.group_id)
        return '', _refused(_RETIRED_GROUP_MESSAGE, 410)
    if not group_id:
        return '', _refused('CHANNEL_GROUP_ESTIMATE 환경변수가 설정되지 않았습니다.', 503)
    return group_id, None


def _refuse_note(change_note: str) -> Answer | None:
    """다시 보낼 때 적은 바뀐 내용의 길이를 본다. 괜찮으면 None."""
    if len(change_note) < _MIN_CHANGE_NOTE_LEN:
        return _bad_request(f'재전송 시 변경 내용을 {_MIN_CHANGE_NOTE_LEN}자 이상 입력해주세요.')
    if len(change_note) > _MAX_CHANGE_NOTE_LEN:
        return _bad_request(f'변경 내용은 최대 {_MAX_CHANGE_NOTE_LEN}자까지 입력할 수 있습니다.')
    return None


def _store_image(storage: Any, order: Any, image: Any) -> tuple[dict[str, str], Answer | None]:
    """그림을 보관함에 넣고 채널톡이 받아 갈 주소를 만든다. 못 하면 둘째 값에 답이 든다.

    Returns:
        ``({'key', 'filename', 'url'}, 답)``.
    """
    upload_name = f'estimate_{order.id}.png'
    uploaded = storage.upload_file(image, upload_name, folder=f'estimate_push/{order.id}')
    if not uploaded or not uploaded.get('success'):
        return {}, _refused((uploaded or {}).get('message') or '견적서 이미지 업로드에 실패했습니다.', 502)
    key = uploaded['key']
    url = storage.get_download_url(key, expires_in=3600)
    if not url:
        _safe_delete_estimate_upload(storage, key)
        return {}, _refused('견적서 이미지 다운로드 URL 생성에 실패했습니다.', 502)
    return {'key': key, 'filename': uploaded.get('filename') or upload_name, 'url': url}, None


def _send(storage: Any, order: Any, stored: dict[str, str], is_resend: bool, change_note: str, sender: str | None) -> dict:
    """견적서 방으로 보낸다. 실패하면 넣어 둔 그림을 지우고 예외를 그대로 올린다.

    보낸 뒤에는 지우지 않는다. 채널톡이 그 주소에서 그림을 받아 간다.
    """
    message = {
        'order_id': order.id,
        'customer_name': order.customer_name,
        'text': f'[견적서] {order.customer_name or ""}'.strip(),
        'is_retry': is_resend,
        'change_note': change_note,
        'files': [{'fileName': stored['filename'], 'url': stored['url'], 'mime': 'image/png'}],
        'push_kind': 'estimate',
        'pushed_by_name': sender,
    }
    try:
        result = dispatch_order_event(event_type='manual', data=message, raise_on_error=True)
        _ensure_dispatch_sent(result, 'estimate')
    except Exception:
        _safe_delete_estimate_upload(storage, stored['key'])
        raise
    return result


def _send_and_record(
    db: Any, storage: Any, order: Any, stored: dict[str, str], group_id: str, is_resend: bool, change_note: str, user: Any,
) -> Answer:
    """그림을 보내고, 보낸 것을 주문 문서와 감사 기록에 적는다."""
    sender = user.name if user else None
    result = _send(storage, order, stored, is_resend, change_note, sender)
    try:
        outcome = _record_push_metadata(
            db,
            order=order,
            history_key=_ESTIMATE_PUSH_HISTORY_KEY,
            push_kind='estimate',
            group_id=group_id,
            result=result,
            is_resend=is_resend,
            change_note=change_note,
            pushed_by_name=sender,
            actor_user_id=user.id if user else None,
        )
        _audit_channel_push(order, 'estimate', is_resend, actor_user_id=user.id if user else None)
    except Exception as exc:  # noqa: BLE001 — 그림은 이미 방에 올라갔다. 못 보냈다고 하면 같은 그림이 두 번 나간다
        logger.error("[채널톡 견적서푸쉬] 보낸 기록을 남기지 못했다: %s", exc, exc_info=True)
        return push_failure(exc, delivered=True)
    return {'success': True, **outcome.version_step()}, 200


def push_quote_image(db: Any, order_id: str | None, change_note: str, image: Any, user: Any) -> Answer:
    """견적 그림 한 장을 견적서 방으로 보내고 주문에 적는다.

    같은 주문을 둘이 한꺼번에 누르면 같은 그림이 두 번 나간다. 그래서 자리를 먼저 잡고 나서
    다시 보내는 것인지 본다.

    Args:
        db: 지금 요청의 세션.
        order_id: 화면이 보낸 주문 번호.
        change_note: 다시 보낼 때 무엇이 바뀌었는지 적은 글. 처음 보낼 때는 쓰지 않는다.
        image: 화면이 올린 PNG 파일.
        user: 보내는 직원.

    Returns:
        화면에 줄 답과 상태 번호. 채널톡으로 보내다 난 오류는 예외로 올린다.
    """
    if refusal := _refuse_upload(order_id, image):
        return refusal
    group_id, refusal = _find_room()
    if refusal:
        return refusal
    order = active_order(db, int(order_id))
    if not order:
        return {'success': False, 'message': f'주문 #{order_id}을 찾을 수 없습니다.'}, 404
    if not _try_claim_push_slot(db, order.id, 'estimate'):
        return {'success': False, 'message': _PUSH_SLOT_BUSY_MESSAGE, 'error': 'push_in_progress'}, 409

    history = (order.structured_data or {}).get(_ESTIMATE_PUSH_HISTORY_KEY) or {}
    is_resend = bool(history.get('pushed'))
    if not is_resend:
        change_note = ''
    elif refusal := _refuse_note(change_note):
        return refusal

    storage = get_storage()
    stored, refusal = _store_image(storage, order, image)
    if refusal:
        return refusal
    return _send_and_record(db, storage, order, stored, group_id, is_resend, change_note, user)
