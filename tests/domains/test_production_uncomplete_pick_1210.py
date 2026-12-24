"""[완료 취소] 고르기 — 완료를 취소할 도면만 다시 연다(사장님 2026-12-10 "제품이 여러 개면 일괄 취소돼 버려 — 골라서 취소").

* 몸에 ``keys`` 가 있으면 고른 도면의 **검수만** 미정(사장님 답 "검수만 되돌리기"), 재단 · 엣지 · 조립과 안 고른 도면은 완료 그대로.
* 표시를 안 쓴 파트(손으로 켠 옛 칸 · 칸도 도면도 안 쓰고 완료된 주문 — 운영 6375 꼴)는 도면마다 완료로 풀려 적힌다(검수의 고른 도면만 빼고).
* ``keys`` 가 없으면 지금 길 그대로(도면 1장 주문 · 옛 화면 · 공장 완료 취소 단추).
* 지금 도면이 아닌 key 는 409 로 거절하고 아무것도 안 바뀐다. 공장 둘 주문은 고른 도면이 있는 공장 표지만 지운다.

되돌리면 실패: 고른 도면의 재단까지 미정이 됨 · 안 고른 도면이 미정으로 읽힘 · 검수 끝내도 [제작 완료]가 안 됨 · 틀린 key 로 단계가 바뀜.
모든 이름 · 번호는 가짜 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.api.production.part_history import UNCOMPLETE_WORD, history_word
from foms.services.orders.drawing_factory import factory_done_entry
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from foms.services.production.part_progress import parts_progress
from models import ProductionPartMark
from tests.support.production_factory_seed import factory_user, mixed_order, put_mark
from tests.support.production_part_claim_seed import events, fresh, login, make_order, step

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
