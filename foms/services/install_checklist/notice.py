"""시공 당일에 체크리스트가 바뀌면 그 도면을 맡은 기사님 휴대폰으로 알린다."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Any

from foms.services.install_checklist.crew import crew_named
from foms.services.install_checklist.schemas import NOTICE_TYPE
from foms.services.install_checklist.check import is_finished
from foms.core.clock import get_today_kst
from foms.core.notify import enqueue_push_for_notification, fan_out_new_notification
from foms.core.order_doc import read_doc
from foms.services.construction.my_drawings import other_people_drawing_views
from foms.services.construction_dashboard_display import _preview_item_from_file_entry
from foms.services.erp_shipment_settings import current_separate_map
from foms.services.orders.construction_dates import all_construction_dates
from foms.services.shipment.item_workers import day_item_names, row_names
from foms.services.shipment_dashboard_helpers import visible_items_for_dates
from models import Notification, Order, User

logger = logging.getLogger(__name__)

_TITLE = "시공 체크리스트"


def _drawings_with_news(sd: dict[str, Any], news: Sequence[str]) -> set[str]:
    """이미 전달해 기사님이 볼 수 있는 도면 가운데 체크리스트가 바뀐 것의 주소."""
    entries = [entry for entry in sd.get("drawing_current_files") or [] if isinstance(entry, dict)]
    items = [_preview_item_from_file_entry(entry) for entry in entries if entry.get("sheet_id") in news]
    return {item["view"] for item in items if item}


def _crew_to_tell(db: Any, order: Order, news: Sequence[str], day: str) -> list[User]:
    """오늘 그 집에 가고, 바뀐 도면을 맡은 기사님."""
    sd = read_doc(order.structured_data)
    if day not in all_construction_dates(sd) or is_finished(order):
        return []
    changed = _drawings_with_news(sd, news)
    if not changed:
        return []
    items = visible_items_for_dates(order, target_date=day)
    names = row_names(sd, day_item_names(sd, items, current_separate_map()))
    return [user for user in crew_named(db, names, order.id) if changed - other_people_drawing_views(order, user, day)]


def _customer(order: Order) -> str:
    customer = (read_doc(order.structured_data).get("parties") or {}).get("customer") or {}
    return str(customer.get("name") or order.customer_name or "").strip()


def tell_crew(db: Any, order: Order, news: Sequence[str], actor_user_id: Any) -> int:
    """도면을 저장하고 commit 한 뒤에 부른다. 저장 한 번에 기사님마다 하나만 보낸다.

    알리지 못해도 도면은 이미 저장됐으므로 던지지 않는다.

    Returns:
        만든 알림 수.
    """
    if not news:
        return 0
    try:
        crew = _crew_to_tell(db, order, news, get_today_kst().isoformat())
        text = f"{_customer(order)} · 확인할 내용이 바뀌었습니다. 눌러서 확인해 주세요"
        rows = [Notification(order_id=order.id, notification_type=NOTICE_TYPE, target_type="USER", target_user_id=user.id,
                             title=_TITLE, message=text, created_by_user_id=actor_user_id, is_read=False) for user in crew]
        db.add_all(rows)
        db.flush()
        for row in rows:
            fan_out_new_notification(db, row, actor_user_id=actor_user_id)
        db.commit()
        for row in rows:
            enqueue_push_for_notification(row.id, db=db)
        return len(rows)
    except Exception:  # noqa: BLE001 — 알림이 막혀도 이미 끝난 도면 저장은 성공으로 답해야 한다
        db.rollback()
        logger.warning("체크리스트 알림을 보내지 못했습니다(주문 %s)", order.id, exc_info=True)
        return 0
