"""알림톡이 카카오로 갔는지 문자로 갔는지 확인한다."""

from __future__ import annotations

import copy
import logging

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.alimtalk.service.history import _parse_history_time
from foms.areas.alimtalk.service.provider import _classify_error, _solapi_lookup_channel, is_configured, resolve_brand
from foms.areas.alimtalk.service.send import _session_factory
from foms.services.datetime_kst import now_utc_naive
from models import Order

logger = logging.getLogger("foms.services.kakao_alimtalk")

#: 발송 직후엔 벤더가 아직 카톡→문자 전환을 결정하지 않았다(접수 시점 type=ATA). 이만큼
#: 지난 뒤에 한 번 조회해야 실제 나간 채널을 알 수 있다.
ALIMTALK_CHANNEL_PROBE_DELAY_SEC = 60

#: 벤더 조회 결과 ``type`` 이 이 집합이면 카톡이 실패해 문자로 대체발송된 것이다.
_TEXT_CHANNELS = frozenset({"SMS", "LMS", "MMS"})


def is_text_channel(channel: object) -> bool:
    """이력의 channel 값이 '문자로 나갔다'를 뜻하는지 판정한다(화면 문구 SSOT)."""
    return str(channel or "").upper() in _TEXT_CHANNELS


def _unconfirmed(error: str) -> dict:
    """채널을 확정하지 못했다는 답."""
    return {"channel": None, "checked": False, "cached": False, "error": error}


def _answer_without_asking(sd: dict, history: dict) -> dict | None:
    """벤더에 묻지 않고 바로 줄 답. 물어봐야 하면 ``None``."""
    if history.get("error") is not None or not history.get("message_id"):
        # 실패했거나 벤더 id 가 없는 건은 확인할 채널 자체가 없다.
        return _unconfirmed("nothing_to_confirm")
    if history.get("channel_checked_at"):
        return {"channel": history.get("channel"), "checked": True, "cached": True, "error": None}
    sent_at = _parse_history_time(history.get("sent_at"))
    if sent_at is not None:
        elapsed = (now_utc_naive() - sent_at).total_seconds()
        if elapsed < ALIMTALK_CHANNEL_PROBE_DELAY_SEC:
            return _unconfirmed("too_early")
    if not is_configured(resolve_brand(sd)):
        return _unconfirmed("not_configured")
    return None


def _save_channel(session: Session, order: Order, channel: str | None) -> None:
    """알아낸 채널을 이력에 적고 커밋한다.

    벤더 왕복 동안 사용자가 주문을 저장했을 수 있다. 그 사이의 저장본을 덮지 않도록 쓰기 직전에
    잠그고 다시 읽는다(structured_data 전체를 통째로 되쓰는 구조라 필수). 저장 중이면 끝나기를 기다린다.
    """
    session.refresh(order, with_for_update=True)
    now = now_utc_naive()
    next_sd = copy.deepcopy(order.structured_data or {})
    record = next_sd.get("alimtalk_measurement")
    record = record if isinstance(record, dict) else {}
    record["channel"] = channel
    record["channel_checked_at"] = now.isoformat()
    next_sd["alimtalk_measurement"] = record
    order.structured_data = next_sd
    flag_modified(order, "structured_data")
    session.commit()


def confirm_channel(order_id: int) -> dict:
    """발송된 알림톡이 실제 어느 채널로 나갔는지 벤더에 **한 번** 물어 이력에 굳힌다.

    카톡(ATA)으로 접수된 건이 실패하면 벤더가 문자(SMS/LMS)로 대체발송하는데, 그 전환은
    발송 직후엔 알 수 없다. 그래서 발송 1분 뒤에 이 함수가 한 번 조회한다.

    벤더 호출이 성공하면 결과가 비어 있어도 ``channel_checked_at`` 을 남긴다 — '물어봤다'는
    사실 자체가 재조회를 멈추는 기준이다(무한 재시도 방지). 호출이 실패하면 아무것도
    쓰지 않아 다음 기회에 다시 물을 수 있다.

    Args:
        order_id: 주문 id.

    Returns:
        ``{'channel': str | None, 'checked': bool, 'cached': bool, 'error': str | None}``.
        ``checked`` 는 채널 확정이 끝났는지, ``cached`` 는 이전 조회 결과를 그대로 돌려준
        것인지(이번에 벤더를 부르지 않음)를 뜻한다.
    """
    session = _session_factory()
    try:
        order = session.get(Order, order_id)
        if order is None:
            return _unconfirmed("order_not_found")
        sd = order.structured_data or {}
        history = sd.get("alimtalk_measurement")
        history = history if isinstance(history, dict) else {}
        answer = _answer_without_asking(sd, history)
        if answer is not None:
            return answer

        try:
            channel = _solapi_lookup_channel(str(history.get("message_id")))
        except Exception as exc:  # noqa: BLE001 — 조회 실패는 삼키지 않고 코드로 답한다(이력은 그대로)
            code = _classify_error(exc)
            logger.warning("알림톡 채널 조회 실패 (order_id=%s, error=%s): %s",
                           order_id, code, exc)
            return _unconfirmed(code)

        _save_channel(session, order, channel)
        logger.info("알림톡 채널 확정 (order_id=%s, channel=%s)", order_id, channel)
        return {"channel": channel, "checked": True, "cached": False, "error": None}
    finally:
        session.close()
