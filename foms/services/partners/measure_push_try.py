"""협력사 주문의 첫 영발을 보내려 한 기록과, 실패한 뒤의 안내 글.

글은 나갔는데 이력 저장만 실패했거나 채널톡의 답을 못 받으면 나갔는지 알 수 없다. 그런 주문을 서버가 저절로 다시
보내면 같은 글이 거듭 나가므로, 보내기 직전에 ``channel_delivery_logs`` 에 한 줄 적어 두고 가린다.
설계서: docs/specs/2026-12-29-partner-measure-push-catch-up_SPEC.md
"""
from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy.exc import IntegrityError

from foms.services.partners.channel_push import measure_catch_up_on, push_state
from models import ChannelDeliveryLog, Order

_MAX_TEXT_LENGTH = 4000  # channel_integration._MAX_TEXT_LENGTH 와 같다

#: 보내기 직전에 적는 표시. 이대로 남아 있으면 보내다 멈춘 것이라 나갔는지 모른다.
SENDING, SENT, FAILED, UNSURE = "sending", "sent", "failed", "unknown"
_SOURCE = "partner_measure_push"

ALREADY_NOTE = '영발은 이미 나갔습니다. 빠진 사진이 있으면 주문 화면에서 "영발 PUSH"를 한 번 더 눌러 주세요.'
LATER_NOTE = ('영발이 아직 안 나갔습니다. 10분쯤 뒤에 그때까지 올라온 사진과 함께 자동으로 보냅니다.\n'
              '바로 보내려면 주문 화면에서 "영발 PUSH"를 눌러 주세요.')
UNSURE_NOTE = ('영발이 나갔는지 확인하지 못했습니다. 본사에 영발을 받았는지 물어봐 주세요.\n'
               '안 나갔으면 주문 화면에서 "영발 PUSH"를 눌러 주세요.')
NOT_SENT_NOTE = '영발이 나가지 않았습니다. 주문 화면에서 "영발 PUSH"를 눌러 보내 주세요.'


def start_try(db, order: Order) -> bool:
    """영발을 처음 보내기 직전에 "보내는 중"이라고 적고 커밋한다. 보낸 뒤 이력을 못 적어도 이 줄이 남아 서버가 거듭 보내지 않는다.

    줄은 주문마다 하나다. 전에 확실히 실패한 줄만 다시 "보내는 중"으로 바꾼다.

    Returns:
        이번 보내기가 이 줄을 잡았으면 참. 앞의 보내기가 아직 끝나지 않았거나 나갔는지 모르면 거짓이고, 그 표시는 그대로 둔다.
    """
    taken = _row(db, order.id).filter(ChannelDeliveryLog.status == FAILED).update(
        {"status": SENDING}, synchronize_session=False)
    if not taken and _row(db, order.id).first() is None:
        db.add(ChannelDeliveryLog(event_key=f"{_SOURCE}:{order.id}", source_type=_SOURCE, source_id=order.id,
                                  order_id=order.id, target_type="group", target_id="measurement", status=SENDING))
        taken = 1
    try:
        db.commit()
    except IntegrityError:  # 같은 순간에 다른 보내기가 먼저 적었다
        db.rollback()
        return False
    return bool(taken)


def finish_try(db, order_id: int, status: str, *, is_mine: bool) -> None:
    """보낸 결과를 적는다. 내가 잡은 줄이 아니면 "확실히 안 나갔다"고 적지 않는다. 앞의 글이 나갔을 수 있다."""
    if status == FAILED and not is_mine:
        return
    _row(db, order_id).update({"status": status}, synchronize_session=False)
    db.commit()


def _row(db, order_id: int):
    return db.query(ChannelDeliveryLog).filter(
        ChannelDeliveryLog.source_type == _SOURCE, ChannelDeliveryLog.source_id == order_id)


def unsure_order_ids(db, order_ids: Iterable[int]) -> set[int]:
    """영발이 나갔는지 모르는 주문들 — 서버가 저절로 다시 보내면 안 된다."""
    return {row[0] for row in db.query(ChannelDeliveryLog.source_id).filter(
        ChannelDeliveryLog.source_type == _SOURCE, ChannelDeliveryLog.source_id.in_(list(order_ids)),
        ChannelDeliveryLog.status.in_((SENDING, UNSURE)))}


def failed_note(db, order: Order, text: str) -> str:
    """영발을 보내려다 실패한 뒤 협력사에게 보일 글. 실제로 어떻게 됐는지에 맞춘다."""
    if push_state(order)["measurement"]["pushed"]:
        return ALREADY_NOTE
    if unsure_order_ids(db, [order.id]):
        return UNSURE_NOTE
    # 너무 긴 글은 채널톡이 받지 않아 서버가 다시 해도 나가지 않는다.
    return LATER_NOTE if measure_catch_up_on() and len(text) <= _MAX_TEXT_LENGTH else NOT_SENT_NOTE
