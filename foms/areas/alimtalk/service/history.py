"""보낸 알림톡과 건너뛴 까닭을 주문에 적는다."""

from __future__ import annotations

import copy
import datetime
import logging
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.alimtalk.schemas.template import build_dedupe_key, build_draft_schedule_signature
from foms.services.datetime_kst import now_utc_naive
from models import Order, OrderEvent, User

logger = logging.getLogger("foms.services.kakao_alimtalk")
_EVENT_SENT = "ALIMTALK_SENT"
_EVENT_FAILED = "ALIMTALK_FAILED"

#: 이 사유들은 **슬롯(outbox 행)을 소진하지 않고** 이력만 남긴다 — 원인(전화번호 오타·
#: 브랜드 템플릿 미승인)이 해소되면 같은 일정이라도 다음 저장에서 자동 발송돼야 하기
#: 때문이다(D3 단계 가동). 나머지 사유(미설정·draft·일정없음)는 이력도 남기지 않는다.
_RECORDED_SKIP_REASONS = frozenset({"no_valid_phone", "brand_profile_missing"})


def _resolve_sender_name(session: Session, sent_by: int | None) -> str | None:
    """발송 시점의 사용자 표시명을 이력에 함께 굳힌다(자동 발송이면 ``None``).

    화면의 발송 흔적 칩은 추가 요청 없이 ``structured_data`` 만 읽어 그리므로 읽기 시점에
    id 를 이름으로 바꿀 기회가 없다. 이름이 나중에 바뀌어도 '그때 보낸 사람'이 남는 편이
    이력으로 옳다(T15).

    Args:
        session: 기록 트랜잭션의 세션.
        sent_by: 수동 발송자 user id(자동이면 ``None``).

    Returns:
        표시명. 자동 발송이거나 사용자를 찾을 수 없으면 ``None``.
    """
    if sent_by is None:
        return None
    user = session.get(User, int(sent_by))
    name = getattr(user, "name", None) if user is not None else None
    return str(name) if name else None


def _write_structured(order: Order, sd: dict[str, Any]) -> None:
    """이 모듈의 **유일한** ``Order.structured_data`` 쓰기 지점.

    REV-99 writer 게이트는 ``flag_modified(<recv>, "structured_data")`` 자리를 파일 단위로
    센다. 이력 종류가 늘 때마다 쓰기 지점을 새로 만들면 그때마다 EXTERNAL 이 하나씩 늘어
    검토 기록이 흐려진다 — 이력 조립은 각자 하고, 굳히는 곳은 여기 하나로 모은다.

    Args:
        order: 대상 주문.
        sd: 되쓸 structured_data 전체(호출자가 deepcopy 로 만든 사본).
    """
    order.structured_data = sd
    flag_modified(order, "structured_data")


SHARE_HISTORY_KEY = "alimtalk_share"

#: 흔적을 남기는 공유 종류.
#: 2026-09-01 사용자 결정은 묶음(bundle)만이었다. 2026-09-23 사용자 결정으로 뒤집는다 —
#: 도면 단독·계약서(견적서) 단독 링크도 고객에게 나간 메시지라 흔적이 없으면 "보냈는지"를
#: 화면에서 확인할 길이 없다. 세 종류가 같은 ``sd['alimtalk_share']`` 한 칸(마지막 발송)을
#: 쓰고 ``kind`` 로 갈린다 — 레코드 모양은 그대로라 기존 묶음 이력과 호환된다(마이그레이션 없음).
SHARE_TRACKED_KINDS = ("drawing", "estimate", "bundle")


def record_share_history(
    session: Session,
    order: Order,
    *,
    kind: str,
    channel: str,
    share_id: int | None,
    error: str | None,
    sent_by: int | None,
) -> dict[str, Any] | None:
    """공유 링크 발송 흔적을 ``sd['alimtalk_share']`` 에 남긴다(커밋은 호출자 몫).

    실측 예약 안내 흔적(:data:`alimtalk_measurement`)과 **대칭이되 별개 레코드**다. 두
    메시지는 서로 다른 안내라, 한 칸에 합치면 "아직 안 보냄"이 무엇을 안 보냈다는 뜻인지
    화면에서 갈리지 않는다.

    ``Order.structured_data`` 를 통째로 되쓰므로 **쓰기 직전 재조회**한다 — 벤더 왕복
    사이에 다른 요청이 저장한 내용을 덮지 않기 위해서다(T15 에서 같은 구조로 밟은 함정).

    Args:
        session: 기록 트랜잭션의 세션.
        order: 대상 주문.
        kind: 공유 종류(``drawing``/``estimate``/``bundle``).
        channel: 발송 경로(``alimtalk``/``sms``).
        share_id: 공유 row id(추적용, 없으면 ``None``).
        error: 실패 사유 코드(성공이면 ``None``).
        sent_by: 발송자 user id.

    Returns:
        화면이 그대로 그릴 수 있는 이력 dict. 추적 대상 종류가 아니면 ``None``
        (아무것도 쓰지 않는다).
    """
    if kind not in SHARE_TRACKED_KINDS:
        return None

    session.refresh(order)
    now = now_utc_naive()
    record: dict[str, Any] = {
        "sent_at": now.isoformat() if error is None else None,
        "kind": kind,
        "channel": channel,
        "share_id": int(share_id) if share_id is not None else None,
        "error": error,
        "sent_by": sent_by,
        "sent_by_name": _resolve_sender_name(session, sent_by),
    }
    sd = copy.deepcopy(order.structured_data or {})
    sd[SHARE_HISTORY_KEY] = record
    _write_structured(order, sd)
    return record


def _record_history(
    session: Session,
    order: Order,
    *,
    dedupe_key: str | None,
    message_id: str | None,
    error: str | None,
    sent_by: int | None,
    event_id: int | None,
) -> None:
    """``sd['alimtalk_measurement']`` 와 OrderEvent 이력을 같은 tx 에 기록한다.

    ``event_id`` 가 오면 자동 경로가 미리 만든 앵커 이벤트를 최종 상태로 승격한다
    (이벤트 중복 생성 방지). 커밋은 호출자가 소유한다.
    """
    now = now_utc_naive()
    sd = copy.deepcopy(order.structured_data or {})
    sd["alimtalk_measurement"] = {
        "sent_at": now.isoformat() if error is None else None,
        "message_id": message_id,
        "dedupe_key": dedupe_key,
        "error": error,
        "sent_by": sent_by,
        "sent_by_name": _resolve_sender_name(session, sent_by),
        # 채널(카톡 ATA / 문자 대체발송 SMS·LMS)은 발송 직후엔 알 수 없다 — 카톡이 실패해야
        # 벤더가 바꾸기 때문이다. 1분 뒤 조회가 채운다(confirm_channel). None = 미확정.
        "channel": None,
        "channel_checked_at": None,
    }
    _write_structured(order, sd)

    event = session.get(OrderEvent, event_id) if event_id else None
    if event is None:
        event = OrderEvent(order_id=order.id, created_by_user_id=sent_by, created_at=now)
        session.add(event)
    event.event_type = _EVENT_SENT if error is None else _EVENT_FAILED
    event.payload = {
        "dedupe_key": dedupe_key,
        "message_id": message_id,
        "error": error,
        "manual": sent_by is not None,
    }


def _record_skip(session: Session, order: Order, reason: str) -> None:
    """슬롯(outbox 행)을 소진하지 않고 스킵 사유만 이력에 남긴다.

    같은 일정·같은 사유가 이미 기록돼 있으면 아무것도 하지 않는다 — 같은 주문을 반복
    저장할 때 타임라인이 동일 실패 이벤트로 도배되는 것을 막는다. 커밋은 호출자 몫.
    """
    sd = order.structured_data or {}
    dedupe_key = build_dedupe_key(int(order.id), sd)
    previous = sd.get("alimtalk_measurement")
    previous = previous if isinstance(previous, dict) else {}
    if previous.get("dedupe_key") == dedupe_key and previous.get("error") == reason:
        return
    logger.info("알림톡 자동 발송 스킵 (order_id=%s, reason=%s)", order.id, reason)
    _record_history(
        session,
        order,
        dedupe_key=dedupe_key,
        message_id=None,
        error=reason,
        sent_by=None,
        event_id=None,
    )


def _already_sent(
    order: Order, dedupe_key: Optional[str], *, manual: bool = False
) -> bool:
    """이미 같은 안내가 고객에게 도달했으면 True(재전달 시 Solapi 0회).

    판정 축이 둘이다. 막으려는 것은 **같은 키의 재사용이 아니라 같은 실측 일정 안내의
    중복 도달**이기 때문이다.

    1. 멱등키 동일 — 같은 주문에서 같은 조건으로 다시 트리거된 자동 발송.
    2. 일정 서명 동일 — 성공 이력의 ``draft_schedule`` 이 현재 sd 의
       :func:`build_draft_schedule_signature` 와 같은 경우. 마법사 초안에서 등록 전에
       보낸 안내를 승계한 이력이 여기 걸린다(WIZ-SEND-01 D4'). 초안 이력의 키는 주문
       id 를 모르는 ``draft`` 네임스페이스라 1번으로는 절대 맞지 않는데, 안내 내용은
       같으므로 그대로 두면 등록 직후 첫 저장의 **자동** 발송이 고객에게 두 번째
       문자를 보낸다. 일정이 바뀌면 서명이 달라져 자동 재발송이 정상 동작한다.

    Args:
        order: 판정 대상 주문.
        dedupe_key: 이번 발송의 멱등키.
        manual: 사용자가 버튼으로 누른 발송이면 True. 이때는 2번 축을 쓰지 않는다 —
            수동 발송은 누른 만큼 나가는 것이 계약이고(수동 라우트는 매번 새 uuid 키를
            만들어 1번 축을 일부러 비껴간다), 여기서 서명으로 막으면 화면은 "발송됨"인데
            고객에게는 아무것도 안 가는 무음 실패가 된다.
    """
    hist = (order.structured_data or {}).get("alimtalk_measurement")
    if not isinstance(hist, dict):
        return False
    if hist.get("error") is not None or not hist.get("message_id"):
        return False
    if dedupe_key and hist.get("dedupe_key") == dedupe_key:
        return True
    if manual:
        return False
    signature = build_draft_schedule_signature(order.structured_data)
    return signature is not None and hist.get("draft_schedule") == signature


def _parse_history_time(value: object) -> datetime.datetime | None:
    """이력에 저장된 naive UTC ISO 문자열을 datetime 으로 되돌린다(불량이면 None)."""
    if not isinstance(value, str) or not value:
        return None
    try:
        return datetime.datetime.fromisoformat(value)
    except ValueError:
        return None


def build_draft_history_entry(
    *,
    dedupe_key: str | None,
    message_id: str | None,
    error: str | None,
    sent_by: int | None,
    sent_by_name: str | None,
    draft_schedule: str | None,
) -> dict[str, Any]:
    """초안 발송 이력 1건을 **주문 정본 이력 키 + ``draft_schedule``** 로 조립한다.

    제출 시 이 dict 를 새 주문 ``structured_data['alimtalk_measurement']`` 로 무변환
    복사하므로 정본 키(:func:`_record_history`)를 모두 담아야 한다(칩 렌더러가 sd 만
    읽어 그린다). 추가 키는 ``draft_schedule`` 하나뿐이며, 등록 후 자동 발송의
    :func:`_already_sent` 가 "같은 실측 일정 안내를 이미 보냈다"를 판정하는 근거다
    (WIZ-SEND-01 D4' — 주문 id 기반 멱등키 재작성을 대체한다).

    Args:
        dedupe_key: 이 발송의 멱등키.
        message_id: 벤더 메시지 id(실패면 None).
        error: 실패 사유 코드(성공이면 None).
        sent_by: 발송자 user id.
        sent_by_name: 발송 시점의 발송자 표시명(호출자가 조회해 넘긴다).
        draft_schedule: :func:`build_draft_schedule_signature` 로 만든 일정 서명
            (일정이 없으면 None).

    Returns:
        주문 정본 키를 모두 포함하고 ``draft_schedule`` 하나를 더 가진 이력 dict.
    """
    now = now_utc_naive()
    return {
        "draft_schedule": draft_schedule,
        "sent_at": now.isoformat() if error is None else None,
        "message_id": message_id,
        "dedupe_key": dedupe_key,
        "error": error,
        "sent_by": sent_by,
        "sent_by_name": sent_by_name,
        # 주문 경로와 같다 — 발송 직후엔 실제 채널(ATA/문자 대체발송)을 알 수 없다.
        "channel": None,
        "channel_checked_at": None,
    }
