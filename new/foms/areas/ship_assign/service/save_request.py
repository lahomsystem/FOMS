"""출고 칸 저장 요청을 읽고, 주문을 열기 전에 걸러 낼 것을 거른다."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from foms.areas.ship_assign.service.item_workers import (
    BOTH_KEYS_MESSAGE,
    ITEM_WORKERS_KEY,
    MIXED_ITEM_MESSAGE,
    mixed_lists,
)
from foms.areas.ship_assign.service.separate_install import separate_map
from foms.areas.ship_assign.service.writer import normalize_item_workers_payload
from foms.services.auth.freelancer_lists import is_list_freelancer
from foms.services.erp_shipment_settings import load_erp_shipment_settings

__all__ = ["ITEM_LOAD_KEY", "SaveRefused", "SaveRequest", "check_payload", "take_main_row"]

#: 제품별 상차지 본문 열쇠(``{참조: 1|2|12}``).
ITEM_LOAD_KEY = "item_load"
_LOAD_SHAPE_MESSAGE = "상차지 값이 올바르지 않아요"
_LOAD_FREELANCER_MESSAGE = "프리랜서는 상차지를 바꿀 수 없어요"

# 본 시공자 줄(시공 뒤 AS 가 난 주문의 원래 시공일 줄)에서는 시공자만 고친다.
_MAIN_ROW_KEY = "main_row"
_MAIN_ROW_ONLY_WORKERS_MESSAGE = "본 시공자 줄에서는 시공자만 바꿀 수 있어요"
_MAIN_ROW_OTHER_KEYS = frozenset({"site_extra", "construction_time", ITEM_LOAD_KEY, "as_note", "as_seq"})


class SaveRefused(Exception):
    """저장을 거절한다. 주문을 고치는 가운데 던지면 쓰던 것까지 되감는다."""

    def __init__(self, message: str, code: str, status: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status = status


@dataclass(frozen=True)
class SaveRequest:
    """저장 한 번에 필요한 것."""

    order_id: int
    payload: dict[str, Any]
    #: 지금 시공자 칸이 아니라 본 시공자 칸을 고치는 저장인가.
    main_row: bool
    actor_id: Any
    actor_name: str
    #: 화면이 보고 있던 판 번호. None 이면 견주지 않는다.
    expected_version: int | None
    idempotency_key: str | None

    @property
    def worker_keys(self) -> set[str]:
        """보낸 시공자 칸 이름(주문 칸이나 품목 칸)."""
        return {"construction_workers", ITEM_WORKERS_KEY} & set(self.payload)


def check_payload(payload: Any, user: Any) -> None:
    """상차지를 고칠 수 있는 사람인지, 시공자 칸을 바르게 보냈는지 본다.

    Raises:
        SaveRefused: 프리랜서가 상차지를 보냄(403) · 품목 칸과 주문 칸을 같이 보냄(400) · 한 품목에 우리 시공자와 외주가 섞임(422).
    """
    if not isinstance(payload, dict):
        return
    # 화면이 단추를 숨겨도 서버가 막는다. 시공자 고르기 창과 같은 기준이다.
    if ITEM_LOAD_KEY in payload and is_list_freelancer(user):
        raise SaveRefused(_LOAD_FREELANCER_MESSAGE, "ITEM_LOAD_FREELANCER", 403)
    if ITEM_WORKERS_KEY not in payload:
        return
    if "construction_workers" in payload:
        raise SaveRefused(BOTH_KEYS_MESSAGE, "ITEM_WORKERS_WITH_ORDER_WORKERS", 400)
    # 이름판이 고를 때 이미 빼고 보내므로 여기는 안전장치다.
    requested = normalize_item_workers_payload(payload.get(ITEM_WORKERS_KEY))
    if mixed_lists(requested, separate_map(load_erp_shipment_settings())):
        raise SaveRefused(MIXED_ITEM_MESSAGE, "ITEM_WORKERS_MIXED")


def take_main_row(payload: Any) -> bool:
    """본 시공자 줄 표시를 본문에서 꺼내고, 남은 칸의 모양을 본다.

    Raises:
        SaveRefused: 본 시공자 줄에서 다른 칸도 보냄(400) · 상차지가 사전이 아님(400).
    """
    main_row = bool(isinstance(payload, dict) and payload.pop(_MAIN_ROW_KEY, False))
    if main_row and _MAIN_ROW_OTHER_KEYS & set(payload):
        raise SaveRefused(_MAIN_ROW_ONLY_WORKERS_MESSAGE, "MAIN_ROW_ONLY_WORKERS", 400)
    if ITEM_LOAD_KEY in payload and not isinstance(payload.get(ITEM_LOAD_KEY), dict):
        raise SaveRefused(_LOAD_SHAPE_MESSAGE, "ITEM_LOAD_INVALID", 400)
    return main_row
