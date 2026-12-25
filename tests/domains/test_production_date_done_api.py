"""날짜별 제작 완료 API(설계서 2026-12-17-split-date-production §7 · §9 · §13) — ``POST /api/orders/<id>/production/date-done``.

* 앞 날 완료 = 표시만(단계 생산 그대로 · 이벤트 ``PRODUCTION_DATE_COMPLETED``). 마지막 날 완료 = 제작 완료 길(시공 대기 ·
  ``PRODUCTION_COMPLETED`` 에 ``final_date``).
* 그 날 도면이 덜 끝나면 409 ``DATE_NOT_READY``. 안 이어진 도면은 마지막 날만 따진다(§13-2).
* 날짜 완료 취소 = 반장 · 관리자만(403 ``LEAD_REQUIRED``).
* [완료 취소](시공 대기 → 생산)가 날짜 표시를 지운다 — 고른 도면이면 그 날만, 안 고르면 모두. [수정 제작]도 고른 도면이 든 날만.
* 스위치 꺼짐 · 나눔 주문 아님 = 409 ``NOT_SPLIT``.

되돌리면 실패: 첫 날 완료에 단계가 넘어감 · 마지막 날에 안 넘어감 · 덜 끝난 날이 완료됨 · 파트 계정이 날짜 완료를 취소함 ·
완료 취소 뒤 날짜 표시가 남아 다음 날이 '이미 완료'로 보임.
"""
from __future__ import annotations

import copy

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.areas.production_base.service import complete_order as new_complete_order
from foms.areas.production_base.service import date_complete as new_date_complete
from foms.services.production import complete_order as old_complete_order
from foms.services.production import date_complete as old_date_complete
from foms.services.production.part_constants import WORK_PART_KEYS
from models import Order, OrderEvent, User
from tests.support.production_factory_seed import factory_user, put_mark
from tests.support.production_part_claim_seed import fresh, login, make_order
from tests.support.production_steps_read import answer_and_rows

FLAG = "FOMS_PRODUCTION_DATE_SPLIT_ENABLED"
PARTS = WORK_PART_KEYS  # 엣지는 보기 전용 — 완료 판정에 안 든다
D16, D17 = "2026-12-16", "2026-12-17"
U1, U2, U3 = (f"00000000-0000-4000-8000-{n:012d}" for n in range(1, 4))


@pytest.fixture(autouse=True)
def _flag_on(monkeypatch):
    monkeypatch.delenv(FLAG, raising=False)  # 기본 켜짐


@pytest.fixture
def people():
    return {"insp": factory_user("윤검수", part="inspect"), "cut": factory_user("김재단", part="cut"),
            "lead": factory_user("박반장", lead=True), "admin": factory_user("정관리", role="ADMIN", team="CS")}


def split_order():
    """6385 꼴 축소판 — 도면 0 · 1 은 12/16 제품, 도면 2 는 12/17 제품, 도면 3 은 어느 제품에도 안 이어짐."""
    seed = make_order(4)
    order = db_session.get(Order, seed.id)
    sd = copy.deepcopy(order.structured_data)
    sd["items"] = [{"uid": U1, "product_name": "붙박이장", "construction_date": D16},
                   {"uid": U2, "product_name": "신발장", "construction_date": D16},
                   {"uid": U3, "product_name": "드레스룸", "construction_date": D17}]
    for j, uids in enumerate(([U1], [U2], [U3], None)):
        if uids:
            sd["drawing_current_files"][j]["item_uids"] = uids
    sd["schedule"] = {"construction": {"date": D16}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    return seed


def _done(seed, js, who) -> None:
    for j in js:
        for part in PARTS:
            put_mark(seed, j, part, "DONE", who)


def _api(client, oid: int, day: str, done: bool = True):
    return client.post(f"/api/orders/{oid}/production/date-done", json={"date": day, "done": done})


def _table(oid: int) -> dict:
    return (fresh(oid).structured_data.get("production") or {}).get("date_done") or {}


def _events(oid: int, event_type: str) -> list[OrderEvent]:
    return db_session.query(OrderEvent).filter_by(order_id=oid, event_type=event_type).order_by(OrderEvent.id).all()


def test_first_date_keeps_production_last_date_moves_to_construction(client, people):
    seed = split_order()
    _done(seed, (0, 1), people["insp"])  # 안 이어진 도면 3 은 첫 날 완료에 안 든다(§13-2)
    login(client, people["insp"])
    ver0 = int(fresh(seed.id).mutation_version or 0)
    res = _api(client, seed.id, D16)
    body = res.get_json()
    assert res.status_code == 200 and body["success"] is True and body["error"] is None
    assert body["data"]["stage"] == "PRODUCTION" and body["data"]["final"] is False and body["data"]["changed"] is True
    assert body["data"]["date_done"][D16]["by_name"] == "윤검수" and body["data"]["date_done"][D17] is None
    order = fresh(seed.id)
    assert order.erp_stage_code == "PRODUCTION" and int(order.mutation_version or 0) == ver0 + 1
    table = _table(seed.id)
    assert set(table) == {D16} and table[D16]["source"] == "button" and table[D16]["uids"] == [U1, U2]
    assert table[D16]["keys"] == list(seed.keys[:2])
    [event] = _events(seed.id, "PRODUCTION_DATE_COMPLETED")
    assert event.payload["date"] == D16 and event.payload["uids"] == [U1, U2] and event.payload["by_name"] == "윤검수"

    again = _api(client, seed.id, D16)  # 같은 사람 다시 = 바뀜 없음
    assert again.status_code == 200 and again.get_json()["data"]["changed"] is False
    login(client, people["lead"])
    other = _api(client, seed.id, D16)
    assert other.status_code == 409 and other.get_json()["data"]["code"] == "DATE_DONE_ALREADY"
    assert other.get_json()["error"] == "그사이 윤검수가 12/16 제품 제작 완료했어요. 더 할 일은 없어요."

    _done(seed, (2, 3), people["insp"])
    login(client, people["insp"])
    res = _api(client, seed.id, D17)
    data = res.get_json()["data"]
    assert res.status_code == 200 and data["final"] is True and data["stage"] == "CONSTRUCTION"
    assert fresh(seed.id).erp_stage_code == "CONSTRUCTION"
    table = _table(seed.id)
    assert set(table) == {D16, D17} and table[D17]["source"] == "button" and table[D16]["source"] == "button"
    [completed] = _events(seed.id, "PRODUCTION_COMPLETED")
    assert completed.payload["final_date"] == D17
    assert len(_events(seed.id, "PRODUCTION_DATE_COMPLETED")) == 1  # 마지막 날은 제작 완료 이벤트 한 줄만


def test_blocked_when_that_dates_drawings_are_not_done(client, people):
    seed = split_order()
    _done(seed, (0,), people["insp"])
    put_mark(seed, 1, "cut", "DONE", people["insp"])  # 도면 1 은 재단만
    login(client, people["insp"])
    res = _api(client, seed.id, D16)
    body = res.get_json()
    assert res.status_code == 409 and body["success"] is False and body["data"]["code"] == "DATE_NOT_READY"
    assert body["error"] == "12/16 제품에 미완료가 있어요 — 조립 1장 · 검수 1장"
    assert _table(seed.id) == {}
    _done(seed, (2,), people["insp"])  # 12/17 은 제품 도면이 끝나도 안 이어진 도면 3 이 남아 막힌다(마지막 날)
    res = _api(client, seed.id, D17)
    assert res.status_code == 409 and res.get_json()["data"]["code"] == "DATE_NOT_READY"
    res = _api(client, seed.id, "2026-12-18")
    assert res.status_code == 409 and res.get_json()["data"]["code"] == "NO_DATE_GROUP"


def test_undo_lead_only(client, people):
    seed = split_order()
    _done(seed, (0, 1), people["insp"])
    login(client, people["insp"])
    assert _api(client, seed.id, D16).status_code == 200
    for who in ("cut", "insp"):
        login(client, people[who])
        res = _api(client, seed.id, D16, done=False)
        assert res.status_code == 403 and res.get_json()["data"]["code"] == "LEAD_REQUIRED"
        assert res.get_json()["error"] == "[12/16 완료 취소]는 반장이나 관리자만 할 수 있어요."
    assert set(_table(seed.id)) == {D16}
    login(client, people["cut"])
    res = _api(client, seed.id, D16)  # 재단 파트 계정은 완료도 못 한다
    assert res.status_code == 403 and res.get_json()["data"]["code"] == "LEAD_REQUIRED"
    login(client, people["lead"])
    res = _api(client, seed.id, D16, done=False)
    body = res.get_json()
    assert res.status_code == 200 and body["data"]["changed"] is True and body["data"]["date_done"][D16] is None
    assert _table(seed.id) == {} and fresh(seed.id).erp_stage_code == "PRODUCTION"
    [event] = _events(seed.id, "PRODUCTION_DATE_UNCOMPLETED")
    assert event.payload["date"] == D16
    res = _api(client, seed.id, D16, done=False)  # 지울 것 없음 = 바뀜 없음
    assert res.status_code == 200 and res.get_json()["data"]["changed"] is False


def _complete_all(client, seed, people) -> None:
    _done(seed, range(4), people["insp"])
    login(client, people["insp"])
    assert _api(client, seed.id, D16).status_code == 200
    assert _api(client, seed.id, D17).status_code == 200
    assert fresh(seed.id).erp_stage_code == "CONSTRUCTION"


def test_uncomplete_clears_all_date_marks(client, people):
    seed = split_order()
    _complete_all(client, seed, people)
    login(client, people["admin"])
    res = client.post(f"/api/orders/{seed.id}/production/uncomplete", json={})
    assert res.status_code == 200, res.get_json()
    assert fresh(seed.id).erp_stage_code == "PRODUCTION" and _table(seed.id) == {}
    [event] = _events(seed.id, "PRODUCTION_UNCOMPLETED") or _events(seed.id, "PRODUCTION_COMPLETE_REVERTED")
    assert event.payload["dates_reopened"] == [D16, D17]


def test_uncomplete_with_picked_drawing_clears_only_its_date(client, people):
    seed = split_order()
    _complete_all(client, seed, people)
    login(client, people["admin"])
    res = client.post(f"/api/orders/{seed.id}/production/uncomplete", json={"keys": [seed.keys[2]]})
    assert res.status_code == 200, res.get_json()
    assert set(_table(seed.id)) == {D16}  # 12/16 제품은 제작 끝남 그대로


def test_flag_off_or_not_split_is_409(client, people, monkeypatch):
    seed = split_order()
    _done(seed, (0, 1), people["insp"])
    login(client, people["insp"])
    monkeypatch.setenv(FLAG, "0")
    res = _api(client, seed.id, D16)
    body = res.get_json()
    assert res.status_code == 409 and body["data"]["code"] == "NOT_SPLIT"
    assert body["error"] == "날짜를 나눠 시공하는 주문이 아니에요. [제작 완료]로 끝내 주세요."
    assert _table(seed.id) == {}
    monkeypatch.delenv(FLAG)
    plain = make_order(2)  # 시공일이 나뉘지 않은 주문(대조군)
    res = _api(client, plain.id, D16)
    assert res.status_code == 409 and res.get_json()["data"]["code"] == "NOT_SPLIT"
    res = client.post(f"/api/orders/{seed.id}/production/date-done", json={"date": "12/16", "done": True})
    assert res.status_code == 400 and res.get_json()["data"]["code"] == "BAD_REQUEST"


def test_rework_clears_only_dates_of_picked_drawings(client, people):
    seed = split_order()
    _complete_all(client, seed, people)
    login(client, people["lead"])
    res = client.post(f"/api/orders/{seed.id}/production/rework", json={"reason": "문짝 흠집", "keys": [seed.keys[0]]})
    assert res.status_code == 200, res.get_json()
    assert fresh(seed.id).erp_stage_code == "PRODUCTION" and set(_table(seed.id)) == {D17}


# ── 옛 코드와 새 코드가 같은 답과 같은 줄을 남긴다 ────────────────────

def _plain(answer) -> list:
    """``[내용, 상태 코드]``. 옛 함수는 Flask 응답을, 새 함수는 dict 를 준다."""
    body, status = answer if isinstance(answer, tuple) else (answer, 200)
    return [body if isinstance(body, dict) else body.get_json(), status]


def _old_and_new(client, monkeypatch, call, modules) -> list:
    """``call(module, audits)`` 를 옛 모듈과 새 모듈로 한 번씩 부른다. 두 번 다 같은 주문에서 시작한다."""
    out = []
    with client.application.test_request_context():
        for module in modules:
            audits: list = []
            out.append((answer_and_rows(monkeypatch, lambda m=module, a=audits: call(m, a)), audits))
    return out


def _with_sd(oid: int, extra: dict) -> None:
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    for name, value in extra.items():
        sd[name] = {**sd[name], **value} if isinstance(sd.get(name), dict) else value
    order.structured_data = sd
    order.erp_stage_code = sd["workflow"]["stage"]
    flag_modified(order, "structured_data")
    db_session.commit()


HOLD = {"production": {"hold": {"active": True, "reason": "자재 기다림"}}}
OUT = {"workflow": {"stage": "CONSTRUCTION"}}
# 이름: (문서에 더할 것, 다 끝낸 도면, [(누가, 날, 완료인가, 멱등 열쇠)], 마지막 상태 코드, 거절 이름)
_DATE_CASES = {
    "앞 날 완료": ({}, (0, 1), [("insp", D16, True, None)], 200, None),
    "앞 날을 같은 사람이 두 번": ({}, (0, 1), [("insp", D16, True, None)] * 2, 200, None),
    "앞 날을 다른 사람이 또": ({}, (0, 1), [("insp", D16, True, None), ("lead", D16, True, None)], 409, "DATE_DONE_ALREADY"),
    "마지막 날까지": ({}, range(4), [("insp", D16, True, None), ("insp", D17, True, "k1")], 200, None),
    "마지막 날을 같은 열쇠로 또": ({}, range(4), [("insp", D16, True, None)] + [("insp", D17, True, "k1")] * 2, 200, None),
    "완료 취소": ({}, (0, 1), [("insp", D16, True, None), ("lead", D16, False, None)], 200, None),
    "지울 것 없는 취소": ({}, (0, 1), [("lead", D16, False, None)], 200, None),
    "반장 아닌 사람의 취소": ({}, (0, 1), [("insp", D16, True, None), ("insp", D16, False, None)], 403, "LEAD_REQUIRED"),
    "덜 끝난 도면": ({}, (0,), [("insp", D16, True, None)], 409, "DATE_NOT_READY"),
    "없는 날": ({}, (0,), [("insp", "2026-12-18", True, None)], 409, "NO_DATE_GROUP"),
    "보류": (HOLD, (0, 1), [("insp", D16, True, None)], 409, "HOLD_ACTIVE"),
    "도면 수정 중": ({"drawing_status": "RETURNED"}, (0, 1), [("insp", D16, True, None)], 409, "DRAWING_REVISING"),
    "시공 단계": (OUT, range(4), [("insp", D16, True, None)], 409, "INVALID_STAGE"),
}


@pytest.mark.parametrize("case", _DATE_CASES)
def test_new_code_finishes_a_date_the_same(client, people, monkeypatch, case):
    extra, finished, presses, status, code = _DATE_CASES[case]
    seed = split_order()
    _done(seed, finished, people["insp"])
    _with_sd(seed.id, extra)

    def call(module, audits):
        return [_plain(module.finish_date(db_session, seed.id, db_session.get(User, people[who].id), {"date": day, "done": done}, key,
                                          day=day, done=done, audit=lambda *a, **kw: audits.append(repr((a[1:], kw)))))
                for who, day, done, key in presses]

    old, new = _old_and_new(client, monkeypatch, call, (old_date_complete, new_date_complete))
    assert new == old
    body, answered = new[0][0][-1]
    assert (answered, (body.get("data") or {}).get("code")) == (status, code)


FORCE = {"admin_override": True, "override_reason": "급한 시공이라 먼저 끝냅니다"}
# 이름: (문서에 더할 것, 다 끝낸 도면, 누가, 요청 몸, 상태 코드, 거절 이름)
_COMPLETE_CASES = {
    "표시 없는 주문": ({}, (), "lead", {}, 200, None),
    "다 끝낸 주문": ({}, range(2), "lead", {}, 200, None),
    "덜 끝낸 주문": ({}, (0,), "lead", {}, 409, "STEPS_INCOMPLETE"),
    "덜 끝낸 주문을 관리자가 뚫음": ({}, (0,), "admin", FORCE, 200, None),
    "보류": (HOLD, range(2), "lead", {}, 409, "HOLD_ACTIVE"),
    "보류를 풀며 완료": (HOLD, range(2), "lead", {"release_hold": True}, 200, None),
    "반장 아닌 사람이 보류를 풀며 완료": (HOLD, range(2), "insp", {"release_hold": True}, 403, "LEAD_REQUIRED"),
    "도면 수정 중": ({"drawing_status": "RETURNED"}, range(2), "lead", {}, 409, "DRAWING_REVISING"),
    "시공 단계": (OUT, range(2), "lead", {}, 409, "INVALID_STAGE"),
    "시공 단계를 관리자가 뚫음": (OUT, range(2), "admin", FORCE, 200, None),
}


@pytest.mark.parametrize("case", _COMPLETE_CASES)
def test_new_code_completes_an_order_the_same(client, people, monkeypatch, case):
    extra, finished, who, body, status, code = _COMPLETE_CASES[case]
    seed = make_order(2)
    _done(seed, finished, people["insp"])
    _with_sd(seed.id, extra)

    def call(module, audits, order_id=seed.id):
        user = db_session.get(User, people[who].id)
        return _plain(module.complete_production(db_session, order_id, user, user.id, dict(body), None,
                                                 audit=lambda *a, **kw: audits.append(repr((a[1:], kw)))))

    modules = (old_complete_order, new_complete_order)
    old, new = _old_and_new(client, monkeypatch, call, modules)
    assert new == old
    answer, answered = new[0][0]
    assert (answered, answer.get("code")) == (status, code)
    missing = _old_and_new(client, monkeypatch, lambda m, a: call(m, a, seed.id + 999), modules)
    assert missing[0] == missing[1] and missing[1][0][0][1] == 404
