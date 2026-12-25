"""지방 · 자가실측 주문판에 올린 주문을 칸마다 나누고 줄을 세운다."""

from __future__ import annotations

import datetime
import logging
from collections.abc import Iterable
from typing import Any

from sqlalchemy.orm import Session

from foms.services.common.address_region import address_region
from foms.services.orders import regional_auto_share
from foms.services.orders.state_axes import read_main_stage
from models import Order, User

logger = logging.getLogger(__name__)

#: 날짜가 빈 주문을 맨 뒤로 보내는 값.
_NO_DATE = "9999-12-31"

# 지방 대시보드 "상차 예정 알림" 지역(시/도) 정렬용 상수.
# export JS(static/js/measurement/regional-shipping-export.js)의
# REGION_ORDER/REGION_CANON을 그대로 포팅 — 화면 대시보드와 이미지 저장이
# 같은 순서를 내도록 한 기준으로 통일한다. 순서가 어긋나면 두 출력이 갈리므로
# export JS 상수를 정본으로 삼아 동일하게 유지해야 한다.
_REGIONAL_REGION_ORDER = [
    "서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
    "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남", "제주",
]


def _regional_region_index(address: str | None) -> int:
    """주소 첫 공백토큰 → 시/도(canonical) → 정렬 인덱스. 미인식·빈주소는 999.

    export JS regionOf+regionIndex와 동일 규칙(양쪽 정렬 순서 일치 필수).

    :param address: 주문 주소 문자열(None 가능).
    :returns: REGION_ORDER 인덱스(0~16), 미인식/빈값은 999.
    """
    canon = address_region(address)
    if canon is None:
        return 999
    return _REGIONAL_REGION_ORDER.index(canon)


def _drawing_workbench_ids(orders) -> set[int]:
    """도면 작업실 바로가기를 붙일 주문 id — 도면 단계 ERP 주문만.

    작업실 상세는 ERP 주문만 연다(그 외는 작업실 목록으로 리다이렉트).
    """
    return {
        o.id
        for o in orders
        if getattr(o, "is_erp_order", False) and read_main_stage(o) == "DRAWING"
    }


def regional_sections(orders: Iterable[Order], today: datetime.date) -> dict[str, list[Order]]:
    """지방 주문을 진행 중 · 설치 예정 · 완료 · AS · 상차 예정 알림으로 나눈다.

    AS 를 끝낸 주문은 AS 화면이 맡으니 여기서는 뺀다. 상태를 고치지 않고 보여 줄 칸만 정한다.
    상태 기록은 사람이 상차일을 바꿀 때 화면이 따로 보낸다.
    """
    all_orders = list(orders)
    as_orders = [o for o in all_orders if o.status == "AS_RECEIVED"]
    actives = [o for o in all_orders if o.status not in ("COMPLETED", "AS_RECEIVED", "AS_COMPLETED")]
    placed = [(order, _active_section(order, today)) for order in actives]
    # 다시 상차할 AS 주문은 AS 칸에도 남기고 상차 예정 알림에도 올린다.
    reshipping = [o for o in as_orders if (day := _shipping_day(o)) is not None and day >= today]
    return {
        "pending_orders": [order for order, section in placed if section == "pending"],
        "scheduled_orders": sorted(
            (order for order, section in placed if section == "scheduled"), key=_install_order
        ),
        "completed_orders": [o for o in all_orders if o.status == "COMPLETED"],
        "as_orders": as_orders,
        "shipping_alerts": sorted(
            [*(order for order, section in placed if section == "shipping"), *reshipping], key=_shipping_order
        ),
    }


def self_measurement_sections(orders: Iterable[Order]) -> dict[str, list[Order]]:
    """자가실측 주문을 진행 중 · 설치 예정 · AS · 완료로 나눈다.

    CS 단계 주문은 설치 예정에 둔다. 완료 버튼이 그 칸에만 있어서 진행 중에 두면 끝낼 길이 없다.
    """
    sections: dict[str, list[Order]] = {
        "pending_orders": [], "scheduled_orders": [], "as_orders": [], "completed_orders": [],
    }
    for order in orders:
        if order.status == "AS_RECEIVED":
            name = "as_orders"
        elif order.status in ("COMPLETED", "AS_COMPLETED"):
            name = "completed_orders"
        elif order.status == "SCHEDULED" or read_main_stage(order) == "CS":
            name = "scheduled_orders"
        else:
            name = "pending_orders"
        sections[name].append(order)
    return sections


def share_status_of(db: Session, sections: dict[str, list[Order]], user: User | None) -> dict[int, Any]:
    """도면 · 계약서를 보냈는지 주문마다 준다. 계산하지 못하면 빈 표를 주고 주문판은 그대로 연다."""
    shown = (*sections["pending_orders"], *sections["shipping_alerts"], *sections["scheduled_orders"])
    try:
        # 보냄 표시를 그리는 칸의 주문만 넘긴다. 완료 주문의 기록은 읽지 않는다.
        share_orders = list({o.id: o for o in shown}.values())
        return regional_auto_share.build_share_status(db, share_orders, user) or {}
    except Exception:  # noqa: BLE001 — 표시 하나 때문에 주문판이 안 열리면 안 된다.
        logger.warning("지방 대시보드 보냄 표시 계산 실패", exc_info=True)
        return {}


def _active_section(order: Order, today: datetime.date) -> str:
    """진행 중인 지방 주문이 갈 칸. 상차일이 지난 주문은 설치 예정으로 본다."""
    if order.status == "SCHEDULED":
        return "scheduled"
    day = None if order.status == "ON_HOLD" else _shipping_day(order)
    if day is None:
        return "pending"
    if day < today:
        return "scheduled"
    return "shipping" if getattr(order, "measurement_completed", False) else "pending"


def _shipping_day(order: Order) -> datetime.date | None:
    """상차 예정일. 비었거나 날짜로 읽지 못하면 None 이다."""
    raw = (order.shipping_scheduled_date or "").strip()
    try:
        return datetime.datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        return None


def _shipping_order(order: Order) -> tuple[str, int, str, str]:
    """상차 예정 알림의 차례: 상차일 → 지역 → 설치일 → 주소. 이미지로 저장할 때의 차례와 같다."""
    return (
        order.shipping_scheduled_date or "",
        _regional_region_index(order.address),
        (order.scheduled_date or "").strip() or _NO_DATE,
        order.address or "",
    )


def _install_order(order: Order) -> tuple[str, str]:
    """설치 예정의 차례: 설치일 → 상차일."""
    return (
        (order.scheduled_date or "").strip() or _NO_DATE,
        (order.shipping_scheduled_date or "").strip() or _NO_DATE,
    )
