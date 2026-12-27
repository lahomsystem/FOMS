"""도면 한 장이 옛 칸에만 있는 주문을 DB 에서 읽는다."""

from __future__ import annotations

from sqlalchemy.orm import Session, load_only

from models import Order


def legacy_orders(session: Session) -> list[Order]:
    """``blueprint_image_url`` 이 비어 있지 않은 주문, 곧 옮겨 적을 대상을 읽는다.

    **필요한 칸만 SELECT 한다**(``load_only``). alembic 리비전 ``blueprint_00`` 의 upgrade 와
    downgrade 가 이 함수를 부르는데, 모든 칸을 SELECT 하면 그 리비전보다 **나중에 생긴 칸**까지 SQL 에
    들어가 "column does not exist" 로 마이그레이션을 오르내리지 못한다. 마이그레이션이 앱 코드를 다시
    쓰는 동안에는 이 쿼리가 그때의 표 모양에만 기대야 한다.
    """
    return (
        session.query(Order)
        .options(load_only(Order.id, Order.blueprint_image_url, Order.structured_data))
        .filter(Order.blueprint_image_url.isnot(None), Order.blueprint_image_url != "")
        .all()
    )
