"""AS 를 붙이고 떼는 일이 옛 코드와 같은 답을 주고 같은 것을 저장하는지 본다."""

from __future__ import annotations

import copy
from typing import Any

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.ship_recommend.routes import recommend as new_routes
from foms.areas.ship_recommend.service import as_link as new_link
from foms.areas.ship_recommend.service import as_link_commit as new_commit
from foms.areas.ship_recommend.service import as_link_sync as new_sync
from foms.services.crew.assignments import assign_worker, replace_workers
from foms.services.orders.as_cycle_service import (
    complete_as_cycle,
    project_current_as_cycle,
    register_as_cycle,
    schedule_as_cycle,
)
from foms.services.shipment import as_recommendation as old_link
from foms.services.shipment import as_recommendation_commit as old_commit
from foms.services.shipment import as_recommendation_sync as old_sync
from models import InstallationWorker, Order
from tests.areas.ship_recommend.compare import TODAY, answer_of
from tests.support.session_login import login_new_user

URL = "/api/erp/shipment/as-recommendations/"
HASH = "b" * 64
COMMIT = {"old": old_commit, "new": new_commit}
LINK = {"old": old_link, "new": new_link}
SYNC = {"old": old_sync, "new": new_sync}


def _edit(order_id: int, change: Any) -> None:
    """주문 문서를 바로 고친다."""
    order = db_session.get(Order, order_id)
    document = copy.deepcopy(order.structured_data or {})
    change(document)
    order.structured_data = document
    flag_modified(order, "structured_data")
    db_session.commit()


def _visit(as_id: int, actor: int, day: str, visit_time: str | None = None) -> None:
    cycle = project_current_as_cycle(db_session.get(Order, as_id))["cycle_id"]
    schedule_as_cycle(
        db_session, order_id=as_id, visit_date=day, visit_time=visit_time, cycle_id=cycle,
        actor_user_id=actor, scope_hash=HASH, request_hash=HASH,
    )
    db_session.commit()


class Case:
    """출고 주문 하나와 AS 주문 하나. 이름은 모두 지어낸 것이다."""

    def __init__(
        self, client: Any, *, crew: int = 2, names: Any = ("가나", "다라"), as_names: Any = None,
        as_crew: bool = False, visit: tuple = (), cycle: bool = True, ship: dict | None = None,
        team: str = "CS", role: str = "STAFF", applied: bool = False,
    ) -> None:
        self.client = client.application.test_client()
        self.actor = login_new_user(self.client, "case-user", role, team)
        shipment = {} if names is None else {"construction_workers": list(names)}
        fields = {
            "status": "IN_CONSTRUCTION", "customer_name": "출고 가", "product": "장", "is_erp_order": True,
            "structured_data": {"schedule": {"construction": {"date": TODAY}}, "shipment": shipment},
        }
        self.ship = self._order(**{**fields, **(ship or {})})
        self.as_id = self._order(
            status="AS_RECEIVED", customer_name="에이 나", product="AS", is_erp_order=True,
            structured_data={"workflow": {"stage": "CS"}, "shipment": {}},
        )
        self.workers = []
        for number in range(3):
            worker = InstallationWorker(external_worker_id=f"T-{number}", display_name=f"기사{number}", is_active=True)
            db_session.add(worker)
            db_session.commit()
            self.workers.append(worker.id)
        for worker_id in self.workers[:crew]:
            assign_worker(db_session, order_id=self.ship, worker_id=worker_id)
        if as_crew:
            assign_worker(db_session, order_id=self.as_id, worker_id=self.workers[2])
        db_session.commit()
        if cycle:
            register_as_cycle(
                db_session, order_id=self.as_id, actor_user_id=self.actor, as_content="문 파손",
                received_date=TODAY, scope_hash=HASH, request_hash=HASH,
            )
            db_session.commit()
        if visit:
            _visit(self.as_id, self.actor, *visit)
        if as_names is not None:
            self.set_as_names(as_names)
        if applied:
            old_commit.apply_as_recommendation_and_commit(
                db_session, shipment_order_id=self.ship, as_order_id=self.as_id, actor_user_id=self.actor, force=True,
            )

    @staticmethod
    def _order(**fields: Any) -> int:
        order = Order(received_date=TODAY, phone="010", address="경기 어느 길 1", **fields)
        db_session.add(order)
        db_session.commit()
        return order.id

    def set_as_names(self, names: Any) -> None:
        _edit(self.as_id, lambda document: document.setdefault("shipment", {}).update(construction_workers=names))

    def set_ship_names(self, names: Any) -> None:
        _edit(self.ship, lambda document: document["shipment"].update(construction_workers=names))

    def edit_snapshot(self, change: Any) -> None:
        _edit(self.ship, lambda document: change(document["shipment"]["recommendations"]))

    def ids(self) -> dict[str, int]:
        return {"shipment_order_id": self.ship, "as_order_id": self.as_id}


def _post(name: str, **body: Any):
    """주소에 보내는 일. 본문의 ``None`` 은 그 칸을 뺀다는 뜻이다."""

    def act(case: Case, _mode: str) -> tuple:
        sent = {key: value for key, value in {**case.ids(), **body}.items() if value is not None}
        return answer_of(case.client.post(URL + name, json=sent))

    return act


APPLY_CASES = {
    "처음 붙임": ({}, {}, 200),
    "출고 이름 없음": ({"names": None, "as_names": ["마바"], "as_crew": True}, {}, 200),
    "번호도 이름도 없음": ({"names": None, "crew": 0}, {}, 200),
    "AS 이름이 같음": ({"as_names": ["가나", "다라"]}, {}, 200),
    "이름이 바뀜": ({"as_names": ["마바", "가나"]}, {}, 200),
    "같은 방문일": ({"visit": (TODAY, "10:30")}, {}, 200),
    "다른 방문일": ({"visit": ("2031-04-01",)}, {}, 409),
    "다른 방문일을 덮음": ({"visit": ("2031-04-01", "14:00"), "as_crew": True}, {"force": True}, 200),
    "다시 붙임": ({"applied": True}, {}, 200),
    "시공일 없음": ({"ship": {"structured_data": {"shipment": {}}}}, {}, 409),
    "시공일이 옛 칸에 있음": ({"ship": {"structured_data": {"shipment": []}, "scheduled_date": TODAY}}, {}, 200),
    "출고가 지워짐": ({"ship": {"status": "DELETED"}}, {}, 409),
    "출고가 AS": ({"ship": {"status": "AS_RECEIVED"}}, {}, 409),
    "회차 없음": ({"cycle": False}, {}, 409),
    "회차 번호가 다름": ({}, {"cycle_id": "없는 회차"}, 409),
    "출고 버전이 다름": ({}, {"shipment_version": 77}, 409),
    "AS 버전이 다름": ({}, {"as_version": "88"}, 409),
    "버전 글자가 숫자가 아님": ({}, {"as_version": "글자", "shipment_version": " "}, 200),
    "없는 주문": ({}, {"as_order_id": 4040}, 404),
    "같은 주문": ({}, {"as_order_id": 1}, 400),
    "본문이 모자람": ({}, {"as_order_id": None}, 400),
    "번호가 글자": ({}, {"shipment_order_id": "글자"}, 400),
    "시공팀": ({"team": "CONSTRUCTION", "role": "ADMIN"}, {}, 403),
    "권한 없음": ({"role": "VIEWER"}, {}, 403),
    "매니저": ({"role": "MANAGER"}, {}, 200),
}


@pytest.mark.parametrize("name", APPLY_CASES)
def test_apply_is_same(bench, client, name: str) -> None:
    """붙이기: 될 때와 거절될 때 모두 답과 저장한 것이 같다."""
    made, body, status = APPLY_CASES[name]
    result = bench.both(lambda: Case(client, **made), _post("apply", **body))
    assert result["answer"][0] == status


def _finish_as(case: Case) -> None:
    complete_as_cycle(
        db_session, order_id=case.as_id, actor_user_id=case.actor, completed_date=TODAY,
        cycle_id=project_current_as_cycle(db_session.get(Order, case.as_id))["cycle_id"],
        scope_hash=HASH, request_hash=HASH, allow_from=("RECEIVED", "IN_PROGRESS"),
    )
    db_session.commit()


def _change_crew(case: Case) -> None:
    replace_workers(
        db_session, order_id=case.as_id, worker_ids=[case.workers[0]], reason="시험", actor_user_id=case.actor)
    db_session.commit()


def _forget_names(case: Case) -> None:
    case.edit_snapshot(lambda rows: [rows[0].pop(key, None) for key in ("applied_names", "previous_names")])


def _move_screen_date(case: Case) -> None:
    _edit(case.as_id, lambda document: document["schedule"]["as_visit"].update(date="2031-06-06"))


def _give_link_away(case: Case) -> None:
    _edit(case.as_id, lambda document: document["schedule"]["as_visit"]["schedule_link"].update(ref_order_id=9))


def _write_crew_as_text(case: Case) -> None:
    case.edit_snapshot(lambda rows: rows[0].update(applied_crew_ids=[str(i) for i in rows[0]["applied_crew_ids"]]))


CANCEL_CASES = {
    "방문일이 없었음": ({}, None, {}, 200),
    "방문일과 작업자가 있었음": ({"visit": ("2031-04-01", "14:00"), "crew": 0}, None, {}, 200),
    "방문 시각이 없었음": ({"visit": ("2031-04-01",)}, None, {}, 200),
    "이름을 되돌림": ({"as_names": ["마바"]}, None, {}, 200),
    "이름을 손으로 바꿈": ({"as_names": ["마바"]}, lambda case: case.set_as_names(["사아"]), {}, 200),
    "옛 기록에 이름이 없음": ({}, _forget_names, {}, 200),
    "연결이 남의 것": ({}, _give_link_away, {}, 200),
    "번호가 글자로 적힘": ({}, _write_crew_as_text, {}, 200),
    "방문일을 손으로 바꿈": ({}, lambda case: _visit(case.as_id, case.actor, "2031-05-05"), {}, 200),
    "화면 방문일만 바꿈": ({}, _move_screen_date, {}, 200),
    "작업자를 손으로 바꿈": ({}, _change_crew, {}, 200),
    "완료된 AS": ({}, _finish_as, {}, 200),
    "회차 번호가 다름": ({}, None, {"cycle_id": "없는 회차"}, 200),
    "추천 번호가 맞음": ({}, None, {"recommendation_transition_id": "2"}, 200),
    "추천 번호가 다름": ({}, None, {"recommendation_transition_id": 99}, 409),
    "버전이 다름": ({}, None, {"as_version": 99}, 409),
    "기록이 없음": ({}, lambda case: case.edit_snapshot(list.clear), {}, 409),
    "시공팀": ({"team": "CONSTRUCTION", "role": "ADMIN"}, None, {}, 403),
    "본문이 모자람": ({}, None, {"shipment_order_id": None}, 400),
}


@pytest.mark.parametrize("name", CANCEL_CASES)
def test_cancel_is_same(bench, client, name: str) -> None:
    """떼기: 되돌릴 때 · 연결만 풀 때 · 거절될 때 모두 답과 저장한 것이 같다."""
    made, after, body, status = CANCEL_CASES[name]

    def prepare() -> Case:
        case = Case(client, applied=True, **made)
        if after:
            after(case)
        return case

    result = bench.both(prepare, _post("cancel", **body))
    assert result["answer"][0] == status


@pytest.mark.parametrize("name", ["apply", "cancel"])
def test_broken_save_is_same(bench, client, monkeypatch, name: str) -> None:
    """저장하다 뜻밖의 일이 나면 둘 다 되돌리고 500 을 준다."""

    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("저장 실패")

    for module in (old_link, new_link):
        monkeypatch.setattr(module, "execute_order_mutation", broken)

    def prepare() -> Case:
        case = Case(client)
        row = {"as_order_id": case.as_id, "applied_visit_date": "", "applied_crew_ids": [], "previous_visit_date": ""}
        _edit(case.ship, lambda document: document["shipment"].update(recommendations=[row]))
        return case

    result = bench.both(prepare, _post(name))
    assert result["answer"][0] == 500
    assert "rollback" in [step[0] for step in result["steps"]]


@pytest.mark.parametrize("name", ["apply", "cancel"])
def test_broken_cache_is_same(bench, client, monkeypatch, name: str) -> None:
    """저장한 뒤 캐시를 못 비워도 둘 다 됐다고 답하고 경고를 남긴다."""

    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("캐시 실패")

    def act(case: Case, mode: str) -> tuple:
        with monkeypatch.context() as patch:
            patch.setattr(COMMIT[mode]._dc, "invalidate_dashboard_families", broken)
            patch.setattr(COMMIT[mode]._asrec, "invalidate_shipment_as_recommendation_cache", broken)
            return _post(name)(case, mode)

    result = bench.both(lambda: Case(client, applied=name == "cancel"), act)
    assert result["answer"][0] == 200
    assert len([step for step in result["steps"] if step[0] == "log"]) == 2


@pytest.mark.parametrize("own_link", [True, False])
def test_detach_is_same(bench, client, own_link: bool) -> None:
    """연결만 풀기: 방문일은 두고, 남의 연결은 지우지 않는다."""

    def prepare() -> Case:
        case = Case(client, applied=True)
        if not own_link:
            _give_link_away(case)
        return case

    bench.both(
        prepare,
        lambda case, mode: COMMIT[mode].detach_as_recommendation_and_commit(
            db_session, **case.ids(), actor_user_id=case.actor, system_log_text="연결만 풀었음"
        ),
    )


@pytest.mark.parametrize("name", ["apply_as_recommendation_and_commit", "cancel_as_recommendation_and_commit"])
def test_as_screen_options_are_same(bench, client, name: str) -> None:
    """AS 탭이 넘기는 감사 글 · 캐시 까닭 · AS 이력 글도 그대로 쓴다."""
    result = bench.both(
        lambda: Case(client, as_names=["마바"], applied=name.startswith("cancel")),
        lambda case, mode: getattr(COMMIT[mode], name)(
            db_session, **case.ids(), actor_user_id=case.actor, audit_label="AS 탭에서", cache_reason="탭",
            system_log_text="이력 한 줄", change_set_id="묶음",
        ),
    )
    assert ("recommend cache", "탭") in result["steps"]


SYNC_CASES = {
    "이름이 바뀜": lambda case: case.set_ship_names(["사아"]),
    "이름을 비움": lambda case: case.set_ship_names([]),
    "그대로": lambda case: None,
    "AS 이름을 손으로 바꿈": lambda case: (case.set_ship_names(["사아"]), case.set_as_names(["자차"])),
    "연결이 남의 것": lambda case: (case.set_ship_names(["사아"]), _give_link_away(case)),
    "완료된 AS": lambda case: (case.set_ship_names(["사아"]), _finish_as(case)),
    "이름을 적지 않은 옛 기록": lambda case: (case.set_ship_names(["사아"]), _forget_names(case)),
    "이전 이름만 적힌 기록": lambda case: (
        case.set_ship_names(["사아"]),
        case.edit_snapshot(lambda rows: rows[0].update(applied_names=None, previous_names=["가나", "다라"])),
    ),
    "없는 AS 가 섞임": lambda case: (
        case.set_ship_names(["사아"]),
        case.edit_snapshot(lambda rows: rows.insert(0, {"as_order_id": 4040})),
    ),
    "번호가 이상한 기록": lambda case: case.edit_snapshot(lambda rows: rows[0].update(as_order_id="글자")),
}


@pytest.mark.parametrize("behind", [0, 1], ids=["남이 저장하지 않음", "그사이 남이 저장함"])
@pytest.mark.parametrize("name", SYNC_CASES)
def test_sync_is_same(bench, client, name: str, behind: int) -> None:
    """출고 시공자를 바꾼 뒤 붙여 둔 AS 를 맞추는 일도 같다. 남이 그사이 저장했으면 판 번호를 따라 올리지 않는다."""
    saved: list[int] = []

    def prepare() -> Case:
        case = Case(client, applied=True)
        SYNC_CASES[name](case)
        saved.append(db_session.get(Order, case.ship).mutation_version - behind)
        return case

    result = bench.both(
        prepare,
        lambda case, mode: SYNC[mode].sync_linked_as_workers(
            db_session, ship_order=db_session.get(Order, case.ship), actor_user_id=case.actor, saved_version=saved[-1]
        ),
    )
    moves = name in ("이름이 바뀜", "이름을 비움", "이전 이름만 적힌 기록", "없는 AS 가 섞임")
    changed, version = result["answer"]
    assert bool(changed) is moves
    assert version == saved[-1] + (1 if moves and not behind else 0)


def test_new_code_answers_when_switched_on(bench, client, monkeypatch) -> None:
    """스위치를 켜면 정말 새 코드가 답한다."""
    asked: list[str] = []
    real = new_routes._opt_int
    monkeypatch.setattr(new_routes, "_opt_int", lambda value: asked.append("new") or real(value))
    bench.run("old", lambda: Case(client), lambda case: _post("apply")(case, "old"))
    assert not asked
    bench.run("new", lambda: Case(client), lambda case: _post("apply")(case, "new"))
    assert asked
