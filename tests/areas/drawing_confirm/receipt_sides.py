"""고객컨펌 완료의 옛 주소와 새 주소를 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 수정 요청 시험의 ``RevisionSides`` 를 그대로 쓴다. 가로챌 모듈만 바꾼다.
"""

from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import Any

import foms.api.drawing.erp_orders_draftsman as old_routes
import foms.areas.drawing_base.service.notice_rows as notice_rows
import foms.areas.drawing_base.service.receipt_authz as new_authz
import foms.areas.drawing_confirm.queries.receipt as new_queries
import foms.areas.drawing_confirm.routes.receipt as new_routes
import foms.areas.drawing_confirm.service.customer_confirmed as new_alert
import foms.areas.drawing_confirm.service.receipt as new_receipt
import foms.areas.drawing_confirm.service.receipt_command as new_command
import foms.areas.drawing_confirm.service.receipt_document as new_document
import foms.areas.drawing_confirm.service.revision as new_rules
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.drawing.receipt_authz as old_authz
import foms.services.notifications.drawing_customer_confirmed as old_alert
import foms.services.notifications.push_sender as push_sender
import foms.services.notifications.realtime_notifications as realtime
import foms.services.orders.drawing_receipt_command as old_command
import foms.services.orders.order_transition_service as transition
import foms.services.orders.revision as revision
import foms.services.partners.notify as partner_notify
from db import db_session
from models import PartnerOrg, User
from tests.areas.drawing_confirm import revision_sides
from tests.areas.drawing_confirm.revision_sides import RevisionSides, order_with
from tests.areas.drawing_fix.both_sides import NOW

MODULES = (old_routes, old_command, old_alert, old_authz, new_routes, new_receipt, new_command, new_document, new_alert,
           new_authz, new_rules, new_queries, notice_rows, partner_notify, push_sender, realtime, dashboard_cache, transition,
           revision)
VIEW = "api_order_confirm_drawing_receipt"

#: 지어낸 제품 번호. 서른여섯 글자가 아니면 번호로 쳐 주지 않는다.
FIRST, SECOND = (f"00000000-0000-4000-8000-00000000000{n}" for n in range(2))

#: 확정 시각을 적는 두 모듈에 넣는 시계. ``now_utc_naive`` 와 다른 시각이라 둘을 바꿔 쓰면 드러난다.
LOCAL_CLOCK = SimpleNamespace(now=lambda: datetime(2026, 11, 28, 12, 0, 0, 654321))


class ReceiptSides(RevisionSides):
    """고객컨펌 완료의 옛 쪽과 새 쪽을 돌려 견준다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(revision_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        for module in (old_command, new_document):
            monkeypatch.setattr(module, "datetime", LOCAL_CLOCK)

    def confirm(self, who: int | None, order_id: int, *bodies: Any, **send: Any) -> dict[str, Any]:
        """고객컨펌 완료를 본문마다 한 번씩 누른다. ``send`` 는 모든 요청에 함께 보낸다."""
        sends = [{"json": body, **send} for body in bodies] or [send]
        return self.views(getattr(old_routes, VIEW), getattr(new_routes, VIEW), who, sends, order_id)


def sent_order(stage: str = "DRAWING", drawing: str | None = "TRANSFERRED", **more: Any) -> int:
    """도면팀이 보낸 도면을 확인할 차례인 주문."""
    return order_with(drawing, stage=stage, **more)


def items(*uids: str | None) -> list[dict[str, Any]]:
    """번호가 ``uids`` 인 제품들. ``None`` 은 번호가 아직 없는 제품이다."""
    return [{"product_name": f"가짜장{n}", **({"uid": uid} if uid else {})} for n, uid in enumerate(uids)]


def partner() -> tuple[int, int]:
    """가짜 협력사와 그 직원. 두 번호를 차례로 준다."""
    org = PartnerOrg(name="CLAUDE-TEST-협력사")
    db_session.add(org)
    db_session.flush()
    mate = User(username="claude_test_partner", password="x", role="PARTNER", name="이영희", is_active=True,
                partner_org_id=org.id)
    db_session.add(mate)
    db_session.commit()
    return org.id, mate.id


def names(seen: dict[str, Any]) -> list[str]:
    """한 일의 이름만 차례대로."""
    return [step if isinstance(step, str) else step[0] for step in seen["trace"]]


def order_row(seen: dict[str, Any], order_id: int) -> dict[str, Any]:
    """저장된 주문 줄."""
    return next(line for line in seen["tables"]["orders"] if line["id"] == order_id)


__all__ = ["FIRST", "LOCAL_CLOCK", "MODULES", "NOW", "ReceiptSides", "SECOND", "items", "names", "order_row", "partner", "sent_order"]
