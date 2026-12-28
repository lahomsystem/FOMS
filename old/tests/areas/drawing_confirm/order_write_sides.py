"""확정된 제품 취소와 도면 한 장 빼기의 옛 주소와 새 주소를 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 수정 요청 시험의 ``RevisionSides`` 를 그대로 쓴다. 가로챌 모듈만 바꾼다.
"""

from __future__ import annotations

import copy
from types import ModuleType
from typing import Any, Callable

from sqlalchemy import inspect

import foms.api.drawing.erp_orders_drawing_remove as old_remove
import foms.api.drawing.erp_orders_item_cancel as old_cancel
import foms.api.drawing.wizard as old_wizard
import foms.areas.drawing_base.service.confirm_partial as new_partial
import foms.areas.drawing_base.service.file_removed as new_removed
import foms.areas.drawing_base.service.notice_rows as notice_rows
import foms.areas.drawing_confirm.queries.order_records as new_records
import foms.areas.drawing_confirm.queries.remove as new_queries
import foms.areas.drawing_confirm.routes.item_cancel as new_cancel_routes
import foms.areas.drawing_confirm.routes.order_write as new_write
import foms.areas.drawing_confirm.routes.remove as new_remove_routes
import foms.areas.drawing_confirm.service.item_cancel as new_cancel
import foms.areas.drawing_confirm.service.remove as new_remove
import foms.areas.drawing_confirm.service.remove_one as new_one
import foms.areas.drawing_wizard.service.pending_delete as new_delete
import foms.services.channel_client as channel_client
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.notifications.drawing_file_removed as old_removed
import foms.services.notifications.production_change as production_change
import foms.services.notifications.push_sender as push_sender
import foms.services.notifications.realtime_notifications as realtime
import foms.services.orders.drawing_confirm_partial as old_partial
import foms.services.orders.drawing_remove_one as old_one
import foms.services.orders.revision as revision
import foms.services.production.item_cancel_stop as cancel_stop
import foms.services.production.part_steps_sync as steps_sync
from db import db_session
from models import Order
from tests.areas.drawing_confirm import revision_sides
from tests.areas.drawing_confirm.revision_sides import RevisionSides, order_with, row
from tests.areas.drawing_fix.both_sides import change_order
from tests.support.drawing_fix_transfer_seed import key

MODULES = (old_cancel, old_remove, old_one, old_removed, old_partial, old_wizard, new_cancel_routes, new_remove_routes,
           new_write, new_cancel, new_remove, new_one, new_queries, new_records, new_removed, new_partial, new_delete,
           notice_rows, production_change, push_sender, realtime, dashboard_cache, cancel_stop, steps_sync, revision)
CANCEL_VIEW = "api_order_item_cancel_after_confirm"
REMOVE_VIEW = "api_drawing_remove_one"

#: 지어낸 제품 번호. 서른여섯 글자가 아니면 번호로 쳐 주지 않는다.
FIRST, SECOND, THIRD = (f"00000000-0000-4000-8000-00000000000{n}" for n in range(3))

#: 저장한 뒤 바깥으로 나가는 일의 이름.
SENDS = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids", "badge",
         "emit_production_drawing_changed", "send_drawing_room_message", "send_group_message",
         "invalidate_order_dashboard_families")


class WriteSides(RevisionSides):
    """제품 취소와 도면 빼기의 옛 쪽과 새 쪽을 돌려 견준다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(revision_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        for module in (old_cancel, new_cancel):
            self._spy(module, "emit_production_drawing_changed")
            self._watch_finalize(module)
        for module in (old_remove, new_remove):
            self._spy(module, "send_drawing_room_message", go_on=True)
        self._spy(channel_client, "send_group_message")

    def _watch_finalize(self, module: ModuleType) -> None:
        """알림을 보내는 함수에 넘어간 알림을 번호로 적는다. 칸을 읽으면 DB 에 또 물으니 외워 둔 번호만 본다."""
        real = module.finalize_production_change_alert

        def spy(db: Any, notices: Any, *, created_new: bool) -> Any:
            """넘어온 알림의 번호를 적고 진짜 함수를 부른다."""
            self.trace.append(["finalize", [inspect(notice).identity for notice in notices], created_new])
            return real(db, notices, created_new=created_new)

        self.patch.setattr(module, "finalize_production_change_alert", spy)

    def cancel(self, who: int | None, order_id: int, uid: str, *bodies: Any, **send: Any) -> dict[str, Any]:
        """제품 취소를 본문마다 한 번씩 누른다. ``send`` 는 모든 요청에 함께 보낸다."""
        sends = [{"json": body, **send} for body in bodies] or [send]
        return self.views(getattr(old_cancel, CANCEL_VIEW), getattr(new_cancel_routes, CANCEL_VIEW), who, sends, order_id, uid)

    def remove(self, who: int | None, order_id: int, *bodies: Any, **send: Any) -> dict[str, Any]:
        """도면 빼기를 본문마다 한 번씩 누른다. ``send`` 는 모든 요청에 함께 보낸다."""
        sends = [{"json": body, **send} for body in bodies] or [send]
        return self.views(getattr(old_remove, REMOVE_VIEW), getattr(new_remove_routes, REMOVE_VIEW), who, sends, order_id)


def confirmed_order(stage: str = "PRODUCTION", *, extra: dict[str, Any] | None = None, **more: Any) -> int:
    """도면을 확정한 주문. 제품 셋과 도면 석 장이 차례대로 이어져 있다."""
    names = zip((FIRST, SECOND, THIRD), ("가짜붙박이장", "가짜화장대", "가짜서랍장"), strict=True)
    things = [{"uid": uid, "product_name": name} for uid, name in names]
    oid = order_with("CONFIRMED", sheets=3, stage=stage, extra={"items": things, **(extra or {})}, **more)
    if "drawing_wizard" not in (extra or {}):
        link_sheets(oid)
    return oid


def link_sheets(order_id: int) -> None:
    """마법사 시트를 차례대로 제품에 잇는다."""
    change_document(order_id, lambda sd: [sheet.update(product_index=n) for n, sheet in enumerate(sd["drawing_wizard"]["sheets"])])


def change_document(order_id: int, change: Callable[[dict[str, Any]], Any]) -> None:
    """주문 문서의 사본을 고쳐 저장한다."""
    document = copy.deepcopy(db_session.get(Order, order_id).structured_data)
    change(document)
    change_order(order_id, structured_data=document)


def status(seen: dict[str, Any], nth: int = -1) -> int:
    """``nth`` 번째 답의 상태 번호."""
    return seen["answer"][nth][0]


def untouched(seen: dict[str, Any], before: dict[str, Any], order_id: int) -> bool:
    """문서가 그대로고 이벤트 · 기록 · 알림 · 예약 · 발송이 하나도 없다."""
    tables, names = seen["tables"], [step if isinstance(step, str) else step[0] for step in seen["trace"]]
    return (row(seen, order_id) == before and not any(name in SENDS for name in names)
            and not any(tables[name] for name in ("order_events", "security_logs", "notifications", "domain_side_effect_outbox",
                                                  "order_mutation_receipts")))


__all__ = ["CANCEL_VIEW", "FIRST", "MODULES", "REMOVE_VIEW", "SECOND", "SENDS", "THIRD", "WriteSides", "change_document",
           "confirmed_order", "key", "link_sheets", "status", "untouched"]
