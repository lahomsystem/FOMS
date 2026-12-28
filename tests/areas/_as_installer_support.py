"""AS 기사 주소에 같은 일을 옛 코드와 새 코드로 한 번씩 시키고 답 · 저장된 줄 · 바깥 부름을 견준다."""
from __future__ import annotations

import copy
import datetime as dt
import importlib
import itertools
import json
import re
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine
from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.construction import as_tab_access
from foms.services.erp_display import get_today_kst
from foms.services.orders import as_log
from models import (
    Notification,
    Order,
    OrderAttachment,
    OrderEvent,
    OrderMutationReceipt,
    OrderScheduleDate,
    SecurityLog,
    User,
)
from tests.conftest import _reset_database_to_fresh, _reset_db_derived_process_caches

SWITCH = "as_installer"
OLD_DONE, NEW_DONE = "foms.api.cs.as_installer_done", "foms.areas.as_installer.service.done_changes"
OLD_VERDICT, NEW_VERDICT = "foms.api.cs.as_installer_verdict", "foms.areas.as_installer.service.verdict"

VERDICT = "/api/orders/{}/as/installer-verdict"
DONE = "/api/orders/{}/as/installer-done"
CANCEL = "/api/orders/{}/as/installer-done/cancel"
BOARD = "/api/as/installer-board"
DETAIL = "/erp/as/installer-detail/{}"

_STORED = (Order, OrderEvent, OrderMutationReceipt, OrderScheduleDate, OrderAttachment, SecurityLog, Notification)
#: 돌릴 때마다 달라지는 칸(시계 · 요청 번호). 기록의 뜻이 아니다.
_CLOCK = {"timestamp", "created_at", "updated_at", "request_id"}
_NUMBER = re.compile(r"al_\d+_[0-9a-f]+|[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}(?![0-9a-f])")
_TIME = re.compile(r"(\d{4}-\d\d-\d\d)[T ]\d\d:\d\d:\d\d(\.\d+)?")

#: 사무실 직원 · AS 담당 기사 · AS 담당이 아닌 시공 기사. 이름마다 (역할, 팀, AS 담당 칸).
PEOPLE = {"이영희": ("ADMIN", "CS", None), "홍길동": ("STAFF", "CONSTRUCTION", True), "김철수": ("STAFF", "CONSTRUCTION", None)}


def day(shift: int = 0) -> str:
    """오늘(한국 시각)에서 ``shift`` 일 뒤 날짜."""
    return (get_today_kst() + dt.timedelta(days=shift)).isoformat()


class Scene:
    """한 번 돌리는 동안의 사람 · 주문 · 답."""

    def __init__(self, client: Any) -> None:
        self.client = client
        self.answers: list[Any] = []
        self.ids: dict[str, int] = {}
        with client.session_transaction() as sess:  # 앞에서 돌린 로그인을 지운다
            sess.clear()
        for number, (name, (role, team, as_installer)) in enumerate(PEOPLE.items(), start=1):
            user = User(username=f"person-{number}", password="x", role=role, team=team, name=name, is_active=True,
                        as_installer=as_installer)
            db_session.add(user)
            db_session.commit()
            self.ids[name] = user.id

    def login(self, name: str) -> None:
        """그 사람으로 바꿔 들어간다."""
        user = db_session.get(User, self.ids[name])
        with self.client.session_transaction() as sess:
            sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role

    def ask(self, method: str, url: str, **kwargs: Any) -> int:
        """주소를 부르고 답을 적어 둔다. 상태 코드를 돌려준다."""
        as_tab_access.clear_cache()
        response = self.client.open(url, method=method, **kwargs)
        body = response.get_json() if response.is_json else response.get_data(as_text=True)
        self.answers.append([method, url, response.status_code, body])
        return response.status_code

    def order(self, *, customer: str = "김철수", address: str = "서울 강남구 역삼동 1", sd: dict | None = None,
              **columns: Any) -> int:
        """시공까지 끝난 주문 하나."""
        doc = {"workflow": {"stage": "COMPLETED"}, "shipment": {"construction_workers": ["홍길동"]},
               "parties": {"customer": {"name": customer}}, "site": {"address_full": address}, **(sd or {})}
        row = Order(received_date="2026-11-01", customer_name=customer, phone="010-0000-0000", address=address,
                    product="붙박이장", status="COMPLETED", manager_name="이영희", is_erp_order=True,
                    erp_stage_code="COMPLETED", structured_data=doc, **columns)
        db_session.add(row)
        db_session.commit()
        return row.id

    def open_as(self, *, worker: str | None = "홍길동", visit: str | int | None = None, content: str = "문짝이 처짐",
                **order: Any) -> int:
        """사무실이 접수하고 방문일과 기사를 정한 AS.

        ``visit`` 이 빈 글이면 날짜를 정하지 않는다. 숫자는 오늘에서 며칠 뒤인지다. ``parametrize`` 에는 숫자를 적는다.
        날짜를 적으면 시험을 모은 날로 굳어서, 도는 사이에 자정이 지나면 하루가 어긋난다.
        """
        self.login("이영희")
        oid = self.order(**order)
        self._office(f"/api/orders/{oid}/as/register", {"as_content": content})
        date = visit if isinstance(visit, str) else day(visit or 0)
        if date:
            self._office(f"/api/orders/{oid}/as/schedule", {"visit_date": date, "visit_time": "10:00"})
        self.change(oid, lambda sd: sd.setdefault("shipment", {}).update(construction_workers=[worker] if worker else []))
        return oid

    def _office(self, url: str, body: dict) -> None:
        response = self.client.post(url, json=body)
        assert response.status_code == 200, response.get_data(as_text=True)

    def change(self, oid: int, edit: Callable[[dict], Any]) -> None:
        """주문 문서를 바로 고친다."""
        db_session.expire_all()
        order = db_session.get(Order, oid)
        doc = copy.deepcopy(order.structured_data)
        edit(doc)
        order.structured_data = doc
        flag_modified(order, "structured_data")
        db_session.commit()


def _plain(value: Any) -> Any:
    return value if value is None or isinstance(value, (bool, int, float, str, dict, list)) else str(value)


def _stored_rows() -> dict[str, list[dict]]:
    """저장된 줄 모두(시계 칸은 뺀다)."""
    db_session.rollback()
    db_session.expire_all()
    return {
        model.__tablename__: [
            {column.name: _plain(getattr(row, column.key)) for column in model.__table__.columns if column.name not in _CLOCK}
            for row in db_session.query(model).order_by(*model.__table__.primary_key.columns)
        ]
        for model in _STORED
    }


def _steady(value: Any) -> Any:
    """새로 만든 번호는 나온 차례로 이름을 바꾸고, 시각은 날짜만 남긴다."""
    names: dict[str, str] = {}
    text = json.dumps(value, ensure_ascii=False)
    text = _NUMBER.sub(lambda found: names.setdefault(found.group(0), f"<번호 {len(names) + 1}>"), text)
    return json.loads(_TIME.sub(r"\1 <시각>", text))


def _gaps(want: Any, got: Any, path: str = "") -> list[str]:
    """두 결과가 어긋나는 자리와 값."""
    if isinstance(want, dict) and isinstance(got, dict):
        return [gap for key in [*want, *(k for k in got if k not in want)]
                for gap in _gaps(want.get(key, "<없음>"), got.get(key, "<없음>"), f"{path}/{key}")]
    if isinstance(want, list) and isinstance(got, list) and len(want) == len(got):
        return [gap for number, pair in enumerate(zip(want, got)) for gap in _gaps(*pair, f"{path}/{number}")]
    return [] if want == got else [f"{path}: 옛것 {want!r:.300} · 새것 {got!r:.300}"]


def _watch_outside(monkeypatch: pytest.MonkeyPatch, calls: list) -> None:
    """캐시 비우기와 채널 알림을 적기만 한다. 옛 자리와 새 자리를 함께 바꾼다."""
    def note(kind: str) -> Callable[..., Any]:
        def fake(*args: Any, **kwargs: Any) -> tuple[dict, int]:
            calls.append([kind, [a for a in args if isinstance(a, (str, dict))], {k: _plain(v) for k, v in kwargs.items()}])
            return {"success": True}, 200
        return fake

    for place in (OLD_DONE, NEW_DONE, OLD_VERDICT, NEW_VERDICT):
        monkeypatch.setattr(importlib.import_module(place), "_invalidate_shipment_asrec_caches", note("캐시 비우기"))
    monkeypatch.setattr("foms.api.cs.as_construction_push.run_manual_push", note("채널 알림"))


def twice(client: Any, monkeypatch: pytest.MonkeyPatch, story: Callable[[Scene], Any]) -> dict[str, Any]:
    """빈 DB 에서 ``story`` 를 옛 코드 · 새 코드로 한 번씩 돌려 모두 같은지 보고, 그 결과를 돌려준다."""
    calls: list = []
    _watch_outside(monkeypatch, calls)
    # AS 기록 번호의 무작위 네 글자가 아주 드물게 겹쳐, 같은 결과가 달라 보이는 일을 막는다.
    numbers = itertools.count(1)
    monkeypatch.setattr(as_log, "secrets", SimpleNamespace(token_hex=lambda size: f"{next(numbers):0{size * 2}x}"))

    def committed(_session: Any) -> None:
        calls.append(["확정"])

    # 둘이 같은 시각에서 시작한다. 화면에 분까지 적히므로 도는 사이 분이 바뀌면 달라 보인다.
    started = dt.datetime.now(dt.timezone.utc).replace(second=5)
    results = []
    event.listen(db_session.session_factory, "after_commit", committed)
    try:
        for switch in ("", SWITCH):
            _reset_database_to_fresh()
            _reset_db_derived_process_caches()
            as_tab_access.clear_cache()
            monkeypatch.setenv("FOMS_NEW_AREAS", switch)
            scene = Scene(client)
            calls.clear()
            with time_machine.travel(started):
                story(scene)
            outside = list(calls)
            results.append(_steady({"답": scene.answers, "저장": _stored_rows(), "바깥": outside}))
    finally:
        event.remove(db_session.session_factory, "after_commit", committed)
    old, new = results
    gaps = _gaps(old, new)
    assert not gaps, "\n".join(gaps[:8])
    return old


def codes(result: dict[str, Any]) -> list[int]:
    """부른 차례대로 상태 코드."""
    return [answer[2] for answer in result["답"]]


def errors(result: dict[str, Any]) -> list[str]:
    """거절한 답의 글."""
    return [answer[3]["error"] for answer in result["답"] if isinstance(answer[3], dict) and not answer[3]["success"]]


def actions(result: dict[str, Any]) -> list[str]:
    """남은 감사 기록 이름."""
    return [row["action"] for row in result["저장"]["security_logs"] if row["action"]]


def break_save(monkeypatch: pytest.MonkeyPatch, old: str, new: str, name: str) -> None:
    """저장 명령이 뜻밖의 오류를 내게 한다."""
    def boom(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("저장소가 답하지 않음")

    for place in (old, new):
        monkeypatch.setattr(importlib.import_module(place), name, boom)
