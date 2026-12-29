"""보내기 한 번에 모은 값과, 보내기 전에 차례로 하는 검사.

검사 함수는 그만둘 까닭이 있으면 ``(본문, 상태 숫자)`` 를, 없으면 None 을 돌려준다. 부르는 차례는 ``run_manual_push`` 가 정한다.
"""

from __future__ import annotations

import copy
import logging
from dataclasses import dataclass, field
from typing import Any

from foms.areas.channel_push.queries.push_order import active_order
from foms.areas.channel_push.queries.push_slot import _try_claim_push_slot
from foms.areas.channel_push.schemas.limits import (
    _MAX_CHANGE_NOTE_LEN,
    _MAX_TEXT_LENGTH,
    _MIN_CHANGE_NOTE_LEN,
    _PUSH_SLOT_BUSY_MESSAGE,
    _RETIRED_GROUP_MESSAGE,
    _SERVER_COMPOSED_TEXT_KINDS,
    _SERVER_COMPOSED_WHEN_EMPTY_KINDS,
)
from foms.areas.channel_push.service.as_push_cycle import AsPushVerdict, compose_as_push
from foms.areas.channel_push.service.drawing_room_message import build_drawing_room_push_text
from foms.areas.channel_push.service.manager_room import resolve_manager_room
from foms.areas.channel_push.service.measure_message import build_measure_push_text
from foms.areas.channel_push.service.policy import (
    ChannelGroupRetiredError,
    ChannelGroupUnconfiguredError,
    get_routing_group_id,
)
from foms.areas.channel_push.service.push_record import _PUSH_KIND_CONFIG
from foms.core.channeltalk import is_configured
from foms.services.orders.as_drawing_views import (
    ROOM_PUSH_HISTORY_KEY as AS_ROOM_PUSH_HISTORY_KEY,
    room_push_round,
    room_push_text as as_room_push_text,
)
from foms.services.orders.construction_type import partner_load_date
from models import Order

__all__ = [
    "Answer",
    "PushJob",
    "claim_slot",
    "compose_text",
    "find_order",
    "find_room",
    "refuse",
    "require_change_note",
    "require_manager_room",
    "require_order_and_text",
    "require_push_kind",
]

logger = logging.getLogger("foms.api.channel.channel_integration")

#: 화면에 돌려줄 본문과 상태 숫자.
Answer = tuple[dict[str, Any], int]


@dataclass
class PushJob:
    """보내기 한 번. 앞 단계가 채운 값을 뒤 단계가 읽는다.

    Attributes:
        config: 이 종류의 첨부 분류 · 이력 칸 · 방 번호를 적는 환경변수 이름.
        as_room: 완료된 주문의 AS 도면을 도면방으로 보내는가.
        server_composes: 본문을 서버가 짓는가.
        saved: 보내기 전의 주문 문서를 베낀 것.
        as_verdict: 이번 AS 건에서 이미 보냈는지 가린 결과(AS 만).
        as_round: 도면방으로 보낼 AS 도면 차수(AS 도면만).
        attachments: 보내려고 고른 첨부.
        files: 채널톡에 넘길 파일.
        sent_attachment_ids: 그 파일들의 첨부 번호.
        delivered: 정해진 방에 글이 들어갔는가.
    """

    db: Any
    payload: dict[str, Any]
    actor: Any
    order_id: Any
    text: str
    kind: str
    change_note: str
    config: dict[str, str] = field(default_factory=dict)
    as_room: bool = False
    server_composes: bool = False
    group_id: str = ""
    order: Order = field(init=False)
    saved: dict[str, Any] = field(default_factory=dict)
    as_verdict: AsPushVerdict | None = None
    as_round: dict[str, Any] | None = None
    is_resend: bool = False
    attachments: list[Any] = field(default_factory=list)
    files: list[dict[str, Any]] = field(default_factory=list)
    sent_attachment_ids: list[int] = field(default_factory=list)
    delivered: bool = False

    @classmethod
    def read(cls, db: Any, payload: dict[str, Any], actor: Any) -> PushJob:
        """화면이 보낸 값을 읽는다."""
        return cls(
            db=db,
            payload=payload,
            actor=actor,
            order_id=payload.get('order_id'),
            text=(payload.get('text') or '').strip(),
            kind=payload.get('push_kind') or 'measurement',
            change_note=(payload.get('change_note') or '').strip(),
        )

    @property
    def actor_id(self) -> int | None:
        return self.actor.id if self.actor else None


def refuse(message: str, status: int, error: str | None = None) -> Answer:
    """보내지 않고 끝내는 답."""
    body: dict[str, Any] = {'success': False, 'message': message}
    if error is not None:
        body['error'] = error
    return body, status


def _refuse_long_text(text: str, what: str) -> Answer | None:
    if len(text) > _MAX_TEXT_LENGTH:
        return refuse(f'{what} 너무 깁니다 (최대 {_MAX_TEXT_LENGTH}자).', 400)
    return None


def require_push_kind(job: PushJob) -> Answer | None:
    """아는 종류인지 보고 그 종류의 설정을 채운다."""
    if job.kind not in _PUSH_KIND_CONFIG:
        return refuse(f'지원하지 않는 push_kind: {job.kind}', 400)
    job.config = _PUSH_KIND_CONFIG[job.kind]
    # AS 도면도 같은 도면방과 담당자 개인방으로 간다. 이력 칸만 따로 써서 원래 도면을 보낸 이력과 섞이지 않게 한다.
    job.as_room = job.kind == 'drawing_room' and job.payload.get('as_drawing') is True
    if job.as_room:
        job.config = {**job.config, 'history_key': AS_ROOM_PUSH_HISTORY_KEY}
    return None


def require_order_and_text(job: PushJob) -> Answer | None:
    """주문 번호가 있는지, 화면이 본문을 보내는 종류라면 그 글이 있는지 본다.

    AS 와 도면방의 본문은 서버가 저장된 주문으로 짓는다. 어느 화면에서 눌러도 같은 글이 나가야 하므로 화면이 보낸 글은 쓰지 않는다.
    """
    if not job.order_id:
        return refuse('order_id가 없습니다.', 400)
    job.server_composes = job.kind in _SERVER_COMPOSED_TEXT_KINDS or (
        job.kind in _SERVER_COMPOSED_WHEN_EMPTY_KINDS and not job.text
    )
    if job.server_composes:
        return None
    if not job.text:
        return refuse('전송할 텍스트가 없습니다. 변환 버튼을 먼저 누르거나 내용을 입력해주세요.', 400)
    return _refuse_long_text(job.text, '텍스트가')


def find_room(job: PushJob) -> Answer | None:
    """채널톡 열쇠가 있는지 보고 보낼 방 번호를 채운다."""
    if not is_configured():
        msg = '채널톡 환경변수(CHANNEL_APP_SECRET, CHANNEL_ID)가 서버에 설정되지 않았습니다.'
        return refuse(msg, 503, msg)
    try:
        job.group_id = get_routing_group_id('manual', {'push_kind': job.kind})
    except ChannelGroupUnconfiguredError as exc:
        logger.warning("[채널톡 수동푸쉬] 방 번호 미설정 — 안 보냄 (env=%s, push_kind=%s)", exc.env_name, job.kind)
        return _refuse_unset_room(exc.env_name)
    except ChannelGroupRetiredError as exc:
        logger.info("[채널톡 수동푸쉬] retired group blocked (group_id=%s, push_kind=%s)", exc.group_id, job.kind)
        return refuse(_RETIRED_GROUP_MESSAGE, 410, _RETIRED_GROUP_MESSAGE)
    return None if job.group_id else _refuse_unset_room(job.config['group_env'])


def _refuse_unset_room(env_name: str) -> Answer:
    msg = f'{env_name} 환경변수가 설정되지 않았습니다.'
    return refuse(msg, 503, msg)


def find_order(job: PushJob) -> Answer | None:
    """보낼 주문을 읽는다."""
    order = active_order(job.db, int(job.order_id))
    if not order:
        return refuse(f'주문 #{job.order_id}을 찾을 수 없습니다.', 404)
    job.order = order
    return None


def _manager_room_stop_message(db: Any, order: Order) -> str | None:
    """도면방으로 보내기 전에 확인받을 담당자 문제가 있으면 그 안내 글을, 없으면 None 을 돌려준다.

    개인방에 도면이 안 간 주문은 거의 다 누른 순간에 담당자가 비었거나 계정 이름과 달랐다. 나중에 담당자를 넣어도
    다시 보내지 않으면 개인방에는 끝내 가지 않는다. 그래서 담당자 칸만 고치면 풀리는 두 경우는 보내기 전에 멈춘다.
    방을 등록하지 않았거나 같은 이름의 방이 서로 다른 것은 관리자가 고칠 설정이라 막지 않는다.
    """
    lookup = resolve_manager_room(db, order)
    if lookup.reason == 'no_manager':
        return '이 주문에 담당자가 비어 있어 영업 담당자 개인방으로는 도면이 가지 않습니다.'
    if lookup.missing_users:
        missing = ', '.join(lookup.missing_users)
        return (
            f"담당자 칸의 '{missing}' 와 이름이 같은 사용자 계정이 없어 "
            '그 사람 개인방으로는 도면이 가지 않습니다.'
        )
    return None


def require_manager_room(job: PushJob) -> Answer | None:
    """담당자 개인방을 못 찾으면 멈춘다. 화면이 확인을 받고 ``allow_without_manager_room`` 을 달아 다시 부르면 지나간다."""
    if job.kind != 'drawing_room' or job.payload.get('allow_without_manager_room') is True:
        return None
    stop_message = _manager_room_stop_message(job.db, job.order)
    return refuse(stop_message, 409, 'manager_room_unresolved') if stop_message else None


def claim_slot(job: PushJob) -> Answer | None:
    """같은 주문에 같은 종류를 보내는 자리를 잡는다. 다시 보내기인지 가리기 전에 잡아야 두 번 누른 글이 두 번 나가지 않는다."""
    if _try_claim_push_slot(job.db, job.order.id, job.kind):
        job.db.refresh(job.order)  # 자리를 잡기 전에 읽은 이력으로 판정하면, 방금 나간 글이 또 나간다
        return None
    return refuse(_PUSH_SLOT_BUSY_MESSAGE, 409, 'push_in_progress')


def compose_text(job: PushJob) -> Answer | None:
    """서버가 짓는 종류면 저장된 주문으로 본문을 짓는다."""
    if job.kind == 'as':
        return _compose_as(job)
    if job.kind == 'drawing_room':
        return _compose_drawing_room(job)
    if job.kind in _SERVER_COMPOSED_WHEN_EMPTY_KINDS and job.server_composes:
        job.text = build_measure_push_text(job.order.structured_data or {}, load_date=partner_load_date(job.order))
        return _refuse_long_text(job.text, '실측 PUSH 본문이')
    return None


def _compose_as(job: PushJob) -> Answer | None:
    """AS 본문을 짓고 다시 보내기인지도 함께 가린다. 미리 보기와 같은 함수라 글과 판정이 어긋나지 않는다."""
    job.text, job.as_verdict = compose_as_push(job.order)
    if not job.text:
        return refuse('AS 접수 내용이 없습니다. AS 접수를 먼저 등록한 뒤 다시 시도해주세요.', 400)
    return _refuse_long_text(job.text, 'AS 접수 내용이')


def _compose_drawing_room(job: PushJob) -> Answer | None:
    """도면방 본문을 짓는다. AS 도면이면 보낼 차수를 고르고 본문 앞에 [AS] 를 붙인다."""
    if job.as_room:
        job.as_round = room_push_round(job.order.structured_data or {})
        if job.as_round is None:
            return refuse('도면방에 보낼 AS 도면이 없습니다. AS 도면을 먼저 보내 주세요.', 400)
    job.text = build_drawing_room_push_text(job.order)
    if job.text and job.as_round is not None:
        job.text = as_room_push_text(job.text, job.order.structured_data or {}, job.as_round)
    if not job.text:
        return refuse('주문 정보가 비어 있어 도면방에 보낼 본문을 만들 수 없습니다.', 400)
    return _refuse_long_text(job.text, '도면방 본문이')


def require_change_note(job: PushJob) -> Answer | None:
    """다시 보내기인지 가린다. 다시 보내기면 바뀐 내용이 있어야 하고, 처음이면 적어 보낸 내용을 버린다."""
    job.saved = copy.deepcopy(job.order.structured_data or {})
    previous = job.saved.get(job.config['history_key']) or {}
    job.is_resend = bool(previous.get('pushed'))
    # AS 는 접수 건마다 따로 본다. 앞 건을 보낸 이력이 있어도 새 건은 처음 보내는 것이다.
    if job.as_verdict is not None:
        job.is_resend = job.as_verdict.resend
    if not job.is_resend:
        job.change_note = ''
    elif len(job.change_note) < _MIN_CHANGE_NOTE_LEN:
        return refuse(f'재전송 시 변경 내용을 {_MIN_CHANGE_NOTE_LEN}자 이상 입력해주세요.', 400)
    if len(job.change_note) > _MAX_CHANGE_NOTE_LEN:
        return refuse(f'변경 내용은 최대 {_MAX_CHANGE_NOTE_LEN}자까지 입력할 수 있습니다.', 400)
    return None
