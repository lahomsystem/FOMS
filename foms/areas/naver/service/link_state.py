"""한 집을 가리키는 열쇠와, 연결 줄에 적어 둔 처리 상태를 읽고 쓰는 일."""

from __future__ import annotations

import logging

import copy
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.axes import extract_delivery
from foms.areas.naver.service.claim_reasons import KST, STATE_KEY
from foms.areas.naver.service.order_fields import group_key, is_addon_detail
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink

logger = logging.getLogger(__name__)


class FulfillmentError(RuntimeError):
    """발주확인·발송처리 실패. 사유 문장을 그대로 사람에게 보여준다."""


def household_key(link: ExternalOrderLink) -> tuple[str, str, str]:
    """이 링크가 속한 '집' 키 — 화면이 집을 가르는 것과 **같은 규칙**.

    화면 큐(:func:`foms.web.admin.naver_ingest._group_queue`)는
    :func:`mapping.group_key` ``(주문번호, 수취인 전화, 주소)`` 로 집을 가른다.
    여기서 주문번호만 보면 **분할배송**(같은 주문번호·다른 주소)에서 화면이 두 줄로
    보여준 것을 워커가 한 번에 처리한다 — A집만 골랐는데 B집까지 네이버로 나가고,
    그 호출은 되돌릴 수 없다.

    Args:
        link: ``ExternalOrderLink`` 행.

    Returns:
        같은 값이면 같은 집. 원본이 깨져 키를 못 만들면 그 링크 혼자인 집으로 본다
        (화면과 같은 폴백 — 큐에서 조용히 사라지는 것보다 낫다).
    """

    try:
        key = group_key(link.raw_snapshot or {})
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 집 키 계산 실패(link %s): %s", link.id, exc)
        return ("__ungrouped__", str(link.id), "")
    if not any(part for part in key):
        # 원본이 비어 키가 통째로 빈 경우(예외는 안 난다) — 서로 다른 주문이 같은 키로
        # 붙어 한 집처럼 읽힌다. 그럴 땐 링크 단독으로 센다.
        return ("__ungrouped__", str(link.id), "")
    return key


def _is_addon_link(link: ExternalOrderLink) -> bool:
    """이 링크가 **추가구성상품**인가 (NVCLAIM-ORDER-01, 2026-09-02).

    판정은 읽기 쪽과 **한 벌**이다(:func:`mapping.is_addon_detail`) — ``productClass`` 가
    ``추가구성상품`` 인가만 본다. ``productClass`` 의 **전체 범례는 미공개**라(커머스API
    Discussion #2588) 본품 값 화이트리스트를 만들지 않는다. 부정 판정만 안전하다.

    Args:
        link: 수집 링크(상품주문 1건).

    Returns:
        추가구성상품이면 True. 값이 없는 옛 원본은 **본품**으로 본다(모르면 뒤로 보낸다 =
        클레임에서는 나중에, 발송에서는 먼저 — 둘 다 현행 순서와 같은 안전측).
    """

    return is_addon_detail(link.raw_snapshot or {})


def _state(link: ExternalOrderLink) -> dict[str, Any]:
    """링크의 fulfillment 상태(없으면 빈 dict)."""
    state = link.triage_state if isinstance(link.triage_state, dict) else {}
    value = state.get(STATE_KEY)
    return dict(value) if isinstance(value, dict) else {}


def _write_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """fulfillment 상태를 병합 저장한다(다른 축은 건드리지 않는다)."""
    state = copy.deepcopy(link.triage_state) if isinstance(link.triage_state, dict) else {}
    current = dict(state.get(STATE_KEY) or {})
    current.update(patch)
    state[STATE_KEY] = current
    link.triage_state = state
    flag_modified(link, "triage_state")


def _dispatch_timestamp(now: datetime) -> str:
    """네이버가 요구하는 발송일 형식(ISO8601 밀리초 + 타임존)."""
    kst = now.replace(tzinfo=timezone.utc).astimezone(KST) if now.tzinfo is None else now.astimezone(KST)
    return kst.strftime("%Y-%m-%dT%H:%M:%S.") + f"{kst.microsecond // 1000:03d}" + kst.strftime("%z")[:3] + ":" + kst.strftime("%z")[3:]


def _naver_dispatched_at(link: ExternalOrderLink) -> str:
    """네이버 **원본이 말하는** 발송 시각 — 없으면 빈 문자열(2026-08-26 T5).

    멱등의 두 번째 신호다. 우리 표식(``dispatched_at``)은 **우리가 눌러서 나간 발송**만
    안다 — 판매자센터에서 사람이 직접 발송처리한 집은 우리 쪽에 아무 흔적이 없어서,
    지금까지 그 집에 두 번째 호출이 그대로 나갔다. 되돌릴 수 없는 호출이라
    "네이버가 400 으로 막아 주겠지"에 기대지 않는다(이 모듈 첫머리의 규율).

    Args:
        link: 판정할 링크(상품주문 1건).

    Returns:
        ``delivery.sendDate`` 원문(공백 제거). 원본에 배송 블록이 없거나 발송 전이면
        빈 문자열 — **없는 값을 지어내지 않는다**.
    """

    return str(extract_delivery(link.raw_snapshot or {}).get("send_date") or "").strip()


def _naver_dispatched_text(value: str) -> str:
    """발송 시각 하나를 사람이 읽는 KST 문자열로 편다(못 읽으면 원문 그대로).

    이 문장은 실패 띠·폴링 응답을 타고 **사람 눈앞에 그대로** 간다. 시각이 없으면
    "이미 있습니다"만 남아 판매자센터에서 어느 건을 봐야 할지 모른다.

    Args:
        value: ``delivery.sendDate`` 원문(오프셋이 붙어 온다).

    Returns:
        ``YYYY-MM-DD HH:MM`` 문자열. 못 읽으면 **원문 그대로** — 못 읽었다고 지우면
        문장이 "발송 기록이 없다"고 거짓말한다.
    """

    return format_datetime_kst(value, "%Y-%m-%d %H:%M") or value


#: ``triage_state`` 안 **취소 축** 키. ``fulfillment`` 축의 ``canceled_at``("우리가 취소를
#: 냈다")과 의미가 다른 값이라 같은 칸에 섞지 않는다. 반품 축(``return``)과 대칭이다.
CANCEL_STATE_KEY = "cancel"


def _cancel_axis_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state['cancel']`` 을 준다(없으면 빈 dict) — T9 자기표식.

    Args:
        link: 읽을 링크.

    Returns:
        취소 축 상태 dict(읽기용 참조).
    """
    state = link.triage_state or {}
    value = state.get(CANCEL_STATE_KEY)
    return value if isinstance(value, dict) else {}


def _write_cancel_axis_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state['cancel']`` 에 patch 를 병합한다 (JSONB 수정 규약).

    Args:
        link: 쓸 링크.
        patch: 병합할 키/값.
    """
    state = copy.deepcopy(link.triage_state or {})
    bucket = state.get(CANCEL_STATE_KEY)
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state[CANCEL_STATE_KEY] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")
