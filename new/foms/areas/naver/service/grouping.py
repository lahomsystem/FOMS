"""한 번에 결제한 상품주문을 한 집으로 묶는 열쇠."""

from __future__ import annotations

from typing import Any

from sqlalchemy import String, cast, func, literal

from models import ExternalOrderLink


def group_key_expression() -> Any:
    """집을 묶는 열쇠를 SQL 식으로 준다.

    ``group_key`` 칸을 쓰고, 비었으면 주문번호(``external_order_no``)를 대신 쓴다. 주문번호로는 덜
    정확하게 묶이지만 화면은 그대로 볼 수 있다. 둘 다 없으면 ``link:<id>`` 로 그 줄만 한 집으로 센다.

    Returns:
        ``gk`` 라는 이름을 붙인 SQLAlchemy 식.
    """

    return func.coalesce(
        func.nullif(ExternalOrderLink.group_key, ""),
        func.nullif(ExternalOrderLink.external_order_no, ""),
        literal("link:") + cast(ExternalOrderLink.id, String),
    ).label("gk")


def resolve_group_key(link: Any) -> str:
    """연결 줄 하나의 집 열쇠를 준다. :func:`group_key_expression` 과 결과가 같아야 한다.

    ``.strip()`` 을 쓰면 안 된다. 열쇠의 세 값을 잇는 제어 문자(``order_fields.GROUP_KEY_SEP``)를
    파이썬은 공백으로 본다. 전화와 주소가 빈 집은 열쇠가 이 문자로 끝나서 ``.strip()`` 이 잘라 내지만,
    SQL 의 ``nullif`` 는 자르지 않는다. 그러면 같은 줄의 열쇠가 둘로 갈린다. 그래서 ``nullif`` 처럼
    빈 문자열만 값이 없는 것으로 본다.

    Args:
        link: ``ExternalOrderLink`` 줄.

    Returns:
        집 열쇠 문자열.
    """
    stored = getattr(link, "group_key", None) or ""
    if stored:
        return stored
    return (getattr(link, "external_order_no", None) or "") or f"link:{link.id}"
