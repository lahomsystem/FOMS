"""전달 취소 · 담당 지정 · 수정 반영 확인 · 주문 바뀜 확인의 옛 주소와 새 주소를 견주는 준비물.

DB 를 떠 두고 되돌리며 견주는 일은 수정 요청 시험의 ``RevisionSides`` 를 그대로 쓴다. 가로챌 모듈만 바꾼다.
"""

from __future__ import annotations

import copy
import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any, Callable, Iterable

import foms.api.drawing.erp_orders_draftsman as old_draftsman
import foms.api.drawing.erp_orders_drawing as old_drawing
import foms.api.drawing.erp_orders_revision as old_revision
import foms.areas.drawing_base.service.gate_followups as new_followups
import foms.areas.drawing_base.service.order_change_alert as new_alert
import foms.areas.drawing_handoff.queries.cancel_transfer as new_cancel_rows
import foms.areas.drawing_handoff.queries.draftsman as new_draftsman_rows
import foms.areas.drawing_handoff.queries.revision_check as new_check_rows
import foms.areas.drawing_handoff.routes.cancel_transfer as new_cancel
import foms.areas.drawing_handoff.routes.draftsman as new_draftsman
import foms.areas.drawing_handoff.routes.revision_check as new_check
import foms.areas.drawing_handoff.service.assignee_write as new_assignee
import foms.areas.drawing_handoff.service.cancel_transfer as new_cancel_rules
import foms.areas.drawing_handoff.service.cancel_transfer_save as new_cancel_save
import foms.areas.drawing_handoff.service.draftsman as new_draftsman_rules
import foms.areas.drawing_handoff.service.revision_check as new_check_rules
import foms.services.channel_client as channel_client
import foms.services.common.dashboard_cache as dashboard_cache
import foms.services.notifications.drawing_order_change as old_alert
import foms.services.notifications.push_sender as push_sender
import foms.services.notifications.realtime_notifications as realtime
import foms.services.notifications.recipients as recipients
import foms.services.orders.drawing_assignee_write as old_assignee
import foms.services.orders.drawing_gate_followups as old_followups
import foms.services.orders.revision as revision
import foms.services.production.part_steps_sync as steps_sync
from db import db_session
from models import Order, OrderAttachment
from tests.areas.drawing_confirm import revision_sides
from tests.areas.drawing_confirm.revision_sides import RevisionSides, order_with, row, steps
from tests.areas.drawing_fix.both_sides import NOW, Call, change_order
from tests.support.drawing_fix_transfer_seed import key

MODULES = (old_drawing, old_draftsman, old_revision, old_assignee, old_alert, old_followups, new_cancel, new_cancel_rules,
           new_cancel_save, new_cancel_rows, new_draftsman, new_draftsman_rules, new_draftsman_rows, new_assignee, new_check,
           new_check_rules, new_check_rows, new_alert, new_followups, push_sender, realtime, recipients, dashboard_cache,
           channel_client, steps_sync, revision)
VIEWS = {
    "cancel": (old_drawing, new_cancel, "api_order_cancel_transfer"),
    "assign": (old_draftsman, new_draftsman, "api_order_assign_draftsman"),
    "batch": (old_draftsman, new_draftsman, "api_orders_batch_assign_draftsman"),
    "check": (old_revision, new_check, "api_order_request_revision_check"),
    "ack": (old_revision, new_check, "api_ack_drawing_order_change"),
}

#: 새 코드만 남기는 기록. 옛 코드는 같은 자리에서 까닭을 남기지 않고 넘어갔다.
ONLY_NEW_LOGS = ("마지막 전달 실행자 번호를 못 읽음", "도면 담당 일괄 지정에서 한 건이 막힘", "도면 담당 지정 실패")

#: 저장한 뒤 바깥으로 나가는 일의 이름.
SENDS = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids", "badge",
         "emit_production_drawing_changed", "send_group_message")

#: 담당을 적은 때에 넣는 시계. ``now_utc_naive`` 와 다른 시각이라 둘을 바꿔 쓰면 드러난다.
LOCAL_CLOCK = SimpleNamespace(now=lambda: datetime(2026, 11, 28, 12, 0, 0, 654321))


class HandoffSides(RevisionSides):
    """옛 쪽과 새 쪽을 돌려 견준다. ``new_logs`` 에는 마지막으로 견줄 때 새 쪽만 남긴 기록이 담긴다."""

    def __init__(self, app: Any, monkeypatch: Any) -> None:
        monkeypatch.setattr(revision_sides, "MODULES", MODULES)
        super().__init__(app, monkeypatch)
        self.new_logs: list[str] = []
        for module in (old_assignee, new_assignee):
            monkeypatch.setattr(module, "datetime", LOCAL_CLOCK)
        monkeypatch.setattr(steps_sync, "datetime", SimpleNamespace(
            datetime=SimpleNamespace(now=lambda tz: NOW.replace(tzinfo=tz), min=datetime.min), timezone=steps_sync.datetime.timezone))
        for module in (old_drawing, new_cancel_save):
            self._spy(module, "emit_production_drawing_changed")
        for module in (old_drawing, new_cancel_rows):
            self._watch_reserved(module)
        for module in (push_sender, new_cancel_save):
            monkeypatch.setattr(module, "enqueue_push_for_notification", self._push)
        for module in (old_followups, new_followups):
            self._spy(module, "invalidate_dashboard_families")
        self._spy(channel_client, "send_group_message")

    def _push(self, notice_id: int, *, db: Any = None) -> None:
        """폰 알림을 맡긴 것을 적는다. 지금 세션을 함께 넘겼는지도 본다."""
        self.trace.append(["enqueue_push_for_notification", notice_id, db is not None])

    def _watch_reserved(self, module: Any) -> None:
        """파일 지우기를 예약한 때를 적는다. 표를 견줄 때는 때를 가리므로 여기서 본다."""
        real = module.enqueue_side_effect

        def spy(db: Any, **kwargs: Any) -> Any:
            """때는 글자로 바꿔 적고 진짜 함수를 부른다."""
            self.trace.append(["reserve", {k: v.isoformat() if isinstance(v, datetime) else v for k, v in kwargs.items()}])
            return real(db, **kwargs)

        self.patch.setattr(module, "enqueue_side_effect", spy)

    def _observe(self, call: Call, first_uuid: int) -> dict[str, Any]:
        """한쪽을 돌리고, 새 코드만 남기는 기록은 따로 담는다."""
        seen = super()._observe(call, first_uuid)
        ours = [step for step in map(json.loads, seen["trace"]) if step[0] == "log" and step[2] in ONLY_NEW_LOGS]
        seen["trace"] = [step for step in seen["trace"] if json.loads(step) not in ours]
        self.new_logs = [step[2] for step in ours]
        return seen

    def press(self, action: str, who: int | None, order_id: int | None, *bodies: Any, **send: Any) -> dict[str, Any]:
        """``action`` 단추를 본문마다 한 번씩 누른다. ``send`` 는 모든 요청에 함께 보낸다."""
        old, new, name = VIEWS[action]
        sends = [{"json": body, **send} for body in bodies] or [send]
        args = () if action == "batch" else (order_id,)
        return self.views(getattr(old, name), getattr(new, name), who, sends, *args)

    def rules(self, name: str, old: Any, new: Any, *args: Callable[[], Any]) -> dict[str, Any]:
        """화면을 거치지 않고 두 함수를 바로 부른다. ``args`` 는 부를 때마다 값을 새로 만드는 함수다."""
        def run(module: Any) -> Any:
            """한쪽을 부르고 저장한다."""
            with self.app.test_request_context("/"):
                made = [make() for make in args]
                answer = getattr(module, name)(*made)
                db_session.commit()
                if hasattr(answer, "get_json"):
                    answer = (answer, 200)
                if isinstance(answer, tuple):
                    answer = [answer[1], answer[0].get_json()]
                return [answer, [one for one in made if isinstance(one, dict)]]

        return self.compare(lambda: run(old), lambda: run(new))


def rewrite(order_id: int, change: Callable[[dict[str, Any]], Any]) -> None:
    """주문 문서의 사본을 고쳐 저장한다."""
    document = copy.deepcopy(db_session.get(Order, order_id).structured_data)
    change(document)
    change_order(order_id, structured_data=document)


def drawing_file(order_id: int, name: str) -> dict[str, Any]:
    """이 주문의 도면 한 장."""
    return {"key": key(order_id, name), "filename": f"{name}.png", "sheet_id": name}


def sent_order(stage: str = "DRAWING", drawing: str | None = "TRANSFERRED", *, by: Any = None, mode: str | None = "APPEND",
               before: bool = True, earlier: Iterable[Any] = (), later: Iterable[Any] = (), more: dict[str, Any] | None = None,
               attach: bool = True, **columns: Any) -> int:
    """도면 두 장이 있던 주문에 한 장(``s2``)을 더 보낸 모습. ``earlier`` 와 ``later`` 는 그 전달 앞뒤의 이력이다."""
    oid = order_with(drawing, stage=stage, extra={"drawing_transfer_history": []}, **columns)
    old_files, new = [drawing_file(oid, "s0"), drawing_file(oid, "s1")], drawing_file(oid, "s2")
    transfer = {"action": "TRANSFER", "by_user_id": by, "transferred_at": "2026-11-20 00:00:00", "mode": mode, "files": [new],
                **({"previous_current_files": old_files} if before else {}), **(more or {})}
    rewrite(oid, lambda sd: sd.update(drawing_current_files=[*old_files, new], drawing_transferred=True,
                                      last_drawing_transfer=transfer, drawing_transfer_history=[*earlier, transfer, *later]))
    if attach:
        add_attachment(oid, "s2", thumb=f"orders/{oid}/drawing/thumb/s2.png")
        add_attachment(oid, "s0")
    return oid


def add_attachment(order_id: int, name: str, *, thumb: str | None = None, of: int | None = None) -> None:
    """도면 ``name`` 의 첨부 줄. ``of`` 를 주면 그 주문의 파일을 가리킨다."""
    db_session.add(OrderAttachment(
        order_id=order_id, filename=f"{name}.png", file_type="image", category="drawing",
        storage_key=key(of or order_id, name), thumbnail_key=thumb))
    db_session.commit()


def status(seen: dict[str, Any], nth: int = -1) -> int:
    """``nth`` 번째 답의 상태 번호."""
    return seen["answer"][nth][0]


def order_row(seen: dict[str, Any], order_id: int) -> dict[str, Any]:
    """저장된 주문 줄."""
    return next(line for line in seen["tables"]["orders"] if line["id"] == order_id)


def untouched(seen: dict[str, Any], order_id: int, before: dict[str, Any]) -> bool:
    """문서가 그대로고 저장 · 이벤트 · 기록 · 알림 · 예약 · 발송이 하나도 없다."""
    tables = seen["tables"]
    return (row(seen, order_id) == before and "commit" not in seen["trace"] and not steps(seen, *SENDS)
            and not any(tables[name] for name in ("order_events", "security_logs", "notifications", "domain_side_effect_outbox",
                                                  "order_mutation_receipts")))


def document_of(order_id: int) -> dict[str, Any]:
    """지금 저장된 문서의 사본."""
    return copy.deepcopy(db_session.get(Order, order_id).structured_data)


__all__ = ["HandoffSides", "MODULES", "NOW", "ONLY_NEW_LOGS", "SENDS", "VIEWS", "add_attachment", "change_order", "document_of",
           "drawing_file", "key", "new_assignee", "new_draftsman", "old_assignee", "old_draftsman", "order_row", "order_with",
           "rewrite", "row", "sent_order", "status", "steps", "untouched"]
