"""AS 차수 기록(접수한 사람 · 맡은 기사 이력)과 이력 한 줄 — 설계서 2026-12-22-as-main-installer-visible U2."""
from __future__ import annotations

from foms.services.orders.as_assignees import append_assignee, build_history_line, seal_assignees
from foms.services.orders.as_cycle_view import as_cycle_detail_payload
from foms.services.shipment.main_installers import MAIN_INSTALLERS_KEY
from tests.domains.test_as_cancel import _cancel, _login, _order, _register, _reload


def _complete(client, oid: int) -> None:
    resp = client.post("/api/update_order_field",
                       json={"order_id": oid, "field": "as_completed_date", "value": "2026-11-05"})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _cycles(oid: int) -> list:
    return _reload(oid).structured_data["as_lifecycle"]["cycles"]


def _ship(oid: int) -> dict:
    return _reload(oid).structured_data["shipment"]


def test_pick_technician_puts_name_in_workers_and_records_cycle(client) -> None:
    user = _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "고른 접수", as_worker_names=["가짜이기복"])
    shipment = _ship(oid)
    assert shipment["construction_workers"] == ["가짜이기복"]
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    cycle = _cycles(oid)[0]
    assert cycle["opened_by_name"] == user.name
    assert [e["names"] for e in cycle["assignees"]] == [["가짜이기복"]]
    assert cycle["assignees"][0]["via"] == "register" and cycle["assignees"][0]["by_id"] == user.id
    assert cycle["pre_register"]["construction_workers"] == {"before": ["가짜기사"], "after": ["가짜이기복"]}
    assert cycle["pre_register"]["wrote_main_installers"] is True


def test_no_pick_keeps_clearing_and_has_no_assignees(client) -> None:
    user = _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "안 고른 접수")
    shipment = _ship(oid)
    assert shipment["construction_workers"] == [] and shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    cycle = _cycles(oid)[0]
    assert cycle["opened_by_name"] == user.name
    assert "assignees" not in cycle
    assert cycle["pre_register"]["construction_workers"] == {"before": ["가짜기사"], "after": []}


def test_pick_while_construction_remains_is_ignored(client) -> None:
    _login(client)
    oid = _order(stage="CONSTRUCTION")
    _register(client, oid, "시공 남은 접수", as_worker_names=["가짜이기복"])
    assert _ship(oid)["construction_workers"] == ["가짜기사"]
    assert "assignees" not in _cycles(oid)[0]


def test_second_reception_keeps_main_and_first_cycle_record(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 접수", as_worker_names=["가짜이기복"])
    _complete(client, oid)
    _register(client, oid, "둘째 접수", as_worker_names=["가짜김대수"])
    shipment = _ship(oid)
    assert shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    assert shipment["construction_workers"] == ["가짜김대수"]
    first, second = _cycles(oid)
    assert [e["names"] for e in first["assignees"]] == [["가짜이기복"]]
    assert [e["names"] for e in second["assignees"]] == [["가짜김대수"]]
    line = build_history_line(_reload(oid).structured_data)
    assert line == "최초 가짜기사 › AS 가짜이기복 › AS 가짜김대수"
    assert as_cycle_detail_payload(_reload(oid).structured_data)["history_line"] == line


def test_history_line_for_order_without_as_is_empty() -> None:
    assert build_history_line({"shipment": {"construction_workers": ["가짜기사"]}}) == ""


def _sd(main, cycles, workers=None) -> dict:
    shipment = {MAIN_INSTALLERS_KEY: main, "construction_workers": workers or []}
    return {"shipment": shipment, "as_lifecycle": {"cycles": [
        {"cycle_id": f"c{i}", "assignees": [{"names": n, "via": "register"} for n in names]}
        for i, names in enumerate(cycles)]}}


def test_history_line_merges_same_name_but_never_with_initial() -> None:
    assert build_history_line(_sd(["고"], [[["고"]], [["고"]], [["이"]], [["이"]]])) == "최초 고 › AS 고 › AS 이"


def test_history_line_joins_two_in_one_cycle_and_skips_nameless() -> None:
    sd = _sd(["고"], [[["이", "김"]], [], [["박"]]])
    assert build_history_line(sd) == "최초 고 › AS 이 · 김 › AS 박"


def test_history_line_adds_completion_actor_after_assignees() -> None:
    sd = _sd(["고"], [[["이"]]])
    sd["shipment"]["as_log"] = [{"type": "completion", "cycle_id": "c0", "by": "김"}]
    assert build_history_line(sd) == "최초 고 › AS 이 · 김"


def test_history_line_ignores_cancelled_cycles() -> None:
    sd = _sd(["고"], [[["이"]]])
    sd["as_lifecycle"]["cancelled_cycles"] = [{"cycle_id": "x", "assignees": [{"names": ["박"]}]}]
    assert build_history_line(sd) == "최초 고 › AS 이"


def test_seal_and_append_rules() -> None:
    cycle: dict = {}
    sd = {"shipment": {"construction_workers": ["이"], MAIN_INSTALLERS_KEY: ["이"]}}
    assert seal_assignees(sd, cycle, at="t", by_id=1, by="x") is False  # 본 시공자 그대로 간 건
    sd["shipment"][MAIN_INSTALLERS_KEY] = ["고"]
    assert seal_assignees(sd, cycle, at="t", by_id=1, by="x") is True
    assert seal_assignees(sd, cycle, at="t", by_id=1, by="x") is False  # 마지막 기록과 같다
    assert append_assignee(cycle, [], at="t", by_id=1, by="x", via="seal") is False


def test_cancel_round_trip_with_pick(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "고른 접수", as_worker_names=["가짜이기복"])
    assert _cancel(client, oid).status_code == 200
    shipment = _ship(oid)
    assert shipment["construction_workers"] == ["가짜기사"] and MAIN_INSTALLERS_KEY not in shipment
    assert _reload(oid).structured_data["as_lifecycle"]["cycles"] == []


def test_cancel_round_trip_without_pick(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "안 고른 접수")
    assert _cancel(client, oid).status_code == 200
    shipment = _ship(oid)
    assert shipment["construction_workers"] == ["가짜기사"] and MAIN_INSTALLERS_KEY not in shipment


def test_second_cancel_restores_first_technician(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    _register(client, oid, "첫 접수", as_worker_names=["가짜이기복"])
    _complete(client, oid)
    _register(client, oid, "둘째 접수", as_worker_names=["가짜김대수"])
    assert _cancel(client, oid).status_code == 200
    shipment = _ship(oid)
    assert shipment["construction_workers"] == ["가짜이기복"] and shipment[MAIN_INSTALLERS_KEY] == ["가짜기사"]
    assert len(_cycles(oid)) == 1
    assert build_history_line(_reload(oid).structured_data) == "최초 가짜기사 › AS 가짜이기복"


def test_register_response_carries_history_line(client) -> None:
    _login(client)
    oid = _order(stage="COMPLETED")
    resp = client.post(f"/api/orders/{oid}/as/register", json={"as_content": "응답", "as_worker_names": ["가짜이기복"]})
    body = resp.get_json()
    assert body["as_history_line"] == "최초 가짜기사 › AS 가짜이기복" and body["as_worker_names"] == ["가짜이기복"]
