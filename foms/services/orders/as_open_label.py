"""열린 AS 를 기사님 폰 카드 · 현장 상세 띠에 적을 글(사장님 2026-12-21 "as접수인데 따로 표기해줘야지")."""
from __future__ import annotations

from typing import Any

from foms.services.orders.as_cycle_service import AS_IN_PROGRESS, AS_RECEIVED, current_cycle, cycle_status

#: 열린 AS 상태 → 띠 글. 끝났거나 없으면 빈 글.
AS_OPEN_LABEL = {AS_RECEIVED: "AS 접수", AS_IN_PROGRESS: "AS 처리 중"}


def open_as_label(sd: dict[str, Any] | None) -> str:
    """지금 열린 AS 건의 띠 글(``AS 접수`` · ``AS 처리 중``), 없으면 ``""``."""
    return AS_OPEN_LABEL.get(cycle_status(current_cycle(sd or {})), "")
