"""주소를 좌표로 바꾸고, 두 곳 사이의 거리와 시간을 재는 문."""

from __future__ import annotations

from typing import TYPE_CHECKING

from foms.services.common import address_converter

if TYPE_CHECKING:
    from foms.services.common.address_converter import FOMSAddressConverter
else:
    def FOMSAddressConverter():
        """옛 자리에 있는 주소 변환기를 하나 만든다.

        부를 때마다 옛 자리에서 다시 찾으므로, 시험이 그 자리를 가짜로 바꾸면 카카오에 묻지 않는다.
        변환기 안의 함수 하나만 가짜로 바꿀 때는 이 문이 아니라 옛 클래스에 끼운다.
        """
        return address_converter.FOMSAddressConverter()

__all__ = ["ROUTE_FAILURE_NO_ROUTE", "FOMSAddressConverter", "geocode_order_address"]

#: 길 찾기 답의 ``failure_kind`` 가운데 두 곳을 잇는 길이 없다는 뜻. 다시 물어도 같다.
ROUTE_FAILURE_NO_ROUTE = address_converter.ROUTE_FAILURE_NO_ROUTE


def geocode_order_address(order_id: int) -> None:
    """주문 주소의 좌표를 그 자리에서 찾아 저장한다. 기다릴 필요가 없으면 ``foms.core.jobs`` 로 대기열에 맡긴다.

    끝나면 지금 쓰던 ``db_session`` 까지 닫는다. 고친 것이 있으면 먼저 저장하고, 읽어 둔 주문은 다시 읽어서 쓴다.
    """
    from foms.services.jobs import tasks  # noqa: PLC0415 — 불러오기만 해도 워커용 준비가 돌아서 쓸 때만 가져온다

    tasks.geocode_order_address(order_id)
