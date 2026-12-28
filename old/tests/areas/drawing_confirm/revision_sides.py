"""도면 수정 요청의 옛 주소와 새 주소를 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 도면 고치기 구역의 ``BothSides`` 가 한다. 여기서는 가로챌 모듈과 로그인만 바꾼다.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, Callable, Iterable

from flask import g, session

import foms.api.drawing.erp_orders_revision as old_routes
import foms.areas.drawing_base.service.gate_followups as new_followups
import foms.areas.drawing_confirm.queries.revision as new_queries
import foms.areas.drawing_confirm.routes.revision as new_routes
import foms.areas.drawing_confirm.service.revision as new_rules
import foms.areas.drawing_confirm.service.revision_cancel as new_cancel
import foms.areas.drawing_confirm.service.revision_edit_save as new_edit
import foms.areas.drawing_confirm.service.revision_notify as new_notify
import foms.areas.drawing_confirm.service.revision_request as new_request
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.notifications.production_change as production_change
import foms.services.notifications.push_sender as push_sender
import foms.services.notifications.realtime_notifications as realtime
import foms.services.orders.drawing_gate_followups as old_followups
from db import db_session
from models import Order, User
from tests.areas.drawing_fix import both_sides
from tests.support.drawing_fix_transfer_seed import make_order, make_user

MODULES = (old_routes, old_followups, new_routes, new_queries, new_rules, new_request, new_cancel, new_edit, new_notify,
           new_followups, production_change, push_sender, realtime, dashboard_cache)
CUSTOMER = "CLAUDE-TEST-고객"
VIEWS = {"request": "api_order_request_revision", "edit": "api_order_edit_revision_request",
         "cancel": "api_order_cancel_revision_request"}


class RevisionSides(both_sides.BothSides):
    """수정 요청의 옛 쪽과 새 쪽을 돌려 견준다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(both_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        self._spy(dashboard_cache, "invalidate_dashboard_families")

    def views(self, old: Callable[..., Any], new: Callable[..., Any], who: int | None, sends: Iterable[dict[str, Any]],
              *args: Any) -> dict[str, Any]:
        """로그인한 사람으로 두 view 를 부른다. ``answer`` 는 요청마다 ``[상태, 본문, 옮겨 갈 주소, 남은 로그인]``."""
        sends = list(sends)

        def run(view: Callable[..., Any]) -> list[Any]:
            """요청마다 사람을 다시 읽어 view 를 부른다."""
            out = []
            for send in sends:
                with self.app.test_request_context("/", method="POST", **send):
                    if who:
                        session["user_id"] = who
                        g.current_user = db_session.get(User, who)
                    answer = self.app.make_response(view(*args))
                    out.append([answer.status_code, answer.get_json(silent=True), answer.headers.get("Location"),
                                session.get("user_id")])
            return out

        return self.compare(lambda: run(old), lambda: run(new))

    def press(self, action: str, who: int | None, order_id: int, *bodies: Any, **send: Any) -> dict[str, Any]:
        """``action`` 단추를 본문마다 한 번씩 누른다."""
        name = VIEWS[action]
        sends = [{"json": body} for body in bodies] or [send]
        return self.views(getattr(old_routes, name), getattr(new_routes, name), who, sends, order_id)


def people() -> SimpleNamespace:
    """주문 담당 영업 · 다른 영업 · 도면팀 · 관리자 · 생산 책임자 · 보기만 하는 사람."""
    return SimpleNamespace(
        sales=make_user("홍길동", team="SALES"), other=make_user("김철수", team="SALES"),
        chief=make_user("김철수", team="PRODUCTION", role="MANAGER"), drawer=make_user("이영희", team="DRAWING"),
        admin=make_user("이영희", team=None, role="ADMIN"), viewer=make_user("김철수", team="SALES", role="VIEWER"))


def asked(by: int | None = None, **more: Any) -> dict[str, Any]:
    """이력에 남은 수정 요청 한 줄."""
    return {"action": "REQUEST_REVISION", "by_user_id": by, "by_user_name": "홍길동", "at": "2026-11-21 00:00:00",
            "note": "상판을 줄여 주세요", "files": [], "files_count": 0, "target_drawing_keys": None,
            "target_drawing_numbers": None, "target_drawing_key": None, "target_drawing_number": None, **more}


def order_with(drawing: str | None = "CONFIRMED", *, sheets: int = 2, stage: str = "PRODUCTION", requests: Iterable[Any] = (),
               extra: dict[str, Any] | None = None, **columns: Any) -> int:
    """도면 상태가 ``drawing`` 인 주문. ``requests`` 는 전달 이력 뒤에 붙인다."""
    parties = {"customer": {"name": CUSTOMER}, "manager": {"name": "홍길동"}}
    oid = make_order(sheets, stage=stage, extra={"parties": parties, "drawing_status": drawing, **(extra or {})})
    order = db_session.get(Order, oid)
    document = dict(order.structured_data)
    document["drawing_transfer_history"] = [*document["drawing_transfer_history"], *requests]
    both_sides.change_order(oid, structured_data=document, manager_name="홍길동", **columns)
    return oid


def row(seen: dict[str, Any], order_id: int) -> dict[str, Any]:
    """저장된 주문의 문서."""
    return next(line for line in seen["tables"]["orders"] if line["id"] == order_id)["structured_data"]


def steps(seen: dict[str, Any], *names: str) -> list[Any]:
    """그 이름으로 남은 자취만."""
    return [step for step in seen["trace"] if (step if isinstance(step, str) else step[0]) in names]
