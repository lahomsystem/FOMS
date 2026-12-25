"""불량 보고에서 고를 수 있는 사유와, 다시 온 요청에 돌려줄 값."""

from __future__ import annotations

from typing import Any

from foms.areas.production_base.service import defect_write
from foms.services.erp_display import _ensure_dict
from models import Order

#: 고를 수 있는 불량 사유. 작업 시트의 단추와 하나씩 맞는다.
_PRODUCTION_DEFECT_REASONS = ("자재 불량", "가공 오류", "파손", "기타")


def _defect_replay_data(db: Any, order_id: int, key: str | None) -> dict[str, Any]:
    """같은 키로 다시 온 불량 보고에 처음과 같은 꼴로 답할 값을 지금 저장된 것에서 다시 읽는다.

    불량 표에 줄이 없는 옛 기록이면 ``defect_id`` 는 None 이고 ``latest`` 는 마지막 불량이다.
    """
    row = defect_write.find_by_request(db, key)
    order = db.get(Order, order_id)
    production = _ensure_dict(order.structured_data if order else None).get("production")
    defects = production.get("defects") if isinstance(production, dict) else None
    defects = defects if isinstance(defects, list) else []
    defect_id = row.id if row is not None else None
    latest = next((d for d in reversed(defects) if isinstance(d, dict) and defect_id and d.get("defect_id") == defect_id),
                  defects[-1] if defects else None)
    return {"defects": defects, "latest": latest, "total": len(defects), "defect_id": defect_id}
