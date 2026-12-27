"""권한 표 · 기준값 · 자동 할 일을 나눈 새 코드가 옛 코드와 같은 답을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import dataclasses
import datetime
import itertools
import json
import os
from types import SimpleNamespace
from typing import Any

import pytest
from flask import Flask, g, jsonify

from foms.areas.order_rules.service import (
    auto_tasks,
    flag_permissions,
    permissions,
    policy,
    policy_constants,
    policy_data,
    policy_request,
)
from foms.areas.order_save.routes import policy_guard
from foms.services.orders import (
    erp_policy_constants,
    erp_policy_data_access,
    erp_policy_permissions,
    erp_policy_tasks,
    order_flag_permissions,
)
from foms.services.orders import order_mutation_policy as old_policy
from tests.support.new_names import find, name_in

ROLES = ("ADMIN", "MANAGER", "STAFF", "VIEWER", "FREELANCER", "", None, "staff")
TEAMS = ("CS", "SALES", "DRAWING", "PRODUCTION", "CONSTRUCTION", "SHIPMENT", "MEASURE", "ACCOUNTING", "HAUDPLUS",
         "LAHOM", " 라홈팀 ", "하우드팀", "cs", "", None)
TODAY = datetime.datetime(2026, 12, 16, 9, 0)


def person(role: Any, team: Any, number: int = 7, active: bool = True, name: str = "작업자") -> SimpleNamespace:
    return SimpleNamespace(id=number, role=role, team=team, is_active=active, name=name, username="worker", is_authenticated=True)


PEOPLE = [None, person("STAFF", "CS", active=False), person("ADMIN", None, active=False),
          *(person(role, team) for role, team in itertools.product(ROLES, TEAMS)),
          *(person(role, team, name="프리랜서") for role, team in itertools.product(("STAFF", "MANAGER", "ADMIN"), ("SALES", "MEASURE", "CS"))),
          person("PARTNER", "PARTNER")]


@pytest.fixture(autouse=True)
def no_database(monkeypatch: pytest.MonkeyPatch) -> None:
    """DB 를 읽는 판정은 이름만 보는 것으로 바꾼다. 옛 코드가 기억해 둔 함수도 비운다."""
    monkeypatch.setattr(old_policy, "_GATE_CACHE", {})
    monkeypatch.setattr("foms.services.sales_commission.settings.is_freelancer", lambda _db, who: who.name == "프리랜서")
    monkeypatch.setattr("foms.services.auth.freelancer_orders.freelancer_can_read_order",
                        lambda who, order: order is not None and order.manager_name == who.name)
    monkeypatch.setattr("foms.web.auth.get_user_by_id", lambda number: None)
    monkeypatch.setattr(policy_guard, "get_user_by_id", lambda number: None)


def tried(call: Any, *args: Any, **named: Any) -> Any:
    """답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
    try:
        answer = call(*args, **named)
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        return type(error).__name__, str(error)
    if isinstance(answer, list) and answer and dataclasses.is_dataclass(answer[0]):
        return [dataclasses.asdict(one) for one in answer]
    return dataclasses.asdict(answer) if dataclasses.is_dataclass(answer) else answer


def test_policy_table_is_the_same() -> None:
    old = {name: dataclasses.asdict(one) for name, one in old_policy.POLICY_REGISTRY.items()}
    new = {name: dataclasses.asdict(one) for name, one in policy.POLICY_REGISTRY.items()}
    assert list(old) == list(new)
    assert old == new


@pytest.mark.parametrize("name", list(old_policy.POLICY_REGISTRY))
def test_every_policy_gives_the_same_answer_to_everyone(name: str) -> None:
    allowed = set()
    for who, active in itertools.product(PEOPLE, (None, [], [7], [8])):
        old = tried(old_policy.evaluate_policy, old_policy.POLICY_REGISTRY[name], who, active_assignee_ids=active)
        assert old == tried(policy.evaluate_policy, policy.POLICY_REGISTRY[name], who, active_assignee_ids=active), (who, active)
        assert tried(old_policy.user_can, name, who, active_assignee_ids=active) == \
            tried(policy_request.user_can, name, who, active_assignee_ids=active)
        allowed.add(old["allowed"] if isinstance(old, dict) else old)
    assert allowed == {True, False} or name == "ACCOUNT_ANON", allowed


@pytest.mark.parametrize("name", list(old_policy.POLICY_REGISTRY))
def test_the_screen_hides_the_same_buttons(name: str) -> None:
    """화면이 버튼을 감출지 묻는 함수는 지금 요청의 사용자로 같은 답을 낸다."""
    app = Flask("screen")
    for who in PEOPLE:
        with app.test_request_context("/"):
            g.current_user = who
            assert old_policy._template_policy_can(name) == policy_guard._template_policy_can(name), (name, who)


def test_named_gates_and_unknown_policy() -> None:
    gates = {one.gate for one in old_policy.POLICY_REGISTRY.values() if getattr(one, "gate", None)}
    for spec in gates | {"없는.모듈:이름", "foms.services.orders.assignment:없음"}:
        old, new = tried(old_policy._resolve_gate, spec), tried(policy._resolve_gate, spec)
        assert old == new
    assert tried(old_policy.user_can, "없는 정책", PEOPLE[5]) == tried(policy_request.user_can, "없는 정책", PEOPLE[5])


def test_files_are_the_same() -> None:
    for name in ("_POLICY_PATH", "_TEMPLATES_PATH", "_QUEST_TEMPLATES_PATH"):
        assert os.path.realpath(getattr(erp_policy_constants, name)) == os.path.realpath(find(policy_constants, name))
    assert os.path.realpath(old_policy._MANIFEST_PATH) == os.path.realpath(policy_request._MANIFEST_PATH)
    assert old_policy.load_policy_manifest() == policy_request.load_policy_manifest()


@pytest.mark.parametrize("name,path", [("get_policy", "_POLICY_PATH"), ("get_task_templates", "_TEMPLATES_PATH"),
                                       ("get_quest_templates", "_QUEST_TEMPLATES_PATH")])
@pytest.mark.parametrize("text", [None, "{}", "[]", "깨짐", '{"rules": {"blueprint_sla_hours": 5}, "stages": {}, "version": 9}',
                                  '{"automation": null, "templates": {"RECEIVED": []}}'])
def test_reading_the_files(name: str, path: str, text: str | None, tmp_path: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """파일이 없거나 깨졌거나 칸이 빠졌을 때, 파일이 바뀌었을 때도 같은 값을 준다."""
    assert getattr(erp_policy_data_access, name)() == getattr(policy_data, name)()
    file = tmp_path / "one.json"
    for module in (erp_policy_data_access, policy_data):
        monkeypatch.setattr(module, name_in(module, path), str(file))
        monkeypatch.setattr(module, "_CACHE", dict.fromkeys(module._CACHE))
    if text is not None:
        file.write_text(text, encoding="utf-8")
    first = tried(getattr(erp_policy_data_access, name))
    assert first == tried(getattr(policy_data, name))
    file.write_text(json.dumps({"rules": {"x": 1}, "stages": {"y": 2}, "templates": {"z": 3}}), encoding="utf-8")
    os.utime(file, (1_900_000_000, 1_900_000_000))
    second = tried(getattr(erp_policy_data_access, name))
    assert second == tried(getattr(policy_data, name))
    assert second != first


def test_flag_and_team_permissions() -> None:
    orders = [SimpleNamespace(id=1, structured_data=data, manager_name="작업자", is_erp_order=True) for data in (
        None, {}, {"assignments": {"sales_assignee_user_ids": [7, "8", "x", None], "drawing_assignee_user_ids": ["7"]}},
        {"drawing_assignee_user_ids": [7]}, {"drawing_assignees": [{"id": "7"}, {"user_id": 8}, "이상"]},
        {"assignments": {"sales_assignee_user_ids": "7", "drawing_assignee_user_ids": None}},
        {"orderer": {"name": "하우드"}}, {"orderer": {"name": "라홈"}})]
    seen: dict[str, set[Any]] = {}
    for who in PEOPLE:
        for name in ("can_toggle_order_flags", "can_toggle_factory2_flag"):
            answer = tried(getattr(order_flag_permissions, name), who)
            assert answer == tried(getattr(flag_permissions, name), who), (name, who)
            seen.setdefault(name, set()).add(answer)
        for name in ("is_drawing_team_member", "can_set_sheet_factory"):
            assert tried(getattr(erp_policy_permissions, name), who) == tried(getattr(permissions, name), who)
        for order in orders:
            for name in ("is_partner_order_cs_staff", "is_drawing_workbench_participant", "can_transfer_drawing"):
                answer = tried(getattr(erp_policy_permissions, name), who, order)
                assert answer == tried(getattr(permissions, name), who, order), (name, who, order)
                seen.setdefault(name, set()).add(answer)
            for domain in ("SALES_DOMAIN", "DRAWING_DOMAIN", "없음"):
                assert tried(erp_policy_permissions.get_assignee_ids, order, domain) == tried(permissions.get_assignee_ids, order, domain)
                for more in itertools.product((False, True), (None, "급해서")):
                    assert tried(erp_policy_permissions.can_modify_domain, who, order, domain, *more) == \
                        tried(permissions.can_modify_domain, who, order, domain, *more)
    assert {True, False} <= seen["can_toggle_order_flags"] and {True, False} <= seen["can_toggle_factory2_flag"]


def order_data() -> list[Any]:
    """긴급 · 단계 · 날짜를 섞은 주문 자료. 날짜는 오늘에서 며칠 앞뒤다."""
    today = datetime.date.today()
    days = [None, "", "어제", *((today + datetime.timedelta(days=n)).isoformat() for n in (-3, 0, 1, 2, 4, 7, 30))]
    made: list[Any] = [None, {}, {"flags": None, "schedule": None, "assignments": None, "workflow": None}]
    for stage, first, second in itertools.product((None, "RECEIVED", "MEASURE", "DRAWING", "CONFIRM", "PRODUCTION", "AS"), days, days):
        made.append({"workflow": {"stage": stage, "stage_updated_at": (None, "2026-12-15T10:00:00", "깨짐", "9999-12-31T23:00:00")[len(made) % 4]},
                     "flags": {"urgent": len(made) % 3 == 0, "urgent_reason": "급함"},
                     "assignments": {"owner_team": (None, "SALES")[len(made) % 2]},
                     "schedule": {"measurement": {"date": first}, "construction": {"date": second}}})
    return made


@pytest.mark.parametrize("changed", [{}, {"enable_auto_tasks": False}, {"enable_stage_templates": False}, {"enabled_auto_keys": ["AUTO_URGENT"]},
                                     {"enabled_auto_keys": None}])
def test_auto_tasks(changed: dict[str, Any], monkeypatch: pytest.MonkeyPatch) -> None:
    rules = erp_policy_data_access.get_policy()
    rules = {**rules, "automation": {**rules.get("automation", {}), **changed}}
    for module in (erp_policy_tasks, auto_tasks):
        monkeypatch.setattr(module, "get_policy", lambda: rules)
    keys = set()
    for data in order_data():
        for now in (None, TODAY):
            old = tried(erp_policy_tasks.build_auto_tasks, data, now)
            assert old == tried(auto_tasks.build_auto_tasks, data, now), data
            keys |= {one["auto_key"] for one in old if isinstance(one, dict)}
    if not changed:
        assert {"AUTO_URGENT", "AUTO_BLUEPRINT_48H", "AUTO_MEASURE_D4", "AUTO_CONSTRUCT_D3", "AUTO_PRODUCTION_D2"} <= keys


def test_due_dates() -> None:
    types = [None, "", "base", "relative", "relative_business", "business_days_before", "없음"]
    bases = [None, "measurement", "construction", "stage_updated_at", "today", "now", "없음"]
    whole = [data for data in order_data() if data][::17]
    sources = json.dumps(erp_policy_data_access.get_task_templates(), ensure_ascii=False)
    dues = [one for one in _dues(json.loads(sources))]
    dues += [{"type": kind, "base": base, "from": base, "offset": step, "days": step, "business_days": step, "hours": step}
             for kind, base, step in itertools.product(types, bases, (None, -2, 0, 3, "1", "x"))]
    answers = set()
    for due, data, now in itertools.product(dues, whole, (None, TODAY)):
        old = tried(erp_policy_tasks._resolve_due_date, due, data, now)
        assert old == tried(auto_tasks._resolve_due_date, due, data, now), (due, data)
        answers.add(old)
    assert len(answers) > 5


def _dues(node: Any) -> Any:
    """틀 파일에 적힌 마감 규칙을 모두 꺼낸다."""
    if isinstance(node, dict):
        yield from (value for key, value in node.items() if key.startswith("due") and isinstance(value, dict))
        node = list(node.values())
    if isinstance(node, list):
        for one in node:
            yield from _dues(one)


def guarded(module: Any, monkeypatch: pytest.MonkeyPatch, notes: list[Any], enabled: bool = True) -> Flask:
    """문지기 하나만 단 작은 앱. 거부 기록과 배정 조회는 받은 값만 적는다."""
    app = Flask(f"guard_{module.__name__}")
    app.secret_key = "x"
    app.config.update(TESTING=True, AUTH_POLICY_ENABLED=enabled)
    if module is policy_guard:
        monkeypatch.setattr(module, "record_access_denied", lambda *a, **k: notes.append((a, k)))
        monkeypatch.setattr(module, "active_assignee_ids", lambda _db, *a: notes.append(a) or [7])
    else:
        monkeypatch.setattr("foms.services.audit_writer.record_access_denied", lambda *a, **k: notes.append((a, k)))
        monkeypatch.setattr("foms.services.orders.assignment.active_assignee_ids", lambda _db, *a: notes.append(a) or [7])
    manifest = policy_request.load_policy_manifest()["routes"]
    picked = {meta.get("policy_id") or "exempt": name for name, meta in manifest.items() if isinstance(meta, dict)}
    for number, endpoint in enumerate([*picked.values(), "표에.없음"]):
        kind = "api/one" if number % 2 else "page"
        app.add_url_rule(f"/{kind}/{number}/<order_id>", endpoint, lambda order_id: jsonify(ok=1), methods=["GET", "POST"])

    @app.before_request
    def sit() -> None:
        g.current_user = app.config["WHO"]

    module.register_order_mutation_policy(app)
    app.config["PATHS"] = [r.rule for r in app.url_map.iter_rules() if "order_id" in r.rule]
    return app


@pytest.mark.parametrize("enabled", [True, False])
def test_the_guard_answers_the_same(enabled: bool, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(old_policy, "_ROUTE_POLICY", {})
    old_notes: list[Any] = []
    new_notes: list[Any] = []
    old = guarded(old_policy, monkeypatch, old_notes, enabled)
    new = guarded(policy_guard, monkeypatch, new_notes, enabled)
    seen = set()
    for who in (None, person("VIEWER", "CS"), person("STAFF", "SALES"), person("STAFF", "DRAWING", 9), person("FREELANCER", "DRAWING"), person("ADMIN", None)):
        old.config["WHO"] = new.config["WHO"] = who
        for path in old.config["PATHS"]:
            for method, number in (("GET", "3"), ("POST", "3"), ("POST", "글자")):
                got = [app.test_client().open(path.replace("<order_id>", number), method=method) for app in (old, new)]
                shapes = [(r.status_code, r.get_data(), r.headers.get("Location"), r.headers.get("X-Auth-Policy")) for r in got]
                assert shapes[0] == shapes[1], (path, method, who)
                seen.add(shapes[0][0])
    assert old_notes == new_notes
    assert seen == ({200, 302, 401, 403} if enabled else {200})
    for endpoint in [*old_policy._ROUTE_POLICY, "표에.없음", None, ""]:
        assert old_policy.policy_id_for_endpoint(endpoint) == policy_request.policy_id_for_endpoint(endpoint)
    assert old_policy._ROUTE_POLICY


def test_the_old_guard_hands_over_when_the_switch_is_on(monkeypatch: pytest.MonkeyPatch) -> None:
    """앱에는 옛 문지기만 달려 있다. 스위치를 켜면 새 문지기가 답하고, 주소 표를 아직 안 읽었어도 똑같이 막는다."""
    notes: list[Any] = []
    guarded(policy_guard, monkeypatch, notes)
    app = guarded(old_policy, monkeypatch, notes)
    app.extensions["area_switch"] = {"order_save": "주문 저장"}
    asked: list[str] = []
    real = policy_guard.enforce_order_mutation_policy
    monkeypatch.setattr(policy_guard, "enforce_order_mutation_policy", lambda: asked.append("새것") or real())
    answers = {}
    for areas in ("", "order_save"):
        monkeypatch.setenv("FOMS_NEW_AREAS", areas)
        monkeypatch.setattr(policy_request.ROUTE_POLICIES, "_ids", None)
        assert not asked
        answers[areas] = []
        for who in (None, person("VIEWER", "CS"), person("STAFF", "SALES"), person("ADMIN", None)):
            app.config["WHO"] = who
            for path in app.config["PATHS"]:
                got = app.test_client().post(path.replace("<order_id>", "3"))
                answers[areas].append((got.status_code, got.get_data(), got.headers.get("X-Auth-Policy")))
            with app.test_request_context("/"):
                g.current_user = who
                can = {}
                app.update_template_context(can)
                answers[areas].append([can["policy_can"](name) for name in sorted(old_policy.POLICY_REGISTRY)])
    assert asked
    assert answers[""] == answers["order_save"]
    assert {one[0] for one in answers[""] if isinstance(one, tuple)} >= {200, 401, 403}


@pytest.mark.parametrize("config", [{}, {"TESTING": True}, {"TESTING": True, "AUTH_POLICY_ENABLED": 1}, {"AUTH_POLICY_ENABLED": ""}])
def test_when_the_guard_is_on(config: dict[str, Any]) -> None:
    app = Flask("on")
    app.config.update(config)
    with app.app_context():
        assert old_policy._policy_active() == policy_guard._policy_active()


def test_reading_an_order() -> None:
    orders = [None, *(SimpleNamespace(id=1, manager_name=name, structured_data=data, deleted_at=None, status="RECEIVED")
                      for name, data in itertools.product(("작업자", "프리랜서", None), (None, {}, {"drawing_assignee_user_ids": [7]})))]
    seen = set()
    for who, order in itertools.product(PEOPLE, orders):
        with Flask("read").app_context():
            old = tried(old_policy.user_can_read_order, who, order)
            assert old == tried(policy.user_can_read_order, who, order)
        seen.add(old)
    assert seen == {True, False}
