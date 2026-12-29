"""직원이 누른 보내기 한 번을 처음부터 끝까지 한다."""

import logging
import traceback
from dataclasses import dataclass, field
from typing import Any

from foms.areas.channel_push.service.dispatch import dispatch_order_event
from foms.areas.channel_push.service.manager_room import resolve_manager_room
from foms.areas.channel_push.service.push_checks import (
    Answer,
    PushJob,
    claim_slot,
    compose_text,
    find_order,
    find_room,
    require_change_note,
    require_manager_room,
    require_order_and_text,
    require_push_kind,
)
from foms.areas.channel_push.service.push_files import build_files, choose_attachments
from foms.areas.channel_push.service.push_record import _audit_channel_push, _record_push_metadata
from foms.services.channel_client import may_have_been_sent

logger = logging.getLogger("foms.api.channel.channel_integration")


def _ensure_dispatch_sent(result: Any, push_kind: str) -> None:
    """채널톡이 예외 없이 보내지 않고 넘어갔으면 예외를 올린다.

    보낼 방이 비어 있으면 ``send_group_message`` 는 예외 대신 ``success=False`` 를 돌려준다. 그대로 두면 화면에는
    보냈다고 나오는데 아무 글도 가지 않고, 이력에는 ``message_id`` 없는 가짜 기록이 남는다.

    Args:
        result: ``dispatch_order_event`` 가 돌려준 값.
        push_kind: 로그에 남길 종류.

    Raises:
        RuntimeError: 보내지 않았을 때. 부르는 쪽은 이것을 502 로 답한다.
    """
    if isinstance(result, dict) and result.get('success'):
        return
    logger.error("[채널톡 %s푸쉬] 전송이 수행되지 않았다 (result=%s)", push_kind, result)
    raise RuntimeError('채널톡이 메시지를 보내지 않았습니다 (전송 대상 그룹 미지정 등).')


def run_manual_push(db, payload: dict, actor, *, pushed_by_name: str | None = None) -> tuple[dict, int]:
    """채널톡 보내기 한 번. ERP 화면과 협력사 화면이 같이 쓴다.

    이 사람이 이 주문을 보내도 되는지는 부르는 쪽이 먼저 가린다.

    Args:
        db: 요청 세션. 다 보내면 이력과 함께 커밋한다.
        payload: ``order_id`` · ``text`` · ``push_kind`` · ``change_note`` · ``attachment_ids``(AS) ·
            ``as_drawing`` 과 ``allow_without_manager_room``(도면방).
        actor: 보내는 사용자.
        pushed_by_name: 이력에 남길 보낸 사람 이름. 없으면 ``actor.name`` 을 쓴다.

    Returns:
        (응답 본문, HTTP 상태). 실패했지만 글은 이미 들어갔을 수 있으면 본문에 ``maybe_sent: True`` 를 싣는다.
    """
    job = None
    try:
        job = PushJob.read(db, payload, actor)
        # 차례를 바꾸면 안 된다. 자리를 잡은 뒤에 다시 보내기인지 가려야 같은 글이 두 번 나가지 않는다.
        stopped = (
            require_push_kind(job)
            or require_order_and_text(job)
            or find_room(job)
            or find_order(job)
            or require_manager_room(job)
            or claim_slot(job)
            or compose_text(job)
            or require_change_note(job)
            or choose_attachments(job)
        )
        if stopped:
            return stopped
        build_files(job)
        return _send_and_record(job, pushed_by_name or (actor.name if actor else None))
    except RuntimeError as e:
        # 채널톡이 열쇠를 내주지 않았거나 글을 거절했다.
        err_msg = str(e)
        logger.error("[채널톡 수동푸쉬] RuntimeError: %s", err_msg)
        return {'success': False, 'message': f'채널톡 API 오류: {err_msg}', 'error': err_msg, **_maybe_sent(job, e)}, 502
    except Exception as e:  # noqa: BLE001 — 화면은 무엇이 틀렸든 까닭이 적힌 JSON 답을 받아야 안내할 수 있다
        err_msg = str(e)
        logger.error("[채널톡 수동푸쉬] 예외: %s\n%s", err_msg, traceback.format_exc())
        return {'success': False, 'message': f'서버 오류: {err_msg}', 'error': err_msg, **_maybe_sent(job, e)}, 500


def _maybe_sent(job: PushJob | None, exc: Exception) -> dict[str, bool]:
    """실패 답에 덧붙일 표시. 글은 이미 들어갔을 수 있다(기록만 실패했거나 답을 못 받았다)."""
    return {'maybe_sent': True} if (job and job.delivered) or may_have_been_sent(exc) else {}


def _send_and_record(job: PushJob, pushed_by_name: str | None) -> Answer:
    """정해진 방으로 보내고, 도면방이면 담당자 개인방에도 보낸 뒤 이력을 적는다.

    앞의 방이 실패하면 여기서 끝나므로 개인방에도 가지 않고 이력도 남지 않는다.
    """
    data = {
        'order_id': job.order.id,
        'customer_name': job.order.customer_name,
        'text': job.text,
        'is_retry': job.is_resend,
        'change_note': job.change_note,
        'files': job.files,
        'push_kind': job.kind,
        'pushed_by_name': pushed_by_name,
    }
    result = dispatch_order_event(event_type='manual', data=data, raise_on_error=True)
    _ensure_dispatch_sent(result, job.kind)
    job.delivered = True
    rooms = _send_to_manager_rooms(job, data) if job.kind == 'drawing_room' else _ManagerRooms()
    version = _record(job, result, pushed_by_name, rooms)

    response = {'success': True, 'files_count': len(job.files), **version}
    if job.kind == 'drawing_room':
        response['manager_room_sent'] = rooms.sent
        if rooms.note:
            response['message'] = rooms.note
    return response, 200


@dataclass
class _ManagerRooms:
    """담당자 개인방에 보낸 결과.

    Attributes:
        group_id: 처음 찾은 개인방.
        group_ids: 실제로 나간 개인방 모두.
        sent: 담당자 모두의 개인방에 나갔는가. 도면방이 아니면 None.
        note: 화면에 띄울 안내 글.
    """

    group_id: str | None = None
    group_ids: list[str] = field(default_factory=list)
    sent: bool | None = None
    note: str | None = None


def _send_to_manager_rooms(job: PushJob, data: dict[str, Any]) -> _ManagerRooms:
    """담당자마다 개인방에 같은 글과 첨부를 보낸다.

    도면방에는 이미 나갔으니 되돌릴 수 없다. 한 곳이 실패해도 나머지는 보내고, 못 보낸 곳은 답에 적어 알린다.
    """
    lookup = resolve_manager_room(job.db, job.order)
    rooms = _ManagerRooms(group_id=lookup.group_id)
    failed = 0
    for group_id in lookup.group_ids:
        try:
            result = dispatch_order_event(event_type='manual', data={**data, 'group_id': group_id}, raise_on_error=True)
            _ensure_dispatch_sent(result, job.kind)
            rooms.group_ids.append(group_id)
        except Exception as exc:  # noqa: BLE001 — 도면방에는 이미 나갔으니 어떤 실패도 보내기 전체를 실패로 만들면 안 된다
            logger.error(
                "[채널톡 도면방] 담당자 개인방 전송 실패 (order=%s, manager=%s, group=%s): %s",
                job.order.id, lookup.manager_name, group_id, exc, exc_info=True,
            )
            failed += 1
    # 담당자 가운데 방을 못 찾은 사람이 있으면, 찾은 방에 다 나갔어도 모두 보낸 것이 아니다.
    rooms.sent = bool(lookup.group_ids) and not failed and not lookup.message
    rooms.note = (
        f"도면방에는 보냈지만 담당자 '{lookup.manager_name}' 개인방 전송이 {failed}곳 실패했습니다."
        if failed else lookup.message
    )
    return rooms


def _record(job: PushJob, result: dict[str, Any], pushed_by_name: str | None, rooms: _ManagerRooms) -> dict[str, Any]:
    """주문 이력과 감사 기록을 남기고, 화면이 새로 쥘 주문 판 번호를 돌려준다."""
    outcome = _record_push_metadata(
        job.db,
        order=job.order,
        history_key=job.config['history_key'],
        push_kind=job.kind,
        group_id=job.group_id,
        result=result,
        is_resend=job.is_resend,
        change_note=job.change_note,
        pushed_by_name=pushed_by_name,
        actor_user_id=job.actor_id,
        attachment_ids=job.sent_attachment_ids,
        as_cycle_id=job.as_verdict.cycle_id if job.as_verdict is not None else None,
    )
    _audit_channel_push(
        job.order, job.kind, job.is_resend,
        actor_user_id=job.actor_id,
        files_count=len(job.files),
        manager_room_group_id=rooms.group_id,
        manager_room_group_ids=rooms.group_ids or None,
        manager_room_sent=rooms.sent,
    )
    return outcome.version_step()
