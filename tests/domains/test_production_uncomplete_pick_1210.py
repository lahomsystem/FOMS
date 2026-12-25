"""[완료 취소] 고르기 — 완료를 취소할 도면만 다시 연다(사장님 2026-12-10 "제품이 여러 개면 일괄 취소돼 버려 — 골라서 취소").

* 몸에 ``keys`` 가 있으면 고른 도면의 **검수만** 미정(사장님 답 "검수만 되돌리기"), 재단 · 엣지 · 조립과 안 고른 도면은 완료 그대로.
* 표시를 안 쓴 파트(손으로 켠 옛 칸 · 칸도 도면도 안 쓰고 완료된 주문 — 운영 6375 꼴)는 도면마다 완료로 풀려 적힌다(검수의 고른 도면만 빼고).
* ``keys`` 가 없으면 지금 길 그대로(도면 1장 주문 · 옛 화면 · 공장 완료 취소 단추).
* 지금 도면이 아닌 key 는 409 로 거절하고 아무것도 안 바뀐다. 공장 둘 주문은 고른 도면이 있는 공장 표지만 지운다.

되돌리면 실패: 고른 도면의 재단까지 미정이 됨 · 안 고른 도면이 미정으로 읽힘 · 검수 끝내도 [제작 완료]가 안 됨 · 틀린 key 로 단계가 바뀜.
모든 이름 · 번호는 가짜 값이다.
"""
from __future__ import annotations

import json
import re

import pytest

from db import db_session
from foms.api.production import orders as old_api
from foms.api.production.part_history import UNCOMPLETE_WORD, history_word
from foms.areas.production_steps.routes import rework, start, steps, uncomplete
from foms.services.orders.drawing_factory import factory_done_entry
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from foms.services.production.part_progress import parts_progress
from models import (
    DomainSideEffectOutbox,
    Notification,
    Order,
    OrderEvent,
    OrderMutationReceipt,
    ProductionPartMark,
    ProductionRun,
    SecurityLog,
)
from tests.support.confirm_seed import confirmed_drawing_sd
from tests.support.production_factory_seed import factory_user, mixed_order, put_mark
from tests.support.production_part_claim_seed import (
    current_runs,
    events,
    fresh,
    login,
    make_order,
    patch_sd,
    step,
)
from tests.support.quest_seed import confirm_quest_completed, confirm_quest_open

PARTS = PRODUCTION_PART_KEYS


@pytest.fixture
def people():
    return {"lead": factory_user("박반장", lead=True), "admin": factory_user("정관리", role="ADMIN", team="CS"),
            "cut": factory_user("김재단", part="cut")}


def _complete(client, oid: int):
    return client.post(f"/api/orders/{oid}/production/complete", json={})


def _uncomplete(client, oid: int, **body):
    return client.post(f"/api/orders/{oid}/production/uncomplete", json=body)


def _states(seed) -> dict:
    db_session.expire_all()
    rows = db_session.query(ProductionPartMark).filter_by(order_id=seed.id).all()
    return {(seed.keys.index(r.drawing_key), r.part): r.state for r in rows}


def _marks(oid: int) -> list:
    db_session.expire_all()
    return db_session.query(ProductionPartMark).filter_by(order_id=oid).all()


def test_고른_도면만_검수가_미정이고_나머지는_완료_그대로(client, people) -> None:
    login(client, people["lead"])
    seed = make_order(2, steps_done=PARTS)
    for j in range(2):
        for part in PARTS:
            put_mark(seed, j, part, "DONE", people["cut"])
    assert _complete(client, seed.id).status_code == 200

    resp = _uncomplete(client, seed.id, keys=[seed.keys[1]])
    assert resp.status_code == 200, resp.get_json()
    assert resp.get_json()["message"] == "도면 1장의 완료를 취소했어요. 검수만 다시 해요."
    states = _states(seed)
    assert states.pop((1, "inspect")) == "NONE"
    assert set(states.values()) == {"DONE"} and len(states) == 7
    marked = [e.payload for e in events(seed.id, "PRODUCTION_PART_MARKED") if e.payload.get("action") == "uncomplete"]
    assert [(p["key"], p["part"], p["from"], p["to"]) for p in marked] == [(seed.keys[1], "inspect", "DONE", "NONE")]
    assert history_word(marked[0]) == UNCOMPLETE_WORD

    order = fresh(seed.id)
    assert (order.erp_stage_code, order.status) == ("PRODUCTION", "PRODUCTION")
    assert [step(seed.id, p)["done"] for p in PARTS] == [True, True, True, False]  # 검수 칸만 꺼짐
    progress = parts_progress(order.structured_data, _marks(seed.id))
    assert {p: v["done_n"] for p, v in progress.items()} == {"cut": 2, "edge": 2, "assemble": 2, "inspect": 1}


def test_칸도_도면도_안_쓰고_완료된_주문도_고른_도면만_다시_열린다(client, people) -> None:
    """운영 6375 꼴 — 표시 줄 0 · 공정 칸 0 으로 완료된 두 장 주문. 전에는 완료 취소하면 두 장 모두 미정으로 보였다."""
    login(client, people["lead"])
    seed = make_order(2)
    assert _complete(client, seed.id).status_code == 200
    assert _uncomplete(client, seed.id, keys=[seed.keys[0]]).status_code == 200
    states = _states(seed)
    assert (0, "inspect") not in states  # 고른 도면 검수는 줄이 없다(= 미정)
    assert states == {**{(1, p): "DONE" for p in PARTS}, **{(0, p): "DONE" for p in PARTS[:3]}}
    # 검수 한 장만 끝내면 다시 제작 완료된다
    put_mark(seed, 0, "inspect", "DONE", people["cut"])
    assert _complete(client, seed.id).status_code == 200


def test_keys_가_없으면_지금_길_그대로(client, people) -> None:
    login(client, people["lead"])
    seed = make_order(2)
    assert _complete(client, seed.id).status_code == 200
    resp = _uncomplete(client, seed.id)
    assert resp.status_code == 200 and resp.get_json()["message"] == "완료를 취소했어요. (제작 중 복귀)"
    assert _marks(seed.id) == []


def test_지금_도면이_아닌_key_는_거절하고_아무것도_안_바뀐다(client, people) -> None:
    login(client, people["lead"])
    seed = make_order(2)
    assert _complete(client, seed.id).status_code == 200
    version = fresh(seed.id).mutation_version
    resp = _uncomplete(client, seed.id, keys=["없는/도면.png"])
    assert resp.status_code == 409 and resp.get_json()["code"] == "DRAWING_NOT_CURRENT"
    order = fresh(seed.id)
    assert (order.erp_stage_code, order.mutation_version) == ("CONSTRUCTION", version) and _marks(seed.id) == []


def test_공장_둘_주문은_고른_도면이_있는_공장_표지만_지운다(client, people) -> None:
    login(client, people["admin"])
    seed = mixed_order(4, f2=(2, 3))
    assert _complete(client, seed.id).status_code == 200
    sd = fresh(seed.id).structured_data
    assert factory_done_entry(sd, 1) and factory_done_entry(sd, 2)
    assert _uncomplete(client, seed.id, keys=[seed.keys[3]]).status_code == 200
    sd = fresh(seed.id).structured_data
    assert factory_done_entry(sd, 1) is not None and factory_done_entry(sd, 2) is None


# ── 옛 코드와 새 코드(foms/areas/production_steps)가 같은 요청에 같은 답을 하고 같은 것을 남기는지 ──
_NEW_VIEWS = {**rework.NEW_VIEWS, **start.NEW_VIEWS, **steps.NEW_VIEWS, **uncomplete.NEW_VIEWS}
_FORCE = {"admin_override": True, "override_reason": "가짜 까닭"}
_HOLD = {"active": True, "reason": "가짜 보류"}
_SAVED = (OrderEvent, ProductionRun, ProductionPartMark, Notification, SecurityLog, DomainSideEffectOutbox, OrderMutationReceipt)


class _Play:
    """요청을 차례로 보내며 답과 그때의 주문을 적는다."""

    def __init__(self, client, people) -> None:
        self.client, self.people, self.log, self.orders = client, people, [], []
        self.before = {table: {row.id for row in db_session.query(table.id)} for table in _SAVED}

    def order(self, n: int = 1, *, stage: str = "PRODUCTION", status: str | None = None, run: bool = False, seed=None, **sd):
        """단계가 ``stage`` 인 주문. 더 줄 것은 주문 문서에 얹는다."""
        seed = seed or make_order(n, run=run, extra={**sd, "workflow": {"stage": stage}})
        order = db_session.get(Order, seed.id)
        order.erp_stage_code, order.status = stage, status or stage
        db_session.commit()
        self.orders.append(seed)
        return seed

    def send(self, who: str, seed, path: str, body, want: int, *, key: str | None = None) -> None:
        """요청 하나를 보낸다. ``want`` 는 답 번호라, 두 코드가 함께 틀려도 드러난다."""
        login(self.client, self.people[who])
        oid = getattr(seed, "id", seed)
        headers = {"Idempotency-Key": f"{key}-{oid}"} if key else {}
        answer = self.client.post(f"/api/orders/{oid}/production/{path}", json=body, headers=headers)
        assert answer.status_code == want, (path, body, answer.get_json())
        order = fresh(oid)
        kept = order and [order.status, order.erp_stage_code, order.mutation_version, order.structured_data]
        self.log.append([path, who, answer.status_code, answer.get_json(), kept])

    def result(self) -> str:
        """적은 것과 새로 남은 줄. 시각과 새로 매긴 번호는 가린다."""
        rows = {table.__tablename__: [
            {c.name: getattr(row, c.name) for c in table.__table__.columns
             if c.name != "id" and not c.name.endswith(("_at", "_hash")) and c.name != "timestamp"}
            for row in db_session.query(table).order_by(table.created_at if table is ProductionRun else table.id)  # 회차 번호는 무작위다
            if row.id not in self.before[table]] for table in _SAVED}
        text = json.dumps([self.log, rows], ensure_ascii=False, sort_keys=True, default=str)
        text = re.sub(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32,64}\b", "번호", text)
        for at, seed in enumerate(self.orders):
            text = re.sub(rf"(?<!\d){seed.id}(?!\d)", str(7100 + at), text)
            for key in seed.keys:
                text = text.replace(key.split("/")[0] + "/", f"도면{at}/").replace(key.split("/")[0] + "-", f"도면{at}-")
        first = min(set(row.id for row in db_session.query(OrderEvent.id)) - self.before[OrderEvent], default=0)
        text = re.sub(r'((?:event_id": |NOTIFICATION:))(\d+)', lambda m: f"{m[1]}{int(m[2]) - first}", text)
        text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?", "때", text)
        return re.sub(r'"(\w*(?:receipt|notification)_id)": \d+', r'"\1": 0', text)


def _common_refusals(play: _Play, path: str, stage: str) -> None:
    """네 주소가 함께 거절하는 것. 없는 주문 · 지운 주문 · 권한 · 읽을 수 없는 본문 · 사유 없는 관리자 강제 진행."""
    seed, gone = play.order(stage=stage), play.order(stage=stage, status="DELETED")
    body = {"key": "cut", "done": True} if path == "steps" else {}
    play.send("admin", 99999999, path, body, 404)
    play.send("admin", gone, path, body, 404)
    play.send("cut", seed, path, body, 403)
    play.send("sales", seed, path, body, 403)
    play.send("admin", seed, path, [1], 500)
    if path != "steps":
        play.send("admin", seed, path, {"admin_override": [True]}, 400)
        play.send("admin", seed, path, {"admin_override": True}, 422)
        play.send("lead", seed, path, _FORCE, 403)


def _start_waiting(play: _Play) -> None:
    _common_refusals(play, "start", "PRODUCTION")
    seed = play.order()
    patch_sd(seed.id, hold=_HOLD)
    play.send("lead", seed, "start", {}, 409)
    play.send("lead", seed, "start", {"release_hold": True}, 200, key="s")
    play.send("lead", seed, "start", {"release_hold": True}, 200, key="s")
    play.send("lead", seed, "start", {"release_hold": False}, 409, key="s")
    play.send("admin", seed, "start", _FORCE, 409)  # 이미 제작 중이면 관리자도 못 한다
    assert current_runs(seed.id) == 1
    fixing = play.order(drawing_status="RETURNED")
    patch_sd(fixing.id, hold=_HOLD)
    play.send("lead", fixing, "start", {"release_hold": True}, 409)
    play.send("admin", fixing, "start", _FORCE, 200)
    play.send("lead", play.order(stage="CONSTRUCTION"), "start", {}, 409)


def _start_from_confirm(play: _Play) -> None:
    done, ready = [confirm_quest_completed()], confirmed_drawing_sd()
    seed = play.order(stage="CONFIRM", **{**ready, "quests": done})
    play.send("lead", seed, "start", {}, 200, key="s")
    play.send("lead", seed, "start", {}, 200, key="s")
    play.send("lead", seed, "start", {"release_hold": True}, 409, key="s")
    not_final = {**ready, "drawing_transfer_history": ready["drawing_transfer_history"][:2]}
    for sd in ({**ready}, {**ready, "quests": [confirm_quest_open()]}, {"quests": done},
               {**ready, "drawing_status": "RETURNED", "quests": done}, {**not_final, "quests": done}):
        blocked = play.order(stage="CONFIRM", **sd)
        play.send("lead", blocked, "start", {}, 409)
        play.send("admin", blocked, "start", _FORCE, 200)
    held = play.order(stage="CONFIRM", **{**ready, "quests": done})
    patch_sd(held.id, hold=_HOLD)
    play.send("lead", held, "start", {}, 409)
    play.send("lead", held, "start", {"release_hold": True}, 200)
    early = play.order(stage="DRAWING")
    play.send("lead", early, "start", {}, 409)
    play.send("admin", early, "start", _FORCE, 200)


def _rework(play: _Play) -> None:
    _common_refusals(play, "rework", "CONSTRUCTION")
    seed = play.order(2, stage="CONSTRUCTION")
    patch_sd(seed.id, hold=_HOLD)
    play.send("lead", seed, "rework", {"keys": [seed.keys[0]]}, 409)
    play.send("lead", seed, "rework", {"release_hold": True}, 400)  # 방금 푼 보류도 되돌아온다
    assert fresh(seed.id).structured_data["production"]["hold"]["active"] is True
    play.send("lead", seed, "rework", {"release_hold": True, "keys": ["없는/도면.png"]}, 409)
    play.send("lead", seed, "rework", {"release_hold": True, "reason": " 가짜 치수 ", "keys": [seed.keys[0]]}, 200)
    play.send("lead", seed, "rework", {"keys": [seed.keys[0]]}, 409)
    play.send("admin", seed, "rework", {**_FORCE, "keys": [seed.keys[1]]}, 200)
    plain = play.order(0, stage="CONSTRUCTION")
    play.send("lead", plain, "rework", {"steps": ["없는 공정"]}, 400)
    play.send("lead", plain, "rework", {"steps": ["cut", "inspect"], "reason": 3}, 200)
    fixing = play.order(stage="CONSTRUCTION", drawing_status="RETURNED")
    play.send("lead", fixing, "rework", {"keys": [fixing.keys[0]]}, 409)
    play.send("admin", fixing, "rework", {**_FORCE, "keys": [fixing.keys[0]]}, 200)
    again = play.order(stage="CONSTRUCTION", remake={"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": "RECEIVED"}]})
    play.send("admin", again, "rework", {**_FORCE, "keys": [again.keys[0]]}, 409)
    service = play.order(stage="CONSTRUCTION", status="AS_RECEIVED")
    play.send("lead", service, "rework", {"keys": [service.keys[0]]}, 200)
    assert fresh(service.id).status == "AS_RECEIVED"


def _uncomplete_flow(play: _Play) -> None:
    _common_refusals(play, "uncomplete", "CONSTRUCTION")
    whole, part = play.order(2, stage="CONSTRUCTION"), play.order(2, stage="CONSTRUCTION")
    patch_sd(whole.id, hold=_HOLD)
    play.send("lead", whole, "uncomplete", {}, 200, key="u")
    play.send("lead", whole, "uncomplete", {}, 200, key="u")
    play.send("lead", whole, "uncomplete", {"factories": [1]}, 409, key="u")
    play.send("lead", whole, "uncomplete", {}, 409)
    play.send("admin", whole, "uncomplete", _FORCE, 200)
    play.send("lead", part, "uncomplete", {"keys": ["없는/도면.png"]}, 409)
    play.send("admin", part, "uncomplete", {**_FORCE, "keys": ["없는/도면.png"]}, 409)
    play.send("lead", part, "uncomplete", {"keys": [part.keys[1]]}, 200)
    split = play.order(stage="CONSTRUCTION", seed=mixed_order(1, f2=()))  # 칸은 시공인데 문서는 생산이라 단계 엔진이 거절한다
    play.send("admin", split, "uncomplete", {}, 409)
    factories = play.order(stage="CONSTRUCTION", seed=mixed_order(4, f2=(2, 3), extra={"workflow": {"stage": "CONSTRUCTION"}}))
    play.send("lead", factories, "uncomplete", {"keys": [factories.keys[3]]}, 403)
    play.send("admin", factories, "uncomplete", {"factories": [2]}, 200)


def _steps_flow(play: _Play) -> None:
    _common_refusals(play, "steps", "PRODUCTION")
    seed = play.order(0, run=True)
    play.send("mate", seed, "steps", {"key": "cut", "done": True}, 403)
    for body, want in (({"key": "cut", "done": True}, 200), ({"key": "cut", "done": False}, 200), ({"key": "edge", "done": True}, 403),
                       ({"key": "없음", "done": True}, 400), ({"key": "cut", "done": "yes"}, 400), ({}, 400)):
        play.send("lead", seed, "steps", body, want)
    play.send("lead", seed, "steps", {"key": "inspect", "done": True}, 200, key="p")
    play.send("lead", seed, "steps", {"key": "inspect", "done": True}, 500, key="p")
    play.send("lead", seed, "steps", {"key": "inspect", "done": False}, 409, key="p")
    play.send("lead", play.order(2, run=True), "steps", {"key": "cut", "done": True}, 409)
    patch_sd(seed.id, hold=_HOLD)
    play.send("lead", seed, "steps", {"key": "assemble", "done": True}, 409)
    other = play.order(seed=mixed_order(2, f2=(0, 1), run=True))
    play.send("lead", other, "steps", {"key": "cut", "done": True}, 403)


@pytest.mark.parametrize("flow", [_start_waiting, _start_from_confirm, _rework, _uncomplete_flow, _steps_flow])
def test_new_code_answers_and_stores_the_same(client, people, monkeypatch, flow) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_FLOOR_ALARM", "1")
    people |= {"sales": factory_user("한영업", team="SALES"), "mate": factory_user("오동료")}
    # 주문 번호가 커야 답 속의 다른 숫자와 헷갈리지 않게 가릴 수 있다.
    db_session.add(Order(id=71000000, received_date="2026-01-01", customer_name="빈자리", phone="010-0000-0000",
                         address="가짜시", product="가짜장", status="DELETED"))
    db_session.commit()
    results = []
    for views in ({name: getattr(old_api, name.split(".")[1]) for name in _NEW_VIEWS}, _NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        play = _Play(client, people)
        flow(play)
        results.append(json.loads(play.result()))
    assert results[0] == results[1]
