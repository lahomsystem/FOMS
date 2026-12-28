"""도면 수정 요청을 옛 코드와 새 코드에 똑같이 보내고, 답 · 남은 줄 · 보낸 알림을 모아 주는 도우미."""
from __future__ import annotations

import datetime
import io
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, Callable, Optional

from flask import g
from sqlalchemy.exc import SQLAlchemyError

from db import db_session
from foms.api.production import drawing_request as old_request
from foms.areas.production_base.service import floor_alarm as new_alarm
from foms.areas.production_marks.routes import drawing_request as new_routes
from foms.areas.production_marks.service import drawing_request_write as new_write
from foms.services.orders import drawing_fix_requests
from foms.services.production import floor_alarm as old_alarm
from models import NotificationUserState, Order, User
from tests.support.production_steps_read import answer_and_rows

#: (주소 함수가 있는 모듈, 저장하고 알리는 모듈, 현장 알람 모듈, 종 숫자를 비우는 이름)
_SIDES = ((old_request, old_request, old_alarm, "_badge_hook"),
          (new_routes, new_write, new_alarm, "invalidate_badge_cache_for_user_ids"))
_TOLD = ("enqueue_push_for_notification", "emit_erp_notification_to_users", "invalidate_badge_cache_for_user_ids",
         "invalidate_after_drawing_revision")
_NOW = datetime.datetime(2026, 11, 28, 3, 0, 0)


@dataclass(frozen=True)
class Ask:
    """요청 한 번. ``before`` 는 보내기 직전에 할 일, ``broken`` 은 저장이 실패하는 요청이라는 뜻이다."""

    order_id: int
    user_id: Optional[int]
    body: Any = None
    idem: Optional[str] = None
    photo: Any = None
    before: Optional[Callable[[], None]] = None
    broken: bool = False


def _plain(value: Any) -> Any:
    if isinstance(value, Order):
        return f"주문 {value.id}"
    if isinstance(value, (set, frozenset)):
        return sorted(value)
    return value


def _listen(patch: Any, side: tuple, storage: Any, told: list) -> None:
    """밖으로 나가는 알림과 저장소를 가짜로 바꾸고, 부른 차례대로 적는다."""
    _routes, place, alarm, badge = side

    def hear(where: str, name: str) -> Callable[..., None]:
        return lambda *args, **_db: told.append([where, name, [_plain(arg) for arg in args]])

    for name in _TOLD:
        patch.setattr(place, name, hear("요청", name))
    patch.setattr(place, "get_storage", lambda: storage)
    patch.setattr(alarm, "enqueue_push_for_notification", hear("알람", "폰"))
    patch.setattr(alarm, "emit_erp_notification_to_users", hear("알람", "화면"))
    patch.setattr(alarm, badge, hear("알람", "종"))
    patch.setattr(alarm, "_clock", lambda: (_NOW, _NOW.date()))


def _fail_to_save() -> None:
    raise SQLAlchemyError("가짜 저장 실패")


def _send(app: Any, patch: Any, routes: Any, ask: Ask) -> list:
    # SQLite 는 첫 쓰기에서야 거래를 연다. 미리 열어 두지 않으면 감사 기록의 savepoint 가 그대로 저장되어 되돌릴 수 없다.
    db_session.query(Order).filter(Order.id == -1).update({"product": ""}, synchronize_session=False)
    if ask.before:
        ask.before()
    view, sent = routes.api_production_drawing_request, {"json": ask.body}
    if ask.photo is not None:
        view, sent = routes.api_production_drawing_request_photo, {"data": ask.photo()}
    headers = {"Idempotency-Key": ask.idem} if ask.idem else {}
    with patch.context() as once, app.test_request_context(method="POST", headers=headers, **sent):
        g.current_user = db_session.get(User, ask.user_id) if ask.user_id else None
        if ask.broken:
            once.setattr(db_session, "commit", _fail_to_save)
        response = app.make_response(view(ask.order_id))
        return [response.status_code, response.headers.get("Cache-Control"), response.get_json()]


def _old_and_new(app: Any, monkeypatch: Any, caplog: Any, storage: Callable[[], Any], asks: list[Ask]) -> list[SimpleNamespace]:
    """``asks`` 를 차례로 보낸 결과를 [옛 코드, 새 코드] 로 준다. 보낼 때마다 같은 주문에서 시작한다."""
    results = []
    for side in _SIDES:
        told, store = [], storage()
        caplog.clear()

        def run(side: tuple = side, told: list = told, store: Any = store) -> list:
            with monkeypatch.context() as patch:
                # 요청이 끝날 때 세션을 닫으면 아직 저장하지 않은 줄이 사라져 견줄 것이 없다.
                patch.setattr(app, "teardown_appcontext_funcs", [])
                patch.setattr(app, "teardown_request_funcs", {})
                patch.setattr(drawing_fix_requests, "uuid", SimpleNamespace(uuid4=lambda: SimpleNamespace(hex="0" * 32)))
                _listen(patch, side, store, told)
                answers = [_send(app, patch, side[0], ask) for ask in asks]
            db_session.flush()
            states = [[state.notification_id, state.user_id, state.read_at, state.ack_at]
                      for state in db_session.query(NotificationUserState).order_by(NotificationUserState.id)]
            logs = [record.getMessage() for record in caplog.records if "[DRAWING_REQUEST]" in record.getMessage()]
            return [answers, told, states, logs, sorted(store.objects), store.uploads, store.deleted]

        answer, rows, changed = answer_and_rows(monkeypatch, run)
        results.append(SimpleNamespace(everything=answer, rows=rows, changed=changed))
    return results


def same_on_both(app: Any, monkeypatch: Any, caplog: Any, storage: Callable[[], Any], asks: list[Ask], codes: list[int]) -> list:
    """옛 코드의 답이 ``codes`` 이고 새 코드가 답 · 남은 줄 · 알림 · 저장소까지 같은지 본다.

    옛 코드의 결과 ``[답들, 알림, 받는 사람 줄, 로그, 저장소 자리, 올린 것, 지운 것, 줄이 바뀌었나]`` 를 준다.
    """
    blueprint = old_request.erp_orders_drawing_request_bp.name
    names = ("api_production_drawing_request", "api_production_drawing_request_photo")
    assert new_routes.NEW_VIEWS == {f"{blueprint}.{name}": getattr(new_routes, name) for name in names}
    old, new = _old_and_new(app, monkeypatch, caplog, storage, asks)
    assert [answer[0] for answer in old.everything[0]] == codes, old.everything
    assert new.everything == old.everything
    assert new.rows == old.rows and new.changed == old.changed
    return [*old.everything, old.changed]


def wish(seed: Any, *js: int, note: str = "측판이 달라요", **more: Any) -> dict[str, Any]:
    """도면 ``js`` 번째(0부터)를 고쳐 달라는 요청 몸."""
    return {"targets": [{"key": seed.keys[j]} for j in js], "note": note, **more}


def photo_file(name: str = "side.jpg") -> Callable[[], dict[str, Any]]:
    """보낼 때마다 새로 읽을 수 있는 가짜 사진."""
    return lambda: {"file": (io.BytesIO(b"fake"), name)}
