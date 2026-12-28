"""AS 서비스 함수를 옛 자리와 새 자리에서 같은 값으로 바로 부르는 도구."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

from db import db_session
from foms.areas.as_visits.service import close_no_visit, cycle_cancel, cycle_register, cycle_steps
from foms.services.orders import as_close_no_visit as old_close
from foms.services.orders import as_cycle_cancel as old_cancel
from foms.services.orders import as_cycle_service as old_cycle
from foms.services.orders.as_cycle_service import ASCycleError
from foms.services.orders.revision import RevisionError
from tests.support.as_visits_paths import name_in
from tests.areas.as_visits.register_pair import Side, Step, new_run

#: 명령을 누른 때.
AT = datetime.datetime(2026, 4, 8, 3, 0, 0)
STEPS = ("schedule_as_cycle", "unschedule_as_cycle", "start_as_cycle", "complete_as_cycle", "reopen_as_cycle",
         "clear_as_completed_date")

#: 함수 이름마다 (옛 모듈, 새 모듈).
PLACES = {
    "register_as_cycle": (old_cycle, cycle_register),
    "cancel_as_cycle": (old_cancel, cycle_cancel),
    "close_as_without_visit": (old_close, close_no_visit),
    **{name: (old_cycle, cycle_steps) for name in STEPS},
}


def order_log(text: str) -> Callable[[dict[str, Any]], None]:
    """같은 저장에 남기는 부수 기록. 부른 때의 지금 건 번호와 접수 글도 함께 적는다."""
    def hook(sd: dict[str, Any]) -> None:
        shipment = sd.setdefault("shipment", {})
        shipment.setdefault("seen", []).append(
            [text, (sd.get("as_lifecycle") or {}).get("current_cycle_id"), shipment.get("as_content")])
        shipment["as_billing"] = {"amount": 7000, "confirmed": False}

    return hook


def act(name: str, **given: Any) -> Step:
    """서비스 함수를 한 번 부르고 저장한다. 거절하면 되돌리고 까닭을 답으로 준다."""
    def step(side: Side) -> tuple[int, Any]:
        old, new = PLACES[name]
        module = new if side.run is new_run else old
        for place in (old_cycle, cycle_register, cycle_steps):
            side.patch.setattr(place, name_in(place, "_today_str"), lambda: "2026-04-08")
        values = {"order_id": 1, "actor_user_id": 1, "scope_hash": f"scope-{name}", "request_hash": "asked",
                  "now": AT, **given}
        with side.app.app_context():
            try:
                done = getattr(module, name)(db_session, **values)
            except (ASCycleError, RevisionError) as err:
                db_session.rollback()
                return 409, [type(err).__name__, str(err)]
            db_session.commit()
            return 200, [done.replayed, done.version_step(), len(done.body["resources"])]

    return step


def opened(**given: Any) -> Step:
    """AS 한 건을 접수한다."""
    return act("register_as_cycle", **{"as_content": "<p>문이 안 닫힘</p>", **given})


START = act("start_as_cycle", reason="방문", description="문짝 조정")
FINISH = act("complete_as_cycle", note="고침")
VISIT = act("schedule_as_cycle", visit_date="2026-04-10", visit_time="14:00")
