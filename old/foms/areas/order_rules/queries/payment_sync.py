"""입금이 바뀌었는지 견줄 때 쓰는, 저장하기 전 주문 문서를 읽는다."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select

from models import Order


def load_committed_structured_data(session: Any, order_ids: list[int]) -> dict[int, Any]:
    """flush 전 committed ``structured_data`` 를 **배치 1회** SELECT 로 읽는다.

    ``session.connection()`` 의 Core 실행이라 autoflush 로 이 훅에 재진입하지 않고, 같은
    트랜잭션 커넥션을 쓰므로 커넥션 풀 추가 checkout 도 없다.

    Args:
        session: 현재 flush 중인 세션.
        order_ids: 조회 대상 주문 id 목록.

    Returns:
        ``{order_id: structured_data}``(행이 없으면 키 없음).
    """
    if not order_ids:
        return {}

    table = Order.__table__
    stmt = select(table.c.id, table.c.structured_data).where(table.c.id.in_(order_ids))
    rows = session.connection().execute(stmt).fetchall()
    return {int(row[0]): row[1] for row in rows}
