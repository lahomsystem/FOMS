"""보낸 결과를 주문 문서와 이력에 적는다."""

import copy
import datetime
import hashlib
import json
import logging
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.channel_push.service.as_attachments import last_pushed_max_attachment_id
from foms.core.auth import log_access
from foms.core.jobs import enqueue_side_effect
from foms.core.order_doc import execute_order_mutation
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import OrderEvent

logger = logging.getLogger("foms.api.channel.channel_integration")

# 보낸 결과를 적을 때만 쓰는 이름들. 글을 보내는 일과는 상관없다.
# 채널톡이 돌려준 message_id 는 보내기 한 번마다 하나뿐이라, 같은 결과를 두 번 적어도 이것으로 가려 이력이 하나만 남는다.
_PUSH_POLICY_ID = 'CHANNEL_PUSH'             # 영수 기록의 policy_id
_PUSH_EVENT_TYPE = 'CHANNELTALK_PUSH'        # OrderEvent.event_type
_PUSH_EFFECT_TYPE = 'CHANNEL_PUSH_RECORDED'  # 바깥일 장부의 effect_type
_PUSH_SIDEFX_DOMAIN = 'ORDER_EVENT'          # 바깥일 장부의 source_domain
_PUSH_CHANGE_LOG_CAP = 20                    # 주문 문서에 남길 다시 보낸 기록의 수

# push_kind → (첨부 category, structured_data 이력 키, 그룹 환경변수명)
_PUSH_KIND_CONFIG = {
    'measurement': {
        'category': 'measurement',
        'history_key': 'channeltalk_push',
        'group_env': 'CHANNEL_GROUP_MEASUREMENT',
    },
    'drawing': {
        'category': 'drawing',
        'history_key': 'channeltalk_push_drawing',
        'group_env': 'CHANNEL_GROUP_DRAWING',
    },
    'as': {
        'category': 'as',
        'history_key': 'channeltalk_push_as',
        'group_env': 'CHANNEL_GROUP_AS',
    },
    # 실측 PUSH: 영발(measurement)과 같은 본문·같은 실측 첨부를 실측방으로 한 번 더 보낸다.
    # 이력 키는 분리한다 — 영발을 보냈다고 실측 PUSH 가 재전송으로 취급되면 안 된다.
    'measure_room': {
        'category': 'measurement',
        'history_key': 'channeltalk_push_measure_room',
        'group_env': 'CHANNEL_GROUP_MEASURE_ROOM',
    },
    # 도면방 PUSH: 현재 전달본 도면만 도면방으로. category 는 'drawing' 을 공유하지만
    # 이력 키는 분리한다 — 발주 PUSH 를 보냈다고 도면방 PUSH 가 재전송이 되면 안 된다.
    'drawing_room': {
        'category': 'drawing',
        'history_key': 'channeltalk_push_drawing_room',
        'group_env': 'CHANNEL_GROUP_DRAWING_ROOM',
    },
}


def _push_mutation_hashes(
    order_id: int, push_kind: str, send_ref, is_resend: bool, change_note: str, group_id
) -> tuple:
    """(scope_hash, request_hash) — receipt 저장·same-key/different-hash 감지용 sha256.

    Args:
        order_id: 대상 주문 id(scope 축).
        push_kind: measurement/drawing/estimate(scope 축).
        send_ref: 전송 message_id(없으면 None) — request 신원.
        is_resend: 재전송 여부(request 내용).
        change_note: 재전송 변경 메모(request 내용).
        group_id: 전송 대상 채널 그룹(request 내용).

    Returns:
        (scope_hash, request_hash): 둘 다 64자 sha256 hex.
    """
    scope = hashlib.sha256(f"{_PUSH_POLICY_ID}:{order_id}:{push_kind}".encode()).hexdigest()
    request_payload = json.dumps(
        {
            'order_id': order_id,
            'push_kind': push_kind,
            'message_id': send_ref,
            'is_resend': is_resend,
            'change_note': change_note,
            'group_id': group_id,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return scope, hashlib.sha256(request_payload.encode()).hexdigest()


@dataclass(frozen=True)
class _PushNote:
    """주문에 적을 보내기 한 번의 결과. ``write`` 는 주문 줄을 잠근 뒤에 불린다."""

    history_key: str
    push_kind: str
    group_id: Any
    message_id: Any
    send_ref: str | None
    sent_at: str
    is_resend: bool
    change_note: str
    pushed_by_name: str | None
    actor_user_id: int | None
    attachment_ids: list | None
    as_cycle_id: str | None

    def write(self, sess: Any, orders: list) -> dict[int, list[str]]:
        """이력 칸 · 주문 기록 · 바깥일 장부를 차례로 적고, 새로 읽어야 할 화면 이름을 돌려준다."""
        order = orders[0]
        saved = copy.deepcopy(order.structured_data or {})
        saved[self.history_key] = self._history(saved.get(self.history_key) or {})
        order.structured_data = saved
        flag_modified(order, 'structured_data')

        event = self._event(order.id)
        sess.add(event)
        sess.flush()  # 아래 장부가 이 기록의 번호를 가리킨다
        if self.send_ref:
            self._enqueue(sess, order.id, event.id)
        return {order.id: [f"ORDER_DETAIL:{order.id}", "ORDERS_INDEX"]}

    def _history(self, prev: dict) -> dict[str, Any]:
        """이력 칸에 새로 적을 값. 다시 보낸 것이면 바뀐 내용을 앞의 것에 잇는다."""
        history = {
            'pushed': True,
            'message_id': self.message_id,
            'group_id': self.group_id,
            'sent_at': self.sent_at,
            'is_modified': self.is_resend,
        }
        if self.is_resend:
            line = {'at': self.sent_at, 'by': self.pushed_by_name, 'note': self.change_note, 'message_id': self.message_id}
            history['change_log'] = [*(prev.get('change_log') or []), line][-_PUSH_CHANGE_LOG_CAP:]
        # 다음에 보낼 때 아직 안 보낸 첨부를 가리는 근거다. 번호 목록은 이번 것만 둔다. 쌓으면 주문 문서가 끝없이 커진다.
        # 가장 큰 번호는 줄이지 않는다. 첨부 없이 다시 보냈다고 줄이면 이미 보낸 사진이 안 보낸 것으로 되살아난다.
        if self.attachment_ids is not None:
            ids = [int(i) for i in self.attachment_ids if isinstance(i, int)]
            history['attachment_ids'] = ids
            history['max_attachment_id'] = max([*ids, last_pushed_max_attachment_id(prev)])
        if self.as_cycle_id:
            history['as_cycle_id'] = self.as_cycle_id
        return history

    def _event(self, order_id: int) -> OrderEvent:
        return OrderEvent(
            order_id=order_id,
            event_type=_PUSH_EVENT_TYPE,
            payload={
                'push_kind': self.push_kind,
                'history_key': self.history_key,
                'message_id': self.message_id,
                'group_id': self.group_id,
                'is_resend': self.is_resend,
            },
            created_by_user_id=self.actor_user_id,
        )

    def _enqueue(self, sess: Any, order_id: int, event_id: int) -> None:
        enqueue_side_effect(
            sess,
            source_domain=_PUSH_SIDEFX_DOMAIN,
            source_id=event_id,
            effect_type=_PUSH_EFFECT_TYPE,
            payload={'order_id': order_id, 'push_kind': self.push_kind, 'message_id': self.message_id},
            dedupe_key=f"{_PUSH_EFFECT_TYPE}:{self.push_kind}:{order_id}:{self.send_ref}",
            provider_idempotency_key=self.send_ref,
        )


def _send_ref(message_id: Any, push_kind: str, order_id: int) -> str | None:
    """같은 결과를 두 번 적는지 가리는 데 쓸 번호.

    번호가 없거나 칸(64자)보다 길면 None 이다. 그때는 겹친 것을 가리지 못할 뿐, 글은 이미 나갔으니 기록은 그대로 남긴다.
    """
    if not message_id:
        return None
    send_ref = str(message_id)
    if len(send_ref) > 64:
        logger.warning(
            "[채널톡 %s푸쉬] message_id 길이 초과로 dedupe 생략 (order_id=%s, len=%s)",
            push_kind, order_id, len(send_ref),
        )
        return None
    return send_ref


def _record_push_metadata(
    db,
    *,
    order,
    history_key: str,
    push_kind: str,
    group_id,
    result: dict,
    is_resend: bool,
    change_note: str,
    pushed_by_name,
    actor_user_id,
    attachment_ids=None,
    as_cycle_id=None,
):
    """이미 보낸 글의 결과를 주문에 적고 커밋한다.

    이력 칸 · 주문 판 번호 · 영수 기록 · 주문 기록 · 바깥일 장부가 한꺼번에 남거나 한꺼번에 없던 일이 된다.
    같은 결과를 두 번 적어도 message_id 로 가려 하나만 남는다.

    Args:
        result: ``dispatch_order_event`` 가 돌려준 값.
        attachment_ids: 이번에 실제로 보낸 첨부 번호. None 이면 이력에 첨부를 적지 않는다.
        as_cycle_id: 이번에 보낸 AS 건. 다음에 보낼 때 같은 건을 다시 보내는 것인지 가린다.

    Returns:
        ``execute_order_mutation`` 의 결과.
    """
    msg_id = result.get('message_id')
    if not msg_id:
        logger.warning("[채널톡 %s푸쉬] 전송 성공이나 message_id 미수신 (order_id=%s)", push_kind, order.id)
    sent_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    send_ref = _send_ref(msg_id, push_kind, order.id)
    scope_hash, request_hash = _push_mutation_hashes(order.id, push_kind, send_ref, is_resend, change_note, group_id)
    note = _PushNote(
        history_key=history_key, push_kind=push_kind, group_id=group_id, message_id=msg_id, send_ref=send_ref,
        sent_at=sent_at, is_resend=is_resend, change_note=change_note, pushed_by_name=pushed_by_name,
        actor_user_id=actor_user_id, attachment_ids=attachment_ids, as_cycle_id=as_cycle_id,
    )
    try:
        outcome = execute_order_mutation(
            db, actor_user_id=actor_user_id, policy_id=_PUSH_POLICY_ID, order_ids=[order.id], scope_hash=scope_hash,
            request_hash=request_hash, mutation=note.write, idempotency_key=send_ref,
        )
        db.commit()
    except Exception:
        db.rollback()
        raise
    return outcome


def _audit_channel_push(order, push_kind: str, is_resend: bool, *,
                        actor_user_id, files_count: int | None = None,
                        manager_room_group_id: str | None = None,
                        manager_room_group_ids: list[str] | None = None,
                        manager_room_sent: bool | None = None) -> None:
    """채널톡 발송 1건을 구조화 감사로 남긴다(고객에게 나간 것은 반드시 추적 가능해야 한다).

    본문은 남기지 않는다 — 발송 텍스트에는 고객 정보가 섞인다(원장 PII 최소화).
    발송 본문 이력은 ``channel_delivery_logs`` 가 이미 소유한다.

    :param order: 대상 :class:`~models.Order`.
    :param push_kind: 발송 종류(``as``·``estimate`` 등).
    :param is_resend: 재발송 여부.
    :param actor_user_id: 발송자 user id.
    :param files_count: 함께 보낸 파일 수(있으면).
    :param manager_room_group_id: 담당자 개인 도면방 그룹 id(찾았으면).
    :param manager_room_group_ids: 실제로 나간 담당자 개인방 전부(담당자 여럿이면 여럿).
    :param manager_room_sent: 담당자 개인방까지 실제로 나갔는지(도면방 PUSH 만).
    """
    context = order_audit_context(order)
    log_access(
        describe_order_action(order_id=order.id, action="CHANNEL_PUSH_SENT",
                              note=f"{push_kind}{' 재발송' if is_resend else ''}", **context),
        actor_user_id,
        action="CHANNEL_PUSH_SENT", target_type="order", target_id=int(order.id),
        detail={"push_kind": push_kind, "is_resend": bool(is_resend),
                "files_count": files_count,
                "manager_room_group_id": manager_room_group_id,
                "manager_room_group_ids": manager_room_group_ids,
                "manager_room_sent": manager_room_sent, **context},
    )
