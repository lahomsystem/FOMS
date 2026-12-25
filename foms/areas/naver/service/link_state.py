"""한 집을 가리키는 열쇠와, 연결 줄에 적어 둔 처리 상태를 읽고 쓰는 일."""

from __future__ import annotations

import copy
import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.axes import extract_delivery
from foms.areas.naver.service.claim_reasons import KST, STATE_KEY
from foms.areas.naver.service.order_fields import group_key, is_addon_detail
from foms.services.datetime_kst import format_datetime_kst
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")


class FulfillmentError(RuntimeError):
    """발주확인·발송처리 실패. 사유 문장을 그대로 사람에게 보여준다."""


def household_key(link: ExternalOrderLink) -> tuple[str, str, str]:
    """이 줄이 어느 집 것인지 가리는 열쇠. 화면이 집을 가르는 규칙과 같다.

    주문번호만 보면 나눠 보내는 주문에서 화면이 두 집으로 보인 것을 한 번에 네이버로 보내게 된다.

    Args:
        link: 연결 줄.

    Returns:
        같으면 같은 집인 값. 원본이 깨졌거나 비어 있으면 그 줄 혼자인 집으로 본다.
    """
    try:
        key = group_key(link.raw_snapshot or {})
    except (ValueError, TypeError, AttributeError, KeyError) as exc:
        logger.warning("[NAVER] 집 키 계산 실패(link %s): %s", link.id, exc)
        return ("__ungrouped__", str(link.id), "")
    if not any(part for part in key):
        # 열쇠가 통째로 비면 서로 다른 주문이 한 집으로 묶인다.
        return ("__ungrouped__", str(link.id), "")
    return key


def is_addon_link(link: ExternalOrderLink) -> bool:
    """이 줄이 추가구성상품인지.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        추가구성상품이면 True. 구분 값이 없는 옛 원본은 본품으로 본다.
    """
    return is_addon_detail(link.raw_snapshot or {})


def triage_of(link: ExternalOrderLink) -> dict[str, Any]:
    """연결 줄에 적어 둔 처리 상태. 없으면 빈 dict."""
    state = link.triage_state if isinstance(link.triage_state, dict) else {}
    value = state.get(STATE_KEY)
    return dict(value) if isinstance(value, dict) else {}


def write_link_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """처리 상태에 ``patch`` 를 더해 적는다. ``triage_state`` 의 다른 칸은 건드리지 않는다."""
    state = copy.deepcopy(link.triage_state) if isinstance(link.triage_state, dict) else {}
    current = dict(state.get(STATE_KEY) or {})
    current.update(patch)
    state[STATE_KEY] = current
    link.triage_state = state
    flag_modified(link, "triage_state")


def dispatch_timestamp(now: datetime) -> str:
    """네이버가 받는 발송일 모양(ISO8601, 밀리초와 시간대까지). 시간대가 없는 시각은 UTC 로 본다."""
    kst = now.replace(tzinfo=timezone.utc).astimezone(KST) if now.tzinfo is None else now.astimezone(KST)
    return kst.strftime("%Y-%m-%dT%H:%M:%S.") + f"{kst.microsecond // 1000:03d}" + kst.strftime("%z")[:3] + ":" + kst.strftime("%z")[3:]


def naver_dispatched_at(link: ExternalOrderLink) -> str:
    """네이버 원본에 적힌 발송 시각.

    판매자센터에서 직접 보낸 주문에는 우리 기록이 없다. 이 값을 함께 보아야 두 번 보내지 않는다.

    Args:
        link: 연결 줄(상품주문 1건).

    Returns:
        ``delivery.sendDate`` 글자 그대로. 없으면 빈 문자열.
    """
    return str(extract_delivery(link.raw_snapshot or {}).get("send_date") or "").strip()


def naver_dispatched_text(value: str) -> str:
    """발송 시각을 사람이 읽을 한국 시각으로 바꾼다.

    Args:
        value: ``delivery.sendDate`` 글자 그대로.

    Returns:
        ``YYYY-MM-DD HH:MM``. 읽지 못하면 받은 글 그대로다.
    """
    return format_datetime_kst(value, "%Y-%m-%d %H:%M") or value


#: ``triage_state`` 에서 취소 승인 상태를 적는 칸. 우리가 취소를 냈다는 ``fulfillment`` 의
#: ``canceled_at`` 과 뜻이 달라 따로 둔다.
CANCEL_STATE_KEY = "cancel"


def cancel_axis_state(link: ExternalOrderLink) -> dict[str, Any]:
    """``triage_state["cancel"]`` 을 준다. 없으면 빈 dict.

    Args:
        link: 연결 줄.

    Returns:
        적힌 값 그대로다. 베낀 것이 아니므로 읽기만 한다.
    """
    state = link.triage_state or {}
    value = state.get(CANCEL_STATE_KEY)
    return value if isinstance(value, dict) else {}


def write_cancel_axis_state(link: ExternalOrderLink, patch: dict[str, Any]) -> None:
    """``triage_state["cancel"]`` 에 ``patch`` 를 더해 적는다.

    Args:
        link: 연결 줄.
        patch: 더할 칸과 값.
    """
    state = copy.deepcopy(link.triage_state or {})
    bucket = state.get(CANCEL_STATE_KEY)
    if not isinstance(bucket, dict):
        bucket = {}
    bucket.update(patch)
    state[CANCEL_STATE_KEY] = bucket
    link.triage_state = state
    flag_modified(link, "triage_state")
