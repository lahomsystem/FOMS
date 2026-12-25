"""확정 도면 펜의 규칙."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.drawing_base.service.final_drawing_gate import final_drawing_progress
from foms.services.error_logging import log_handled_exception
from models import Order


class _Unauthorized(Exception):
    pass


def _saved_state(db: Any, order_id: int, new_key: str) -> tuple[str, Optional[dict[str, Any]]]:
    """예외 뒤 — 전달이 이미 커밋됐는지 DB 로 확인한다(새 key 가 지금 도면에 있으면 커밋된 것).

    Returns:
        ``("saved", 넘기기 진행)`` · ``("not_saved", None)`` · ``("unknown", None)``(확인도 실패 — 파일은 지우지 않고 남긴다).
    """
    if not new_key:
        return "not_saved", None
    try:
        order = db.get(Order, order_id, populate_existing=True)
        sd = order.structured_data if order is not None and isinstance(order.structured_data, dict) else {}
        rows = sd.get("drawing_current_files")
        found = any(isinstance(row, dict) and row.get("key") == new_key for row in (rows if isinstance(rows, list) else []))
        handover = final_drawing_progress(sd) if found else None
        db.rollback()
    except Exception:  # noqa: BLE001 — 확인도 못 하면 최종 도면일지 모르는 파일을 지우지 않는다
        db.rollback()
        log_handled_exception(f"final pen save order={order_id}: commit check failed")
        return "unknown", None
    return ("saved", handover) if found else ("not_saved", None)
