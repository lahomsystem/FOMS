"""사무실이 보낸 AS 접수를 옛 코드와 새 코드가 똑같이 저장하고, 똑같이 알리고, 똑같이 답하는지 본다."""

from __future__ import annotations

import datetime
from functools import partial
from typing import Any

import pytest

from tests.areas.as_visits.register_pair import (
    FINISH,
    START,
    Left,
    add_order,
    add_people,
    add_photo,
    alerted,
    compare,
    press,
    register,
    swap,
)


@pytest.fixture
def people(app):
    """접수하는 사람들."""
    return add_people()


@pytest.fixture
def office(app, people, monkeypatch, caplog):
    """사무실 직원으로 두 코드를 견주는 함수."""
    return partial(compare, app, monkeypatch, caplog, people["office"])


def receptions(left: Left) -> list[str]:
    """접수 기록의 글."""
    return [line["text"] for line in left.document["shipment"]["as_log"] if line["type"] == "reception"]


def test_new_case_with_everything(office):
    add_order(shipment={"construction_workers": ["김철수"]})
    left = office(register(
        as_content="문이 <b>안</b> 닫힘", as_worker_names=[" 김철수 "], billing_type="paid", amount="30000", recurrence=True,
        installer_fault=True, shipping_scheduled_date="2026-04-20", source_screen="erp_as_dashboard"))
    cycle = left.document["as_lifecycle"]["cycles"][0]
    assert left.status == 200 and left.body["is_new_cycle"] and left.body["cycle_no"] == 1
    assert left.body["as_worker_names"] == ["김철수"] and left.body["shipping_scheduled_date"] == "2026-04-20"
    assert cycle["recurrence"] is True and "2026-04-08T03:00:00" in str(cycle)  # 시공 잘못 표시에 적은 시각
    assert left.document["shipment"]["as_billing"]["amount"] == 30000
    assert alerted(left) == [["김철수"]]


def test_drawing_notice_goes_before_installer_notice(office):
    add_order()
    left = office(register(as_content="서랍이 걸림", as_worker_names=["김철수"], drawing_request={"memo": " 치수 다시 "}))
    names = [line[0] for line in left.journal if line[0] not in ("쓰기", "저장")]
    assert names == ["notify_as_drawing", "enqueue_as_drawing_push", "_invalidate_shipment_asrec_caches",
                     "_invalidate_drawing_dashboards", "notify_installer_assigned"]
    assert left.body["as_drawing"] == "opened" and left.body["as_drawing_round"]["memo"] == "치수 다시"
    assert left.calls("notify_as_drawing")[0][1][2] == "request"
    assert len(left.rows["notifications"]) == 2


@pytest.mark.parametrize("asked", [None, "도면", {"memo": "가" * 2100}, {}])
def test_drawing_request_shapes(office, asked):
    add_order()
    left = office(register(as_content="문틀이 뜸", drawing_request=asked))
    assert left.body["as_drawing"] == ("opened" if isinstance(asked, dict) else None)


def test_drawing_already_open(office):
    add_order()
    add_order()  # 다른 주문의 번호를 읽지 않는지도 본다
    asked = register(as_content="문틀이 뜸", drawing_request={"memo": "부탁"})
    left = office(asked, asked)
    assert left.body["as_drawing"] == "already_open" and len(left.calls("notify_as_drawing")) == 1


def test_drawing_needs_finished_construction(office):
    add_order("PRODUCTION")
    left = office(register(as_content="문틀이 뜸", drawing_request={"memo": "부탁"}))
    assert left.body["as_drawing"] == "not_as_stage" and not left.calls("notify_as_drawing")


def test_register_again_keeps_the_case(office):
    add_order()
    first = register(as_content="문이 안 닫힘", billing_type="paid", amount=10000, as_worker_names=["김철수"])
    left = office(first, register(as_content="문이 또 안 닫힘", billing_type="free", installer_fault=True, recurrence=True,
                                  as_worker_names=["박도면"], shipping_scheduled_date="2026-04-21"))
    assert left.body["is_new_cycle"] is False and left.body["shipping_scheduled_date"] == "2026-04-21"
    assert len(left.document["as_lifecycle"]["cycles"]) == 1 and receptions(left) == ["문이 안 닫힘", "문이 또 안 닫힘"]
    assert left.document["shipment"]["as_billing"]["amount"] == 10000
    assert alerted(left) == [["김철수"], []]


def test_register_again_without_shipping_keeps_the_old_day(office):
    add_order()
    left = office(register(as_content="가", shipping_scheduled_date="2026-04-20"), register(as_content="나"))
    assert left.body["shipping_scheduled_date"] == "2026-04-20"


def test_register_again_while_a_visit_is_under_way(office):
    add_order()
    left = office(register(as_content="가"), press("schedule", visit_date="2026-04-10"), START, register(as_content="나"))
    assert left.answers[2][0] == 200 and left.body["is_new_cycle"] is False


def test_same_text_is_not_written_twice(office, people):
    add_order()
    add_photo(people["office"], None)
    left = office(register(as_content="문이 안 닫힘"), register(as_content="문이 안 닫힘", reception_attachment_ids=[1]))
    assert receptions(left) == ["문이 안 닫힘"]
    assert left.body["reception_log_id"] == left.answers[0][1]["reception_log_id"] == left.rows["order_attachments"][0]["as_log_id"]


def test_old_text_comes_back_after_another(office):
    add_order()
    left = office(register(as_content="가"), register(as_content="나"), register(as_content="가"))
    assert receptions(left) == ["가", "나", "가"]


def test_empty_text(office):
    add_order()
    left = office(register(), register(as_content="  "))
    assert left.status == 200 and left.body["reception_log_id"] == "" and receptions(left) == []


def test_text_from_before_the_log_is_kept(office):
    add_order(shipment={"as_content": "예전에 적은 글", "as_billing": {"type": "paid", "amount": 5000, "confirmed": True}})
    left = office(register(billing_type="free"))
    assert "예전에 적은 글" in str(left.document["shipment"]["as_log"])
    assert left.document["shipment"]["as_billing"]["amount"] == 5000


def test_text_from_before_the_log_is_not_repeated(office):
    add_order(shipment={"as_content": "예전에 적은 글"})
    left = office(register(as_content="예전에 적은 글"))
    assert str(left.document["shipment"]["as_log"]).count("예전에 적은 글") == 1


def test_new_case_after_the_last_one_ended(office, people):
    add_order()
    left = office(
        register(as_content="문이 안 닫힘", billing_type="paid", amount=10000), press("billing", type="paid", amount=10000, confirmed=True),
        *FINISH, register(as_content="문이 안 닫힘", billing_type="free"))
    assert [status for status, _ in left.answers] == [200] * 5
    assert left.body["cycle_no"] == 2 and left.body["is_new_cycle"] is True
    assert left.document["shipment"]["as_billing"]["type"] == "free"


def test_photos_move_to_the_new_line(office, people):
    add_order(shipment={"as_log": [
        {"id": "주차", "type": "memo", "text": "", "round": 1, "as_upload_park": True},
        {"id": "글 없는 줄", "type": "memo", "text": "새 접수"}, "틀린 줄", {"type": "memo", "text": "새 접수"}]})
    mine, parked, other = (add_photo(people["office"], "다른 줄", 3), add_photo(people["office"], "주차", 1),
                           add_photo(people["drawing"], "다른 줄", 2))
    left = office(register(as_content="첫 접수", reception_attachment_ids=[mine, other]), register(as_content="다음 접수"))
    kept = {row["id"]: row["as_log_id"] for row in left.rows["order_attachments"]}
    assert kept == {mine: left.body["reception_log_id"], parked: left.body["reception_log_id"], other: "다른 줄"}
    assert left.document["shipment"]["as_log"][0]["deleted_by"] == "이영희"


def test_photos_of_a_finished_case_stay_there(office, people):
    add_order()
    photo = add_photo(people["office"], None)
    left = office(register(as_content="첫 접수", reception_attachment_ids=[photo]), *FINISH, register(as_content="다음 접수"))
    assert left.rows["order_attachments"][0]["as_log_id"] == left.answers[0][1]["reception_log_id"]


def test_uploaded_photo_waits_when_there_is_no_text(office, people):
    add_order(shipment={"as_log": [{"id": "주차", "type": "memo", "text": "", "round": 1, "as_upload_park": True}]})
    photo = add_photo(people["office"], "주차", 1)
    left = office(register(reception_attachment_ids=[photo]))
    assert left.rows["order_attachments"][0]["as_log_id"] == "주차"


def test_photos_only_keeps_text_and_day(office):
    add_order()
    left = office(
        register(as_content="문이 안 닫힘"), swap(get_today_kst=lambda: datetime.date(2026, 4, 11)),
        register(source_screen=" erp_construction_dashboard "), register(source_screen="erp_as_dashboard"))
    assert left.answers[2][1]["as_received_date"] == "2026-04-08" and left.body["as_received_date"] == "2026-04-11"
    assert "AS 사진을 다시 올렸습니다" in str(left.document["shipment"]["as_log"])


@pytest.mark.parametrize(("between", "content"), [((), "다시 온 글"), (FINISH, "")])
def test_photos_only_needs_an_open_case_and_no_text(office, between, content):
    add_order()
    left = office(
        register(as_content="문이 안 닫힘"), *between, swap(get_today_kst=lambda: datetime.date(2026, 4, 11)),
        register(as_content=content, source_screen="erp_construction_dashboard"))
    assert left.body["as_received_date"] == left.rows["orders"][0]["as_received_date"] == "2026-04-11"


@pytest.mark.parametrize(("data", "status"), [
    ({"as_content": "가" * 100_001}, 400), ({"as_content": "가" * 10_001}, 400),
    ({"billing_type": "paid", "amount": "만원"}, 400), ({"billing_type": "paid", "amount": -1}, 400),
    ({"billing_type": "free", "amount": "만원"}, 200), ({"billing_type": "모름"}, 200),
    ({"shipping_scheduled_date": "2026/04/20"}, 409), ({"shipping_scheduled_date": " "}, 200),
    ({"billing_type": "paid", "amount": -1, "shipping_scheduled_date": "틀림"}, 400),
    ({"as_content": "<script>x</script>", "as_worker_names": "김철수", "installer_fault": "true"}, 200),
])
def test_values_are_checked_the_same(office, data, status):
    add_order()
    assert office(register(**data)).status == status


def test_order_that_is_missing_or_deleted(office):
    add_order("DELETED")
    left = office(register(), register(99))
    assert [status for status, _ in left.answers] == [404, 404]


def test_same_request_twice_saves_once(office):
    add_order()
    asked = register(key="한 번", as_content="문이 안 닫힘", as_worker_names=["김철수"], drawing_request={"memo": "부탁"})
    left = office(asked, asked)
    assert len(left.rows["order_field_changes"]) > 0 and len(left.document["as_lifecycle"]["cycles"]) == 1


def test_same_new_case_replayed_after_it_was_closed(office):
    add_order()
    asked = register(key="한 번", as_content="문이 안 닫힘", as_worker_names=["김철수"])
    left = office(asked, *FINISH, asked)
    assert left.status == 200 and left.body["reception_log_id"] == "" and alerted(left) == [["김철수"], []]


def test_office_says_construction_is_done(office):
    add_order("CONSTRUCTION", schedule={"construction": {"date": "2026-04-01"}}, shipment={"construction_workers": ["김철수"]})
    left = office(register(as_content="문이 안 닫힘", finish_construction=True, as_worker_names=["김철수"]))
    assert left.body["main_flow_closed"] is True and left.document["workflow"]["stage"] == "COMPLETED"


@pytest.mark.parametrize("data", [{}, {"finish_construction": "true"}, {"finish_construction": True}])
def test_construction_stays_open(office, data):
    add_order("CONSTRUCTION", schedule={"construction": {"date": "2999-04-01"}}, shipment={"construction_workers": ["김철수"]})
    left = office(register(as_content="문이 안 닫힘", as_worker_names=["김철수"], **data))
    assert left.document["workflow"]["stage"] == "CONSTRUCTION" and left.body["as_worker_names"] == []
    assert left.body.get("main_flow_closed", "없음") == (False if data.get("finish_construction") is True else "없음")


def test_items_with_their_own_installers(office):
    first, second = "1" * 36, "2" * 36  # 품목 번호는 서른여섯 글자만 받는다
    add_order(shipment={"construction_workers": ["김철수", "박도면"], "item_workers": {first: ["김철수"], second: ["박도면"]}},
              items=[{"uid": first, "product_name": "붙박이장"}, {"uid": second, "product_name": "신발장"}])
    left = office(register(as_content="문이 안 닫힘"))
    assert left.body["construction_workers"] == [] and "construction_workers" in str(left.rows["order_field_changes"])


@pytest.mark.parametrize("already_open", [False, True])
@pytest.mark.parametrize(("error", "status"), [(RuntimeError("끊김"), 500), (ValueError("어긋남"), 409)])
def test_save_that_fails(office, already_open, error, status):
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise error

    add_order()
    before = [register(as_content="가")] * already_open
    left = office(*before, swap(register_as_cycle=broken, _run_sd_mutation=broken), register(as_content="나"))
    assert left.status == status and len(alerted(left)) == int(already_open)
