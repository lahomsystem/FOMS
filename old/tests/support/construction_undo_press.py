"""시공 처리를 누르고 취소하는 일을, 누를 때와 취소할 때의 코드를 따로 골라 해 보는 도우미.

스위치를 켰다 껐다 하는 동안에도 취소가 되어야 하므로, 옛 코드로 누르고 새 코드로 취소하는 길도 시험한다.
"""
from __future__ import annotations

import copy
import itertools
import os
import uuid
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

from sqlalchemy.orm.attributes import flag_modified

import foms.api.cs.as_construction_push as old_push
import foms.api.cs.as_orders as as_orders
import foms.areas.construction_work.service.as_room_push as new_push
import foms.areas.construction_work.service.undo as new_undo
import foms.services.construction.undo as old_undo
import foms.services.orders.as_log as as_log
from db import db_session
from models import Order, User
from tests.support.construction_work_compare import AREA, today
from tests.support.construction_work_paths import patch_target
from tests.support.session_login import login_user

FIRST, SECOND = "aaaaaaaa-0000-4000-8000-000000000001", "aaaaaaaa-0000-4000-8000-000000000002"
PHOTOS = {"before": [], "after": [9001, 9002], "signature_att_id": 9003}
_AS = ("as/register", {"as_content": "문짝 처짐", "source_screen": "erp_construction_dashboard"})
_START, _COMPLETE = ("construction/start", {}), ("construction/complete", {"completion_note": "끝"})
#: AS 에 갈 기사가 정해지고, 그 기사가 AS 를 마친다.
AS_DONE = ["기사", ("as/installer-done", {"note": "문짝 조정"})]
#: 처리마다 누르기 전에 해 둘 일과 마지막에 누를 것. "사진" 은 사진과 서명을 올린 것으로 한다.
PRESSES: dict[str, list[Any]] = {
    "start": [_START],
    "visit": [_START, "사진", ("construction/complete", {"done_item_uids": [FIRST], "visit_date": today()})],
    "complete": [_START, "사진", _COMPLETE],
    "fail": [_START, "사진", ("construction/fail", {
        "reason": "product_defect", "detail": "문짝 파손", "reschedule_date": today(5)})],
    "as": [_START, "사진", _AS],
    "as_again": [_START, "사진", _COMPLETE, _AS, *AS_DONE, _AS],
}


def change_order(order_id: int, change: Callable[[Order, dict[str, Any]], None]) -> None:
    """주문과 문서를 고쳐 저장한다."""
    order = db_session.get(Order, order_id)
    doc = copy.deepcopy(order.structured_data)
    change(order, doc)
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db_session.commit()
    db_session.remove()


def undo_rows(order_id: int) -> list[dict[str, Any]]:
    """주문에 쌓인 취소 기록."""
    doc = db_session.get(Order, order_id).structured_data
    db_session.remove()
    return (doc.get("construction") or {}).get("undo") or []


class Player:
    """한 주문에 처리를 누르는 사람. 옛 코드 차례에는 늘 옛 코드로만, 새 코드 차례에는 고른 코드로 한다.

    Args:
        press: 새 코드 차례에 처리를 누를 코드("old" · "new").
        undo: 새 코드 차례에 취소를 누를 코드.
    """

    def __init__(self, app: Any, order_id: int, user_id: int, press: str = "new", undo: str = "new") -> None:
        self.app, self.order_id, self.user_id = app, order_id, user_id
        self.codes = {"press": press, "undo": undo}

    def arrange(self, patch: Any) -> None:
        """두 코드가 같은 차례로 같은 번호를 받게 하고, 바깥으로 나가는 부름을 모두 가짜로 바꾼다."""
        self.patch, self.on_new = patch, bool(os.environ.get("FOMS_NEW_AREAS"))
        count = itertools.count(1)
        patch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(count)))
        patch.setattr(as_log, "time", SimpleNamespace(time=lambda: 0))
        patch.setattr(as_log, "secrets", SimpleNamespace(token_hex=lambda _size: str(next(count))))
        for room in (old_push, new_push):
            patch.setattr(room, "run_manual_push", _pushed)
        self._share_notices()

    def _share_notices(self) -> None:
        """고르지 않은 코드의 알림도, 고른 코드에 걸어 둘 가짜 알림으로 간다."""
        for notice in ("complete_notify_partner", "complete_notify_done", "visit_notify_partner", "visit_notify_done",
                       "undo_notify_partner", "undo_notify_done", "as_room_send"):
            chosen = patch_target(notice)
            self._use(not self.on_new)
            self.patch.setattr(*patch_target(notice), _pass_to(*chosen))
            self._use(self.on_new)

    def _use(self, new: bool) -> None:
        if new:
            self.patch.setenv("FOMS_NEW_AREAS", AREA)
        else:
            self.patch.delenv("FOMS_NEW_AREAS", raising=False)

    def turn(self, part: str) -> bool:
        """누를 때("press")와 취소할 때("undo")의 코드로 바꾼다. 새 코드인지 돌려준다."""
        new = self.on_new and self.codes[part] == "new"
        self._use(new)
        return new

    def press(self, *steps: Any) -> str:
        """처리를 차례로 누르고, 맨 뒤 취소 기록의 번호를 돌려준다."""
        undo, push = (new_undo, new_push) if self.turn("press") else (old_undo, old_push)
        # AS 접수 주소는 옛 자리에 있어 스위치로 바뀌지 않는다.
        for source, name in ((undo, "capture"), (undo, "as_register_hook"), (push, "push_as_room_after_register")):
            self.patch.setattr(as_orders, name, getattr(source, name))
        client = self.app.test_client()
        user = db_session.get(User, self.user_id)
        workers = [user.name]
        login_user(client, user)
        db_session.remove()
        ready: dict[str, Callable[[Order, dict[str, Any]], None]] = {
            "사진": lambda _order, doc: doc["construction"].update(evidence=PHOTOS),
            "기사": lambda _order, doc: doc["shipment"].update(construction_workers=workers),
        }
        for step in steps:
            if isinstance(step, str):
                change_order(self.order_id, ready[step])
                continue
            reply = client.post(f"/api/orders/{self.order_id}/{step[0]}", json=step[1])
            assert reply.status_code == 200, (step, reply.get_data(as_text=True))
        self.turn("undo")
        return undo_rows(self.order_id)[-1]["id"]


def _pushed(db: Any, payload: dict[str, Any], _user: Any) -> tuple[dict[str, Any], int]:
    """AS방에 접수 글이 나간 것으로 적는 가짜 보내기."""
    order = db.get(Order, payload["order_id"])
    doc = copy.deepcopy(order.structured_data)
    doc[old_push.PUSH_HISTORY_KEY] = {"pushed": True, "as_cycle_id": doc["as_lifecycle"]["current_cycle_id"]}
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db.commit()
    return {"success": True}, 200


def _pass_to(module: Any, name: str) -> Callable[..., Any]:
    return lambda *args, **named: getattr(module, name)(*args, **named)
