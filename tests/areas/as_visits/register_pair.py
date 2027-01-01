"""같은 AS 접수를 옛 코드와 새 코드로 한 번씩 돌려, 남긴 것을 나란히 돌려주는 도구."""

from __future__ import annotations

import datetime
import itertools
import uuid
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from types import ModuleType
from typing import Any, NamedTuple

from flask import make_response
from sqlalchemy import event
from sqlalchemy.orm import Session

from db import db_session, engine
from foms.api.cs import as_orders as old_module
from foms.areas.as_visits.routes import register as new_address
from foms.areas.as_visits.routes import register_run as new_run
from foms.areas.as_visits.service import billing as new_billing
from foms.areas.as_visits.service import log as new_log
from foms.areas.as_visits.service import save as new_save
from foms.services.orders import as_log as old_log
from models import Order, OrderAttachment, User
from tests.support.company_admin_compare import read_rows, restore_rows
from tests.support.session_login import login_user
from tests.support.as_visits_paths import name_in
from tests.support.users import create_user

TODAY = datetime.date(2026, 4, 8)
NOW = datetime.datetime(2026, 4, 8, 3, 0, 0)

#: 저장을 마친 뒤에 차례대로 부르는 일. 옛 모듈과 ``register_run`` 이 같은 이름으로 들고 있다.
AFTER_SAVE = ("notify_as_drawing", "enqueue_as_drawing_push", "_invalidate_shipment_asrec_caches",
              "_invalidate_drawing_dashboards", "notify_installer_assigned")

#: 접수 한 번. 시험 클라이언트나 (모듈, 앱)을 받아 답을 준다.
Step = Callable[["Side"], Any]


class Side(NamedTuple):
    """옛 코드나 새 코드로 접수하는 쪽."""

    app: Any
    client: Any
    run: ModuleType
    patch: Any
    journal: list[Any]


class Left(NamedTuple):
    """접수가 남긴 것."""

    answers: list[tuple[int, Any]]
    rows: dict[str, list[dict[str, Any]]]
    journal: list[Any]
    logs: list[tuple[str, str, str]]

    @property
    def body(self) -> Any:
        """마지막 답."""
        return self.answers[-1][1]

    @property
    def status(self) -> int:
        """마지막 답의 상태 번호."""
        return self.answers[-1][0]

    @property
    def document(self) -> dict[str, Any]:
        """접수를 마친 주문 문서."""
        return self.rows["orders"][0]["structured_data"]

    def calls(self, name: str) -> list[Any]:
        """``name`` 을 부른 기록."""
        return [line for line in self.journal if line[0] == name]


def _steady(value: Any) -> Any:
    """시험을 돌린 때가 찍힌 값은 '지금'으로 바꾼다. 준비한 자료의 시각은 그대로 둔다."""
    if isinstance(value, dict):
        return {key: _steady(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_steady(item) for item in value]
    when = value
    if isinstance(value, str) and len(value) > 18 and value[10] == "T":
        try:
            when = datetime.datetime.fromisoformat(value)
        except ValueError:
            return value
    if isinstance(when, datetime.datetime):
        gap = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - when.replace(tzinfo=None)
        # 하루 뒤에 끝난다고 방금 적은 기록은 딱 하루 차이다. 시계 눈금이 그대로면 꼭 하루라서 같은 값까지 넣는다.
        return "지금" if abs(gap) <= datetime.timedelta(days=1) else value
    return value


def _plain(value: Any) -> Any:
    """기록에 남길 꼴. 표의 줄은 번호로, 세션은 이름으로 바꾼다."""
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    if hasattr(value, "__tablename__"):
        return f"{value.__tablename__} {value.id}"
    return value if isinstance(value, (str, int, dict, type(None))) else type(value).__name__


def _noted(patch: Any, module: ModuleType, name: str, journal: list[Any]) -> None:
    """``module`` 의 함수를 부를 때마다 받은 값과 돌려준 값을 적는다. 함수는 그대로 돈다."""
    held = name_in(module, name)
    real = getattr(module, held)

    def noted(*args: Any, **kwargs: Any) -> Any:
        at = len(journal)
        journal.append(None)  # 안에서 저장한 것보다 앞자리에 적는다
        given = real(*args, **kwargs)
        journal[at] = (name, _plain(args), {key: _plain(item) for key, item in kwargs.items()}, _plain(given))
        return given

    patch.setattr(module, held, noted)


@contextmanager
def _writes(journal: list[Any]) -> Iterator[None]:
    """표를 고치는 문장과 저장 · 되돌리기를 차례대로 적는다."""
    def on_sql(_conn: Any, _cursor: Any, statement: str, *_rest: Any) -> None:
        words = statement.split()
        if words[0] in ("INSERT", "UPDATE", "DELETE"):
            journal.append(("쓰기", words[0], words[1] if words[0] == "UPDATE" else words[2]))

    def on_commit(_session: Any) -> None:
        journal.append(("저장",))

    def on_rollback(_session: Any) -> None:
        journal.append(("되돌리기",))

    hooks = [(engine, "before_cursor_execute", on_sql), (Session, "after_commit", on_commit),
             (Session, "after_rollback", on_rollback)]
    for target, name, hook in hooks:
        event.listen(target, name, hook)
    try:
        yield
    finally:
        for target, name, hook in hooks:
            event.remove(target, name, hook)


def _still(patch: Any, run: ModuleType, address: ModuleType, journal: list[Any]) -> None:
    """날짜와 번호를 고정하고, 바깥으로 보내는 자리에는 적기만 하는 함수를 둔다."""
    numbers = itertools.count(1)
    patch.setattr(uuid, "uuid4", lambda: uuid.UUID(int=next(numbers) << 90))
    patch.setattr(run, "get_today_kst", lambda: TODAY)
    for module in (old_log, new_log):
        patch.setattr(module, "new_as_log_id", lambda: f"al_{next(numbers)}")
    for module in (old_module, new_run, new_save, new_billing):
        patch.setattr(module, "now_utc_naive", lambda: NOW)

    def to_room(_db: Any, user: Any, order_id: int) -> dict[str, Any]:
        journal.append(("시공방", user.id, order_id))
        return {"sent": True, "message": "보냈습니다."}

    patch.setattr(address, "push_as_room_after_register", to_room)
    for name in AFTER_SAVE:
        _noted(patch, run, name, journal)


def _one_side(app: Any, monkeypatch: Any, caplog: Any, new: bool, user_id: int, steps: Sequence[Step]) -> Left:
    """한쪽 코드로 접수를 차례대로 돌린다."""
    journal: list[Any] = []
    run, address = (new_run, new_address) if new else (old_module, old_module)
    client = app.test_client()
    login_user(client, db_session.get(User, user_id))
    caplog.clear()
    with monkeypatch.context() as patch:
        patch.setenv("FOMS_NEW_AREAS", "as_visits" if new else "")
        _still(patch, run, address, journal)
        with _writes(journal):
            answers = [step(Side(app, client, run, patch, journal)) for step in steps]
        # 느린 요청에만 남는 시간 기록은 컴퓨터가 바쁜 정도에 따라 생겼다 없어졌다 하므로 뺀다
        logs = [
            (line.name, line.levelname, line.getMessage())
            for line in caplog.records
            if not line.getMessage().startswith("req_duration ")
        ]
    return Left(_steady(answers), _steady(read_rows()), journal, logs)


def compare(app: Any, monkeypatch: Any, caplog: Any, user_id: int, *steps: Step) -> Left:
    """두 코드가 남긴 것이 같은지 보고 새 코드 쪽을 돌려준다. 준비한 자료에서 똑같이 시작한다."""
    start = read_rows()
    old = _one_side(app, monkeypatch, caplog, False, user_id, steps)
    restore_rows(start)
    new = _one_side(app, monkeypatch, caplog, True, user_id, steps)
    assert new.answers == old.answers
    assert new.journal == old.journal
    assert new.logs == old.logs
    assert new.rows == old.rows
    return new


def register(order_id: int = 1, key: str | None = None, **data: Any) -> Step:
    """접수 주소로 보내는 요청. 칸을 하나도 주지 않으면 본문 없이 보낸다."""
    def step(side: Side) -> tuple[int, Any]:
        headers = {"Idempotency-Key": key} if key else {}
        answer = side.client.post(f"/api/orders/{order_id}/as/register", json=data or None, headers=headers)
        return answer.status_code, answer.get_json()

    return step


def press(path: str, **data: Any) -> Step:
    """접수 앞뒤에 누르는 다른 AS 단추. 준비일 뿐이라 부른 차례와 답은 견주지 않는다(저장한 것은 견준다)."""
    def step(side: Side) -> tuple[int, Any]:
        at = len(side.journal)
        answer = side.client.post(f"/api/orders/1/as/{path}", json=data)
        del side.journal[at:]
        assert answer.status_code == 200, answer.get_data(as_text=True)
        return answer.status_code, None

    return step


#: 접수한 AS 를 시작하고, 끝낸다.
START = press("start", reason="방문", description="문짝 조정")
FINISH = (START, press("complete", note="고침"))


def swap(**names: Any) -> Step:
    """다음 접수부터 접수 모듈의 이름을 바꿔 끼운다. 그쪽 코드를 다 돌리면 저절로 되돌아간다."""
    def step(side: Side) -> tuple[int, Any]:
        for name, value in names.items():
            side.patch.setattr(side.run, name_in(side.run, name), value)
        return 0, None

    return step


def direct(user_id: Any, data: dict[str, Any], order_id: int = 1, **options: Any) -> Step:
    """다른 화면이 하듯 접수 함수를 바로 부른다."""
    def step(side: Side) -> tuple[int, Any]:
        with side.app.test_request_context(json=data):
            answer = make_response(side.run.register_as_from_payload(order_id, data, user_id, **options))
            return answer.status_code, answer.get_json()

    return step


def alerted(left: Left) -> list[list[str]]:
    """접수마다 배정 알림을 받을 이름."""
    return [call[1][2] for call in left.calls("notify_installer_assigned")]


def add_order(stage: str = "COMPLETED", **sd: Any) -> Order:
    """주문 하나. ``sd`` 는 주문 문서에 더할 칸이다."""
    document = {"workflow": {"stage": stage}, "parties": {"customer": {"name": "홍길동"}}, "shipment": {},
                "items": [{"product_name": "붙박이장", "quantity": 1}], **sd}
    order = Order(received_date="2026-03-01", customer_name="홍길동", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="붙박이장", status=stage, erp_stage_code=stage, manager_name="이영희", is_erp_order=True,
                  structured_data=document)
    db_session.add(order)
    db_session.commit()
    return order


def add_people() -> dict[str, int]:
    """사무실 · 도면팀 · 시공팀 사람과 시공팀에 있는 관리자의 번호."""
    people = {
        "office": create_user("office", "이영희", role="STAFF", team="CS"),
        "drawing": create_user("drawing", "박도면", role="STAFF", team="DRAWING"),
        "installer": create_user("installer", "김철수", role="STAFF", team="CONSTRUCTION"),
        "admin": create_user("boss", "관리자", role="ADMIN", team="CONSTRUCTION"),
    }
    return {name: user.id for name, user in people.items()}


def add_photo(user_id: int, log_id: str | None, sort_order: int | None = None) -> int:
    """1번 주문의 AS 사진 한 장."""
    photo = OrderAttachment(order_id=1, filename="as.jpg", file_type="image", category="as", user_id=user_id,
                            as_log_id=log_id, sort_order=sort_order, storage_key=f"as/{log_id}/{sort_order}.jpg")
    db_session.add(photo)
    db_session.commit()
    return photo.id
