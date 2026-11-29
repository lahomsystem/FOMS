"""작업 시트에서 숨긴 주문 전체 단추의 API 도 반장 · 관리자만(사장님 2026-11-29 답 54 "서버도 막기", UI 평가 G10 의 서버 몫).

* ``POST /api/orders/<id>/production/start`` · ``…/cancel`` · ``…/hold``(걸기 · 풀기) — 반장 · 관리자만. 그 밖 생산팀(재단 · 엣지 · 조립 ·
  검수 파트 계정 · 파트도 반장도 아닌 계정 · 반장이 아닌 매니저)은 403 ``LEAD_REQUIRED`` + 단추 이름이 든 해요체 한 문장([완료 취소] ·
  [수정 제작]과 같은 꼴 · 같은 판정 ``part_access.can_revert_completed``) — 주문을 읽기 전에 막아 단계 · 버전 · 이벤트가 그대로.
* ``…/complete`` · ``…/factory-done``(``done: true``) — 반장 · 관리자 + **검수 파트 계정**(``can_complete_order``). 도면 카드 마지막 검수 뒤
  "제작 완료할까요?" · [제작 완료도 같이](D14)가 검수 파트 계정으로 같은 API 를 부른다 — 카드 길은 그대로(두 길은 요청이 같아 사람으로 가른다).
* '남은 공정' 판 [보류]도 같은 사람에게만(화면에 단추가 있는데 서버가 막지 않게).

되돌리면 실패: 재단 파트 계정이 제작 시작 · 취소 · 보류 · 제작 완료 · 공장 완료를 함 · 거절인데 무엇이 바뀜 · 반장 · 관리자가 막힘 ·
검수 파트 계정의 카드 길(제작 완료 · 공장 완료)이 막힘 · 보기만 계정 판에 [보류]가 남음. 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy

import pytest

from db import db_session
from foms.services.production.part_access import (
    CANCEL_LEAD_ONLY_MESSAGE,
    COMPLETE_LEAD_ONLY_MESSAGE,
    HOLD_LEAD_ONLY_MESSAGE,
    RELEASE_LEAD_ONLY_MESSAGE,
    START_LEAD_ONLY_MESSAGE,
    can_complete_order,
    factory_complete_lead_only_message,
)
from models import Order, OrderEvent, ProductionRun
from tests.support.production_factory_seed import factory_user, mixed_order, put_mark
from tests.support.production_home_step_panel_seed import HOME, TABLET, add_order, get_html, pane_html, seed_cut_queue, set_cookies
from tests.support.production_home_step_panel_seed import login as panel_login
from tests.support.production_part_claim_seed import login, mark

PARTS = ("cut", "edge", "assemble", "inspect")
#: 못 하게 된 생산팀 — (이름, role, 파트)
BLOCKED = (("김재단", "STAFF", "cut"), ("박엣지", "STAFF", "edge"), ("최조립", "STAFF", "assemble"), ("오파트없음", "STAFF", None),
           ("이매니저", "MANAGER", None))
#: 지금처럼 되는 사람 — (이름, role, 팀, 파트, 반장 칸)
ALLOWED = (("정관리", "ADMIN", "CS", None, None), ("박반장", "STAFF", "PRODUCTION", None, True),
           ("한검수반장", "STAFF", "PRODUCTION", "inspect", True))
F2_DONE = "[2공장 제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요."


def _snapshot(oid: int) -> dict:
    db_session.expire_all()
    row = db_session.get(Order, oid)
    runs = db_session.query(ProductionRun).filter(ProductionRun.order_id == oid).order_by(ProductionRun.id).all()
    events = db_session.query(OrderEvent).filter(OrderEvent.order_id == oid).order_by(OrderEvent.id).all()
    return {"stage": (row.erp_stage_code, row.status), "version": row.mutation_version, "sd": copy.deepcopy(row.structured_data),
            "runs": [(r.id, r.status, r.is_current) for r in runs], "events": [(e.id, e.event_type) for e in events]}


def _orders() -> dict[str, int]:
    """제작 대기 · 제작 중(공정 넷 끝 — 완료 가능) · 제작 중(보류 걸기 · 제작 시작 취소) · 보류 · 섞인 주문(2공장 장 네 파트 끝)."""
    mixed = mixed_order(3, f2=(2,))
    who = factory_user("윤검수", part="inspect")
    for part in PARTS:
        put_mark(mixed, 2, part, "DONE", who)
    return {"wait": add_order("윤봄", 2, run=False, pngs=0).id, "making": add_order("정하늘", 2, done=PARTS, pngs=0).id,
            "running": add_order("강단비", 2, pngs=0).id, "hold": add_order("서가을", 2, hold="자재 기다림", pngs=0).id, "mixed": mixed.id}


def _calls(ids: dict[str, int]):
    """(이름, 주소, 몸, 거절 글) — 작업 시트에서 숨긴 단추 길 여섯."""
    o = "/api/orders/{}/production/".format
    return (("start", o(ids["wait"]) + "start", {}, START_LEAD_ONLY_MESSAGE),
            ("cancel", o(ids["running"]) + "cancel", {"reason": ""}, CANCEL_LEAD_ONLY_MESSAGE),
            ("hold", o(ids["running"]) + "hold", {"active": True, "reason": "자재 기다림"}, HOLD_LEAD_ONLY_MESSAGE),
            ("release", o(ids["hold"]) + "hold", {"active": False, "reason": ""}, RELEASE_LEAD_ONLY_MESSAGE),
            ("complete", o(ids["making"]) + "complete", {}, COMPLETE_LEAD_ONLY_MESSAGE),
            ("factory", o(ids["mixed"]) + "factory-done", {"factory": 2, "done": True}, F2_DONE))


def _denied(resp, name: str, message: str) -> None:
    assert resp.status_code == 403, (name, resp.status_code, resp.get_json())
    if name == "factory":  # 공장 완료 길의 다른 거절과 같은 꼴
        assert resp.get_json() == {"success": False, "data": {"code": "LEAD_REQUIRED", "factory": 2}, "error": message}, name
    else:  # [완료 취소] · [수정 제작]과 같은 꼴
        assert resp.get_json() == {"success": False, "code": "LEAD_REQUIRED", "message": message}, name


# --------------------------------------------------------------------------- #
# 1. 서버 — 막힘 · 지남
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name,role,part", BLOCKED)
def test_반장도_관리자도_아닌_생산팀은_여섯_길_모두_403이고_아무것도_안_바뀐다(client, name, role, part) -> None:
    ids = _orders()
    before = {k: _snapshot(v) for k, v in ids.items()}
    login(client, factory_user(name, factory=2, role=role, part=part))
    for call, url, body, message in _calls(ids):
        _denied(client.post(url, json=body), call, message)
    assert {k: _snapshot(v) for k, v in ids.items()} == before, name


def test_검수_파트_계정은_제작_완료와_공장_완료만_지나고_나머지는_403(client) -> None:
    ids = _orders()
    login(client, factory_user("한검수", factory=2, part="inspect"))
    calls = {c[0]: c for c in _calls(ids)}
    for call in ("start", "cancel", "hold", "release"):
        _, url, body, message = calls[call]
        _denied(client.post(url, json=body), call, message)
    for call in ("complete", "factory"):
        _, url, body, _m = calls[call]
        resp = client.post(url, json=body)
        assert resp.status_code == 200, (call, resp.get_json())
    assert _snapshot(ids["making"])["stage"][0] == "CONSTRUCTION"


@pytest.mark.parametrize("name,role,team,part,lead", ALLOWED)
def test_반장과_관리자는_여섯_길을_지금처럼_한다(client, name, role, team, part, lead) -> None:
    ids = _orders()
    login(client, factory_user(name, factory=2, role=role, team=team, part=part, lead=lead))
    calls = {c[0]: c for c in _calls(ids)}
    # 보류는 건 주문을 그대로 푼다(준비물 보류 표지는 정본 보류 축이 없어 못 푼다) — 그 주문으로 [제작 시작 취소]까지
    calls["release"] = ("release", calls["hold"][1], {"active": False, "reason": ""}, "")
    for call in ("start", "complete", "factory", "hold", "release", "cancel"):
        _, url, body, _m = calls[call]
        resp = client.post(url, json=body)
        assert resp.status_code == 200, (name, call, resp.get_json())


def test_판정과_글() -> None:
    from types import SimpleNamespace

    def person(role, team, *, part=None, lead=None):
        return SimpleNamespace(id=990129, role=role, team=team, production_part=part, production_parts=None, production_lead=lead,
                               partner_org_id=None, is_active=True, name="가짜")

    assert can_complete_order(person("STAFF", "PRODUCTION", part="inspect")) is True
    assert can_complete_order(person("STAFF", "PRODUCTION", lead=True)) is True and can_complete_order(person("ADMIN", "CS")) is True
    for part in ("cut", "edge", "assemble", None):
        assert can_complete_order(person("STAFF", "PRODUCTION", part=part)) is False, part
    assert START_LEAD_ONLY_MESSAGE == "[제작 시작]은 반장이나 관리자만 할 수 있어요."
    assert CANCEL_LEAD_ONLY_MESSAGE == "[제작 시작 취소]는 반장이나 관리자만 할 수 있어요."
    assert HOLD_LEAD_ONLY_MESSAGE == "[보류]는 반장이나 관리자만 할 수 있어요."
    assert RELEASE_LEAD_ONLY_MESSAGE == "[보류 해제]는 반장이나 관리자만 할 수 있어요."
    assert COMPLETE_LEAD_ONLY_MESSAGE == "[제작 완료]는 반장이나 관리자, 검수 담당만 할 수 있어요."
    assert factory_complete_lead_only_message(2) == F2_DONE


# --------------------------------------------------------------------------- #
# 2. 카드 길 — 검수 파트 계정의 마지막 검수 뒤 "제작 완료할까요?" · "2공장 제작 완료할까요?"는 그대로
# --------------------------------------------------------------------------- #
def test_카드_길_마지막_검수_뒤_제작_완료는_검수_파트_계정도_그대로(client) -> None:
    insp = factory_user("한검수", part="inspect")
    plain = mixed_order(2, f2=())
    for j in range(2):
        for part in ("cut", "edge", "assemble"):
            put_mark(plain, j, part, "DONE", insp)
    put_mark(plain, 0, "inspect", "DONE", insp)
    # 대조군: 같은 준비가 된 주문이라도 재단 파트 계정은 제작 완료 API 가 막힌다
    login(client, factory_user("김재단", part="cut"))
    _denied(client.post(f"/api/orders/{plain.id}/production/complete", json={}), "complete", COMPLETE_LEAD_ONLY_MESSAGE)
    login(client, insp)
    assert mark(client, plain, 1, "inspect", "take", "none").status_code == 200
    data = mark(client, plain, 1, "inspect", "done", "need").get_json()["data"]
    assert data["order_ready"] == {"order_id": plain.id}  # "제작 완료할까요?" · [제작 완료도 같이]
    resp = client.post(f"/api/orders/{plain.id}/production/complete", json={})  # 창의 [제작 완료] = parts.js 같은 길
    assert resp.status_code == 200, resp.get_json()
    assert _snapshot(plain.id)["stage"][0] == "CONSTRUCTION"


def test_카드_길_섞인_주문_공장_완료도_검수_파트_계정은_그대로(client) -> None:
    insp2 = factory_user("강검수", factory=2, part="inspect")
    seed = mixed_order(3, f2=(2,))
    for j in range(3):
        for part in ("cut", "edge", "assemble"):
            put_mark(seed, j, part, "DONE", insp2)
    login(client, factory_user("강재단", factory=2, part="cut"))  # 대조군
    _denied(client.post(f"/api/orders/{seed.id}/production/factory-done", json={"factory": 2, "done": True}), "factory", F2_DONE)
    login(client, insp2)
    assert mark(client, seed, 2, "inspect", "take", "none").status_code == 200
    ready = mark(client, seed, 2, "inspect", "done", "need").get_json()["data"]["factory_ready"]
    assert ready["factory"] == 2  # "2공장 제작 완료할까요?"
    resp = client.post(f"/api/orders/{seed.id}/production/factory-done", json={"factory": 2, "done": True})
    assert resp.status_code == 200 and resp.get_json()["data"]["factory_done"]["2"], resp.get_json()


# --------------------------------------------------------------------------- #
# 3. 화면 — '남은 공정' 판 [보류]도 같은 사람에게만
# --------------------------------------------------------------------------- #
def test_남은_공정_판_보류는_반장과_관리자만(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    a, *_rest = seed_cut_queue()
    hold = 'data-tablet-sheet-action="production-hold"'
    for name, lead, want in (("최보기", False, False), ("박반장", None, True)):
        panel_login(client, name, lead=lead)
        set_cookies(client, TABLET)
        pane = pane_html(get_html(client, HOME + "?tab=steps"), a.id)
        assert "data-foms-sheet-defect-toggle" in pane, name  # [불량 알리기]는 그대로
        assert (hold in pane) is want, name
