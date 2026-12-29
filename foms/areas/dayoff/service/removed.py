"""출고 담당이 설정에서 뺀 휴무는 기사님 신청도 같이 취소한다."""

from __future__ import annotations

import datetime
import importlib
import logging
from typing import Any, Optional

from foms.areas.dayoff.queries.requests import locked_requests
from foms.areas.dayoff.service.requests import APPROVED, cancel_days
from foms.areas.ship_assign.service.item_workers import norm_name
from foms.core.clock import get_today_kst
from foms.core.settings import locked_setting
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY

logger = logging.getLogger(__name__)

#: 알림 모듈 — 알림을 보낼 때 이름으로 불러, 부르지 못해도 저장은 그대로 남긴다.
_NOTICES_MODULE = "foms.services.notifications.installer_notices"


def cancel_removed_days(db: Any, *, actor_user_id: Optional[int], today: Optional[datetime.date] = None) -> list[Any]:
    """받은 신청에서, 출고 설정 휴무일에 없는 날(오늘부터)을 취소한다. 커밋은 부르는 쪽이 한다.

    출고 설정을 저장한 바로 뒤, 같은 저장 안에서 부른다. 시공자 목록에 없는 이름은 이름을 고치는 중일 수 있어 그대로 둔다.

    Returns:
        취소한 날이 든 신청들. 커밋한 뒤 :func:`tell_removed` 에 넘긴다.
    """
    first = (today or get_today_kst()).isoformat()
    # 요청마다 간직한 설정은 저장하기 전 값일 수 있어 방금 저장한 줄에서 읽는다.
    saved = locked_setting(db, ERP_SHIPMENT_SETTINGS_KEY).value or {}
    off_dates = {norm_name(w.get("name")): set(w.get("off_dates") or [])
                 for w in saved.get("construction_workers") or [] if isinstance(w, dict)}
    canceled = []
    for req in locked_requests(db, APPROVED):
        kept = off_dates.get(norm_name(req.worker_name))
        gone = [str(d) for d in req.dates or [] if str(d) >= first and str(d) not in kept] if kept is not None else []
        if gone:
            canceled.append(cancel_days(db, req, gone, actor_user_id))
    return canceled


def tell_removed(db: Any, canceled: list[Any], *, actor_user_id: Optional[int]) -> None:
    """출고에서 휴무를 뺐다고 그 기사님에게 알린다(커밋 뒤). 실패해도 저장은 그대로 둔다."""
    try:
        for req in canceled:
            importlib.import_module(_NOTICES_MODULE).notify_dayoff_decided(db, req, actor_user_id=actor_user_id)
    except Exception:
        logger.exception("[INSTALLER_DAYOFF] notify removed failed")


__all__ = ["cancel_removed_days", "tell_removed"]
