"""출고 표의 줄마다 분할시공 표시를 붙인다."""

from __future__ import annotations

from typing import Any, Iterable

from foms.services.orders.schedule_row_kind import ROW_DAY_ATTR, row_is_as
from foms.services.split_install.view import split_install


def attach_row_split(rows: Iterable[Any]) -> None:
    """줄에 ``shipment_split`` 을 단다. 줄이 그날 줄이면 그날의 차수이고, AS 로 가는 줄은 ``None`` 이다. 줄 종류를 정한 뒤에 부른다."""
    for row in rows:
        row.shipment_split = None if row_is_as(row) else split_install(row, getattr(row, ROW_DAY_ATTR, None))
