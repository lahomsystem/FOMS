"""생산 쓰기 = 관리자 + 생산팀만, 기기 무관(설계서 2026-11-21-production-pc-viewer §13 결정 2 · §11).

CS · 회계 · 영업 · 도면 · 시공 · 출고 · 조회 전용 · 협력사는 생산 쓰기 API 여덟
(start · complete · rework · cancel · uncomplete · steps POST · defect · hold)이 403.
한 함수(``can_write_production``)를 문지기 정책 PRODUCTION_EDIT(gate) · 라우트 데코레이터 · 화면이 같이 본다.

[확인했어요](change-ack)는 개인 확인 기록이라 생산 화면을 보는 팀 모두(§13 결정 5) — ``can_ack_production_change`` 를
문지기 정책 PRODUCTION_ACK(gate) · 라우트 데코레이터 · 화면이 같이 본다. 조회 전용 · 팀 없음 · 협력사는 403.
팀 없는 직원은 2026-11-27 부터 첫 화면을 보기만 한다(설계서 옛 생산 보드 없애기 §4) — 확인은 여전히 403.
모든 이름 · 번호는 가짜 값이다.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.areas.production_base.service import part_access as new_part_access
from foms.areas.production_base.service import write_access as new_write_access
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, evaluate_policy
from foms.services.production import part_access, write_access
from foms.services.production.part_access import writable_parts
from foms.services.production.home_access import PRODUCTION_HOME_TEAMS
from foms.services.production.write_access import (
    PRODUCTION_ACK_DENIED_MESSAGE,
    PRODUCTION_WRITE_DENIED_MESSAGE,
    can_ack_production_change,
    can_write_production,
)
from foms.services.sales_commission.settings import load_settings, save_freelancer
from models import OrderEvent, PartnerOrg
from tests.support.production_access_support import (
    ACK_PATH,
    PEOPLE,
    WRITE_ENDPOINTS,
    can_ack,
    login,
    make_order,
    make_user,
    ns,
)

# --------------------------------------------------------------------------- #
# 1. 한 함수 — 쓰기 표
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_write_matrix(name, role, team, write, view):
    assert can_write_production(ns(role, team)) is write, name


def test_partner_inactive_and_anonymous_never_write():
    assert can_write_production(None) is False
    assert can_write_production(ns("ADMIN", None, is_active=False)) is False
    assert can_write_production(ns("PARTNER", "PRODUCTION", partner_org_id=7)) is False


@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_policy_gate_is_the_same_function(name, role, team, write, view):
    """문지기 정책 PRODUCTION_EDIT 가 같은 답 — MANAGER 가 팀 검사보다 먼저 지나가던 길(엔진 3단계)이 없다."""
    assert evaluate_policy(POLICY_REGISTRY["PRODUCTION_EDIT"], ns(role, team)).allowed is write, name


def test_policy_gate_points_at_write_access():
    policy = POLICY_REGISTRY["PRODUCTION_EDIT"]
    assert policy.gate == "foms.services.production.write_access:can_write_production"
    assert policy.teams == ("PRODUCTION",)


@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_part_card_writers_are_inside_write_set(name, role, team, write, view):
    """파트 카드(D53 · D55)를 쓰는 사람은 모두 생산 쓰기 사람 안에 있다 — 파트 규칙은 그 위에 얹힌다."""
    for part in (None, "cut", "edge"):
        person = ns(role, team)
        person.production_part = part
        if writable_parts(person):
            assert can_write_production(person), (name, part)


# --------------------------------------------------------------------------- #
# 2. 생산 쓰기 API 여덟 × 사람 — HTTP
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_write_api_matrix(client, name, role, team, write, view):
    """쓰는 사람은 권한 문을 지난다(상태 때문에 400 · 409 는 될 수 있다), 그 밖은 여덟 모두 403.

    생산팀 쓰는 사람은 반장으로 체크한 계정이다(공정 칸 손 체크는 반장 · 관리자만 — 설계서 2026-11-23 '승인 때 고친 것' 5).
    파트도 반장도 아닌 생산팀은 아래 :func:`test_production_account_without_lead_keeps_other_writes`."""
    user = make_user(f"pw_{name}", role, team, lead=True if team == "PRODUCTION" else None)
    login(client, user)
    order_id = make_order().id
    for path, body in WRITE_ENDPOINTS:
        resp = client.post(f"/api/orders/{order_id}/production/{path}", json=body)
        if write:
            assert resp.status_code != 403, (name, path, resp.get_json())
        else:
            assert resp.status_code == 403, (name, path, resp.status_code)
            assert resp.get_json()["success"] is False


@pytest.mark.parametrize("role", ["STAFF", "MANAGER"])
def test_production_account_without_lead_keeps_other_writes(client, role):
    """파트도 반장도 아닌 생산팀 — 공정 칸(steps) · 완료 취소 · 수정 제작(사장님 2026-11-28 "반장과 관리자만") · 제작 시작 · 제작 완료 ·
    제작 시작 취소 · 보류(2026-11-29 답 54 "서버도 막기")는 403 ``LEAD_REQUIRED``, 불량(defect)만 지금 권한 그대로 문을 지난다."""
    login(client, make_user(f"pw_nolead_{role}", role, "PRODUCTION"))
    order_id = make_order().id
    for path, body in WRITE_ENDPOINTS:
        resp = client.post(f"/api/orders/{order_id}/production/{path}", json=body)
        if path == "steps":
            assert resp.status_code == 403 and resp.get_json()["data"] == {"code": "LEAD_REQUIRED"}, resp.get_json()
        elif path == "defect":
            assert resp.status_code != 403, (role, path, resp.get_json())
        else:
            assert resp.status_code == 403 and resp.get_json()["code"] == "LEAD_REQUIRED", (role, path, resp.get_json())


def test_write_api_denied_by_route_decorator_message(app, client, monkeypatch):
    """문지기가 지나보내도(시험으로 끔) 라우트 데코레이터가 같은 함수로 막고 쉬운 글을 준다."""
    from foms.services.orders import order_mutation_policy as omp

    monkeypatch.setitem(omp.POLICY_REGISTRY, "PRODUCTION_EDIT",
                        omp.Policy("PRODUCTION_EDIT", teams="*"))
    user = make_user("pw_cs_deco", "STAFF", "CS")
    login(client, user)
    order_id = make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/steps", json={"key": "cut", "done": True})
    assert resp.status_code == 403
    assert resp.get_json() == {"success": False, "error": PRODUCTION_WRITE_DENIED_MESSAGE}


def test_partner_account_write_api_403(client):
    org = PartnerOrg(name="가짜협력사생산")
    db_session.add(org)
    db_session.commit()
    user = make_user("pw_partner", "PARTNER", None, partner_org_id=org.id)
    login(client, user)
    order_id = make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/start", json={})
    assert resp.status_code == 403


# --------------------------------------------------------------------------- #
# 3. [확인했어요](change-ack) — 보는 팀 모두(§13 결정 5), 조회 전용 · 팀 없음(보기만, §4) · 협력사는 403
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_ack_matrix_is_view_team_minus_viewer_role(name, role, team, write, view):
    want = can_ack(role, team, view)
    assert can_ack_production_change(ns(role, team)) is want, name
    assert evaluate_policy(POLICY_REGISTRY["PRODUCTION_ACK"], ns(role, team)).allowed is want, name
    if write:
        assert want, name  # 쓰는 사람은 모두 확인도 한다


def test_ack_partner_inactive_and_anonymous_refused():
    assert can_ack_production_change(None) is False
    assert can_ack_production_change(ns("STAFF", "CS", is_active=False)) is False
    assert can_ack_production_change(ns("PARTNER", "PRODUCTION", partner_org_id=7)) is False
    assert can_ack_production_change(ns("ADMIN", None, partner_org_id=7)) is False


def test_ack_policy_gate_points_at_write_access_and_view_teams():
    policy = POLICY_REGISTRY["PRODUCTION_ACK"]
    assert policy.gate == "foms.services.production.write_access:can_ack_production_change"
    assert tuple(policy.teams) == PRODUCTION_HOME_TEAMS  # 보기 팀과 같은 뜻(엔진 모듈은 home_access 를 못 읽어 글로 둔다)
    assert policy.viewer is False


def test_ack_route_is_classified_as_ack_policy():
    from foms.services.orders.order_mutation_policy import load_policy_manifest

    routes = load_policy_manifest()["routes"]
    assert routes["erp_orders_production.api_production_change_ack"]["policy_id"] == "PRODUCTION_ACK"
    for path, _body in WRITE_ENDPOINTS:  # 쓰기 여덟은 그대로 PRODUCTION_EDIT
        endpoint = {"steps": "api_production_steps"}.get(path, f"api_production_{path}")
        assert routes[f"erp_orders_production.{endpoint}"]["policy_id"] == "PRODUCTION_EDIT", path


@pytest.mark.parametrize("name,role,team,write,view", PEOPLE)
def test_ack_api_matrix(client, name, role, team, write, view):
    """보는 팀은 200 + 확인 기록 1건, 그 밖(팀 없음 — 보기만 · 조회 전용)은 403 + 기록 0."""
    user = make_user(f"pa_{name}", role, team)
    login(client, user)
    order_id = make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/{ACK_PATH}", json={})
    events = db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="PRODUCTION_CHANGE_ACK").count()
    if can_ack(role, team, view):
        assert (resp.status_code, events) == (200, 1), (name, resp.get_json())
    else:
        assert (resp.status_code, events) == (403, 0), (name, resp.status_code)
        assert resp.get_json()["success"] is False


def test_ack_api_denied_by_route_decorator_message(client, monkeypatch):
    """문지기가 지나보내도(시험으로 끔) 라우트 데코레이터가 같은 함수로 막고 쉬운 글을 준다."""
    from foms.services.orders import order_mutation_policy as omp

    monkeypatch.setitem(omp.POLICY_REGISTRY, "PRODUCTION_ACK", omp.Policy("PRODUCTION_ACK", teams="*"))
    user = make_user("pa_noteam_deco", "STAFF", None)
    login(client, user)
    order_id = make_order().id
    resp = client.post(f"/api/orders/{order_id}/production/{ACK_PATH}", json={})
    assert resp.status_code == 403
    assert resp.get_json() == {"success": False, "error": PRODUCTION_ACK_DENIED_MESSAGE}


def test_partner_account_ack_api_403(client):
    org = PartnerOrg(name="가짜협력사확인")
    db_session.add(org)
    db_session.commit()
    user = make_user("pa_partner", "PARTNER", None, partner_org_id=org.id)
    login(client, user)
    order_id = make_order().id
    assert client.post(f"/api/orders/{order_id}/production/{ACK_PATH}", json={}).status_code == 403


def _freelancer(name: str, team: str = "SALES", parts: list[str] | None = None):
    """목록에 켜진 프리랜서 계정. 영업팀만 정할 수 있어서, 다른 팀은 정한 뒤에 옮긴다."""
    user = make_user(name, "STAFF", "SALES")
    save_freelancer(db_session, user.id, {"match_name": "가짜모드", "start_month": "2020-01", "tax_type": "NONE", "active": True},
                    base_version=load_settings(db_session)[0], actor_user_id=None)
    user.team, user.production_parts, user.production_part = team, parts, parts and parts[0]
    db_session.commit()
    return user


def test_new_part_view_mode_is_the_same(app):
    """새 코드는 켜진 프리랜서 · 반장 · 파트 계정 · 꺼진 계정까지 요청 안에서 옛 코드와 같은 보기 모드를 준다."""
    freelancer = _freelancer("mode_freelancer")
    people = [None, freelancer]
    for _name, role, team, _write, _view in PEOPLE:
        for more in ({}, {"is_active": False}, {"partner_org_id": 7}):
            for lead, parts in ((None, None), (True, None), (None, ["cut"]), (True, ["cut", "inspect"])):
                person = ns(role, team, **more)
                person.production_lead, person.production_parts, person.production_part = lead, parts, parts and parts[0]
                people.append(person)
    seen = set()
    with app.test_request_context("/"):
        for person in people:
            old = part_access.part_view_mode(person)
            assert new_part_access.part_view_mode(person) == old, person
            assert new_part_access.writable_parts(person) == writable_parts(person), person
            seen.add(old)
        assert new_part_access.part_view_mode(freelancer) == "none"
    assert seen == {"admin", "sub", "part", "readonly", "none"}


def test_new_permission_answers_are_the_same(app):
    """권한을 묻는 새 함수는 역할 · 팀 · 반장 · 맡은 공정 · 공장 · 꺼진 계정 · 협력사를 어떻게 섞어도 옛 함수와 같은 답을 준다."""
    ask = {"part": ("is_part_admin", "part_account_parts", "is_production_lead", "own_parts", "can_override_marks", "can_revert_completed",
                    "can_complete_order", "steps_locked_for", "user_factory", "writable_factories"),
           "sheet": ("can_write_sheet", "can_finish_factory"), "write": ("can_write_production", "can_ack_production_change")}
    roles = [(role, team) for _name, role, team, _write, _view in PEOPLE] + [(" viewer ", "PRODUCTION"), (" admin ", None), (None, "PRODUCTION")]
    people = [None, _freelancer("ask_freelancer", "PRODUCTION", ["cut", "inspect"])]
    for role, team in roles:
        for more in ({}, {"is_active": False}, {"partner_org_id": 7}):
            for lead, parts, factory in ((None, None, None), (True, None, 2), (None, ["cut"], 2), (None, ["inspect"], 1), (None, ["edge"], 1)):
                people.append(ns(role, team, **more))
                vars(people[-1]).update(production_lead=lead, production_parts=parts, production_part=parts and parts[0], production_factory=factory)
    seen = {}
    with app.test_request_context("/"):
        for person in people:
            for names, old, new, extra in ((ask["part"], part_access, new_part_access, [()]), (ask["write"], write_access, new_write_access, [()]),
                                           (ask["sheet"], part_access, new_part_access, [(1,), (2,), (3,), (None,)])):
                for name in names:
                    for args in extra:
                        answer = getattr(old, name)(person, *args)
                        assert getattr(new, name)(person, *args) == answer, (name, person, args)
                        seen.setdefault(name, set()).add(answer)
            old_lock, new_lock = part_access.steps_lock(person), new_part_access.steps_lock(person)
            assert (new_lock and vars(new_lock)) == (old_lock and vars(old_lock)), person
    assert all(len(answers) > 1 for answers in seen.values()), seen
