"""시공팀이 보낸 AS 접수와, 다른 화면이 접수 함수를 바로 부를 때를 옛 코드와 새 코드로 견준다."""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest

from foms.services.orders.remake_state import FLAG as REMAKE_SWITCH
from tests.areas.as_visits.register_pair import (
    FINISH,
    START,
    add_order,
    add_people,
    add_photo,
    alerted,
    compare,
    direct,
    press,
    register,
)

SITE = "erp_construction_dashboard"
REMAKE = {"current_cycle_id": "c1", "cycles": [
    {"cycle_id": "c1", "no": 1, "status": "RECEIVED", "items": [{"ref": "idx:0", "name": "붙박이장"}]}]}


@pytest.fixture
def people(app):
    """접수하는 사람들."""
    return add_people()


@pytest.fixture
def both(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 첫 인자는 접수하는 사람이다."""
    monkeypatch.setenv(REMAKE_SWITCH, "true")
    return partial(compare, app, monkeypatch, caplog)


@pytest.mark.parametrize("stage", ["CONSTRUCTION", "CS", "COMPLETED", "PRODUCTION"])
def test_installer_closes_the_order_and_keeps_workers(both, people, stage):
    add_order(stage, shipment={"construction_workers": ["김철수"]})
    left = both(people["installer"], register(as_content="문이 안 닫힘", source_screen=SITE))
    assert left.status == 200 and left.body["channel_push"]["sent"] is True
    assert left.body["main_flow_closed"] is (stage in ("CONSTRUCTION", "CS"))
    assert left.body["construction_workers"] == ([] if stage in ("CS", "COMPLETED") else ["김철수"])
    assert left.calls("시공방") == [("시공방", people["installer"], 1)] and left.journal[-1][0] == "시공방"
    assert left.document["construction"]["undo"][0]["closed"] is left.body["main_flow_closed"]


def test_installer_pick_is_not_an_assignment(both, people):
    add_order("CONSTRUCTION", shipment={"construction_workers": ["김철수"]})
    left = both(people["installer"], register(as_content="문이 안 닫힘", as_worker_names=["김철수"]))
    assert left.status == 200 and alerted(left) == [[]]


def test_installer_cannot_register_twice(both, people):
    add_order()
    left = both(people["installer"], register(as_content="가"), register(as_content="나"))
    assert left.status == 409 and "이미 접수된 AS" in left.body["error"] and len(left.calls("시공방")) == 1


def test_installer_cannot_register_while_the_visit_is_under_way(both, people):
    add_order()
    left = both(people["office"], register(as_content="가"), press("schedule", visit_date="2026-04-10"), START)
    assert [status for status, _ in left.answers] == [200] * 3
    again = both(people["installer"], register(as_content="나"))
    assert again.status == 409


def test_installer_can_register_after_the_last_case_ended(both, people):
    add_order()
    both(people["office"], register(as_content="가"), *FINISH)
    left = both(people["installer"], register(as_content="나"))
    assert left.status == 200 and len(left.document["as_lifecycle"]["cycles"]) == 2


@pytest.mark.parametrize("who", ["installer", "office"])
def test_open_remake_stops_only_installers(both, people, who):
    add_order("CONSTRUCTION", remake=REMAKE)
    left = both(people[who], register(as_content="가"))
    assert left.status == (409 if who == "installer" else 200)
    assert (left.body.get("code") == "REMAKE_ACTIVE") is (who == "installer")


def test_admin_in_the_installer_team_is_office(both, people):
    add_order("CONSTRUCTION")
    left = both(people["admin"], register(as_content="가"), register(as_content="나"))
    assert left.status == 200 and "channel_push" not in left.body and not left.calls("시공방")


def test_drawing_team_is_refused(both, people):
    add_order()
    assert both(people["drawing"], register(as_content="가")).status == 403


def test_missing_order_from_a_phone(both, people):
    left = both(people["installer"], register(as_content="가", source_screen=SITE))
    assert left.status == 404 and not left.calls("시공방")


def test_refused_value_puts_the_closed_order_back(both, people):
    add_order("CONSTRUCTION")
    left = both(people["installer"], register(shipping_scheduled_date="틀림"))
    assert left.status == 409 and left.document["workflow"]["stage"] == "CONSTRUCTION" and "channel_push" not in left.body


def test_office_uses_the_construction_screen(both, people):
    add_order()
    left = both(people["office"], register(as_content="가", source_screen=SITE))
    assert left.document["construction"]["undo"][0]["closed"] is False


def test_draft_becomes_an_order(both, people):
    add_order("RECEIVED", meta={"draft": True})
    left = both(people["office"], register(as_content="가"))
    assert left.body["draft_cleared"] is True
    assert left.document["meta"] == {"draft": False, "finalized_at": "2026-04-08T03:00:00"}


def test_partner_labels(both, people):
    add_order(shipment={"construction_workers": ["김철수"]})
    labels: dict[str, Any] = {"actor_label": "이영희 (협력사)", "system_text": "AS 접수됨 (협력사)",
                              "reception_extra": {"ref_attachment_ids": [7]}}
    left = both(people["office"], direct(people["office"], {"as_content": "가"}, **labels))
    first, second = left.document["shipment"]["as_log"]
    assert (first["by"], first["ref_attachment_ids"], second["text"]) == ("이영희 (협력사)", [7], "AS 접수됨 (협력사)")
    assert left.body["construction_workers"] == []


def test_drawing_team_starts_a_round_by_registering(both, people):
    add_order()
    work = {"source": "DRAWING_FIRST", "status": "IN_PROGRESS", "memo": "", "registered_as": True}
    left = both(people["drawing"], direct(people["drawing"], {"as_content": "가"}, drawing_round=work))
    assert left.calls("notify_as_drawing")[0][1][2] == "registered" and left.body["as_drawing_round"]["registered_as"] is True


@pytest.mark.parametrize("keep", [False, True])
def test_keeping_workers(both, people, keep):
    add_order(shipment={"construction_workers": ["박도면"]})
    data = {"as_content": "가", "as_worker_names": ["김철수"]}
    left = both(people["office"], direct(people["office"], data, keep_workers=keep))
    assert left.status == 200 and alerted(left) == [[] if keep else ["김철수"]]
    assert ("박도면" in left.body["construction_workers"]) is keep


def test_registrant_who_is_gone(both, people):
    add_order(shipment={"as_log": [{"id": "주차", "type": "memo", "text": "", "round": 1, "as_upload_park": True}]})
    add_photo(people["office"], "주차", 1)
    left = both(people["office"], direct(99, {"as_content": "가"}))
    assert left.status == 200 and left.document["shipment"]["as_log"][0]["deleted_by"] == "시스템"


@pytest.mark.parametrize("kept", [True, False])
def test_undo_note_is_saved_with_the_case(both, people, kept):
    def note(sd: dict[str, Any]) -> None:
        if not kept:
            raise RuntimeError("적지 못함")
        sd["note"] = [line["text"] for line in sd["shipment"]["as_log"]]

    add_order()
    left = both(people["office"], direct(people["office"], {"as_content": "가"}, undo_hook=note))
    assert left.status == (200 if kept else 500) and left.document.get("note") == (["가", "AS 접수됨"] if kept else None)


@pytest.mark.parametrize(("who", "day", "asks"), [
    ("office", "2026-04-01", True), ("office", "2999-04-01", False), ("installer", "2026-04-01", False)])
def test_asking_whether_construction_is_done(both, people, who, day, asks):
    def ask(order_id: int) -> Any:
        def step(side: Any) -> tuple[int, Any]:
            answer = side.client.get(f"/api/orders/{order_id}/as/finish-ask")
            return answer.status_code, answer.get_json()

        return step

    add_order("CONSTRUCTION", schedule={"construction": {"date": day}})
    left = both(people[who], ask(1), ask(99))
    assert left.answers == [
        [200, {"success": True, "data": {"ask": asks}, "error": None}],
        [404, {"success": False, "data": None, "error": "주문을 찾을 수 없습니다."}]]
