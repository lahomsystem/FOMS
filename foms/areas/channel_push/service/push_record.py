"""보낸 결과를 주문 문서와 이력에 적는다."""

import copy
import datetime
import hashlib
import json
import logging

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.channel_push.service.as_attachments import last_pushed_max_attachment_id
from foms.core.auth import log_access
from foms.core.jobs import enqueue_side_effect
from foms.core.order_doc import execute_order_mutation
from foms.services.audit_message_display import describe_order_action
from foms.services.orders.audit_order_context import order_audit_context
from models import OrderEvent

logger = logging.getLogger("foms.api.channel.channel_integration")

# CHANNEL-WRITER-01: push 전송 결과 metadata 를 기록하는 typed command 상수.
# 전송(transport provider: dispatch_order_event/channel_functions)은 무변경 — 아래 이름들은
# 오직 metadata 기록 축(mutation_version/receipt/OrderEvent/side-effect outbox)에만 쓴다.
# message_id 는 한 send 의 안정적 신원이므로 idempotency/dedupe 축으로 삼는다(같은 send
# 결과를 두 번 기록해도 receipt replay + outbox dedupe 로 history/event 정확히 1).
_PUSH_POLICY_ID = 'CHANNEL_PUSH'             # execute_order_mutation receipt policy_id
_PUSH_EVENT_TYPE = 'CHANNELTALK_PUSH'        # OrderEvent.event_type
_PUSH_EFFECT_TYPE = 'CHANNEL_PUSH_RECORDED'  # side-effect outbox effect_type
_PUSH_SIDEFX_DOMAIN = 'ORDER_EVENT'          # outbox one-of FK 매트릭스 도메인
_PUSH_CHANGE_LOG_CAP = 20                    # structured_data 이력 change_log 보존 개수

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
    """채널톡 push 전송 결과·metadata 를 typed command 로 원자 기록한다 (CHANNEL-WRITER-01).

    전송(dispatch_order_event)은 이 함수 밖에서 이미 끝났다(transport provider 무변경).
    여기서는 그 결과를 REV-00 ``execute_order_mutation`` 한 transaction 으로 묶어
    ``structured_data[history_key]`` 이력 + ``mutation_version`` bump + idempotency receipt +
    ``OrderEvent`` 1 + side-effect outbox **dedupe** enqueue 를 원자화한다. 같은 send 결과를
    두 번 기록(재시도)해도 receipt replay(같은 message_id) + outbox dedupe 로 history/event 는
    **정확히 1**(중복 폭주 없음). structured_data 수정은 lock 아래에서 copy.deepcopy +
    flag_modified 로 수행한다.

    Args:
        db: business transaction 세션(호출자 소유; 이 함수가 commit).
        order: 대상 Order(scope/order_ids 용, id 만 사용; 실제 write 는 lock 된 행에서).
        history_key: structured_data 이력 키(channeltalk_push[_drawing|_estimate]).
        push_kind: measurement/drawing/estimate.
        group_id: 전송된 채널 그룹 id(metadata).
        result: dispatch_order_event 반환 dict(``message_id`` 포함 가능).
        is_resend: 재전송이면 change_log 를 누적한다.
        change_note: 재전송 변경 메모(재전송이 아니면 '').
        pushed_by_name: 전송자 표시명(change_log 기록).
        actor_user_id: receipt/OrderEvent actor(로그인 사용자 id).
        attachment_ids: 이번에 실제로 전송한 첨부 id 목록(AS-FRESH-01 provenance).
        as_cycle_id: (AS) 이 PUSH 가 나간 AS 건 id — 다음 PUSH 가 같은 건 다시 보내기인지 가르는 축.

    Returns:
        MutationResult: ``replayed`` 여부 포함. 호출자는 성공 응답만 만들면 된다.
    """
    msg_id = result.get('message_id')
    if not msg_id:
        logger.warning(
            "[채널톡 %s푸쉬] 전송 성공이나 message_id 미수신 (order_id=%s)", push_kind, order.id
        )
    sent_at = datetime.datetime.now(datetime.timezone.utc).isoformat()

    # message_id 없는 degraded 경로는 dedupe 축이 없으므로 idempotency/dedupe 를 끈다
    # (NULL 은 서로 distinct → 매번 새 receipt/outbox; 원본 동작과 동일하게 항상 기록).
    send_ref = str(msg_id) if msg_id else None
    # idempotency_key 는 String(64). ChannelTalk message id 는 짧지만 외부 입력이므로 64자
    # 초과 시 dedupe 를 끄고 계속 기록한다(500 대신 graceful — 원본 동작과 동일).
    if send_ref and len(send_ref) > 64:
        logger.warning(
            "[채널톡 %s푸쉬] message_id 길이 초과로 dedupe 생략 (order_id=%s, len=%s)",
            push_kind, order.id, len(send_ref),
        )
        send_ref = None
    idempotency_key = send_ref
    dedupe_key = (
        f"{_PUSH_EFFECT_TYPE}:{push_kind}:{order.id}:{send_ref}" if send_ref else None
    )
    scope_hash, request_hash = _push_mutation_hashes(
        order.id, push_kind, send_ref, is_resend, change_note, group_id
    )

    def _mutate(sess, orders):
        """row lock 아래에서 이력 write + OrderEvent 1 + side-effect dedupe enqueue."""
        o = orders[0]
        sd = copy.deepcopy(o.structured_data or {})
        prev = sd.get(history_key) or {}
        next_push = {
            'pushed': True,
            'message_id': msg_id,
            'group_id': group_id,
            'sent_at': sent_at,
            'is_modified': is_resend,
        }
        if is_resend:
            change_log = list(prev.get('change_log') or [])
            change_log.append({
                'at': sent_at,
                'by': pushed_by_name,
                'note': change_note,
                'message_id': msg_id,
            })
            next_push['change_log'] = change_log[-_PUSH_CHANGE_LOG_CAP:]
        # 발송 provenance(AS-FRESH-01 T9): 다음 PUSH 의 "미발송분" 판정 근거.
        # attachment_ids 는 **최신 1회분만** 둔다(누적하면 append-only JSONB 가 부푼다).
        # max_attachment_id 만 단조 유지 — 첨부를 0건 보낸 재전송이 기준선을 되돌리면
        # 이미 보낸 파일이 "미발송"으로 되살아난다.
        if attachment_ids is not None:
            ids = [int(i) for i in attachment_ids if isinstance(i, int)]
            next_push['attachment_ids'] = ids
            next_push['max_attachment_id'] = max([*ids, last_pushed_max_attachment_id(prev)])
        if as_cycle_id:
            next_push['as_cycle_id'] = as_cycle_id
        sd[history_key] = next_push
        o.structured_data = sd
        flag_modified(o, 'structured_data')

        event = OrderEvent(
            order_id=o.id,
            event_type=_PUSH_EVENT_TYPE,
            payload={
                'push_kind': push_kind,
                'history_key': history_key,
                'message_id': msg_id,
                'group_id': group_id,
                'is_resend': is_resend,
            },
            created_by_user_id=actor_user_id,
        )
        sess.add(event)
        sess.flush()  # event.id 확보(outbox one-of FK 참조)

        if dedupe_key:
            enqueue_side_effect(
                sess,
                source_domain=_PUSH_SIDEFX_DOMAIN,
                source_id=event.id,
                effect_type=_PUSH_EFFECT_TYPE,
                payload={'order_id': o.id, 'push_kind': push_kind, 'message_id': msg_id},
                dedupe_key=dedupe_key,
                provider_idempotency_key=send_ref,
            )
        return {o.id: [f"ORDER_DETAIL:{o.id}", "ORDERS_INDEX"]}

    try:
        outcome = execute_order_mutation(
            db,
            actor_user_id=actor_user_id,
            policy_id=_PUSH_POLICY_ID,
            order_ids=[order.id],
            scope_hash=scope_hash,
            request_hash=request_hash,
            mutation=_mutate,
            idempotency_key=idempotency_key,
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
