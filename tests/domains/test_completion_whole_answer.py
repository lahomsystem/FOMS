"""완료 목록: 다 채운 주문 한 건과 빈 주문 한 건의 답을 통째로 적어 둔다."""
from __future__ import annotations

import datetime
import importlib

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import OrderConstructionAttempt
from tests.support.completion_answer_seed import add, add_order, add_photo, add_user, ask, fix_today, login
from tests.support.completion_paths import patch_target


def _items() -> list[dict]:
    """이름 있는 품목 둘, 이름 없는 품목 둘(빈칸 · 값 없음), 취소한 품목 하나."""
    return [
        {"item_uid": "u1", "product_name": " 시험 붙박이장 "},
        {"item_uid": "u2", "product_name": "시험 신발장", "construction_date": "2026-12-18"},
        {"item_uid": "u3", "product_name": "  "},
        {"item_uid": "u5", "product_name": None},
        {"item_uid": "u4", "product_name": "시험 취소장", "cancel": {"at": "2026-12-01"}},
    ]


def _as_log() -> list[dict]:
    return [
        {"id": "c1", "ts": "2026-12-09T23:30:00", "by": "시험기사이", "type": "completion", "round": 1, "text": "경첩 교체"},
        {"id": "v1", "ts": "2026-12-10T01:00:00", "by": "시험사무", "type": "verdict", "round": 1,
         "verdict": "resolved", "text": "끝"},
    ]


def _remake() -> dict:
    cycle = {
        "cycle_id": "r1", "no": 1, "status": "MAKING", "visit": {"date": "2026-12-17", "time": "10:00"},
        "items": [{"name": " 시험 문짝 "}, {"name": ""}, {"name": "시험 선반"}], "note": "흠집", "photo_ids": [],
    }
    return {"current_cycle_id": "r1", "cycles": [cycle]}


def _full_doc() -> dict:
    return {
        "parties": {"customer": {"name": "시험손님문서"}, "manager": {"name": "시험담당문서"}},
        "site": {"address_full": " 서울 어딘가 1 ", "address": "서울 어딘가 2"},
        "items": _items(),
        "schedule": {"construction": {"date": "2026-12-14"}, "as_visit": {"date": "2026-12-16"}},
        "shipment": {
            "construction_workers": ["시험기사이", " 시험기사삼 "], "main_installers": ["시험기사일"],
            "main_installers_until": "2026-12-14", "as_content": "<p>문짝 조정</p>", "as_content_2": "서랍 교체",
            "as_log": _as_log(),
        },
        "workflow": {"stage": "COMPLETED"},
        "construction_fail_history": [{
            "id": "f1", "failed_at": "2026-12-11T05:30:00", "failed_by": "시험기사일",
            "reason": "product_defect", "detail": "문짝 흠집",
        }],
        "remake": _remake(),
    }


def _attempt(order_id: int, note: str | None, completed_at: datetime.datetime | None) -> None:
    """시공 기록 한 건. 시험 DB(SQLite)는 주문마다 한 건만 받는다."""
    add(OrderConstructionAttempt(
        order_id=order_id, status="COMPLETED", completion_note=note, completed_at=completed_at,
    ))


@pytest.fixture
def boss(client, app, monkeypatch):
    fix_today(monkeypatch)
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    user = add_user("boss_one", "시험관리자", "CS", role="ADMIN")
    login(client, user)
    return user


@pytest.fixture
def full(boss):
    """모든 칸을 채운 주문. 주문 칸과 문서의 값을 일부러 다르게 둔다."""
    order = add_order(
        _full_doc(), status="AS_COMPLETED", customer_name="시험손님칸", manager_name="시험담당칸",
        phone=" 010-0000-0001 ", address="서울 어딘가 9", notes="비고 글", is_self_measurement=True,
        erp_construction_date="2026-12-14", as_axis_status="resolved", as_received_date="2026-12-08",
        as_completed_date="2026-12-15", remake_status="MAKING",
    )
    _attempt(order.id, "  서랍 레일 맞춤  ", datetime.datetime(2026, 12, 14, 5, 30))
    add_photo(order, "signature_old")
    new_signature = add_photo(order, "signature_new")
    doc = dict(order.structured_data)
    doc["construction"] = {"evidence": {"signature_att_id": new_signature.id, "signed_by_name": "시험서명인"}}
    order.structured_data = doc
    flag_modified(order, "structured_data")
    db_session.commit()
    return {"order": order.id, "signature": new_signature.id}


def _full_row(ids: dict) -> dict:
    return {
        "id": ids["order"], "status": "AS_COMPLETED", "is_self_measurement": True,
        "construction_date": "2026-12-14", "customer_name": "시험손님문서", "manager_name": "시험담당문서",
        "product_summary": "시험 붙박이장, 시험 신발장", "items_label": "시험 붙박이장 · 시험 신발장",
        "as_content": "<p>문짝 조정</p>", "as_content_text": "문짝 조정\n\n서랍 교체",
        "construction_fail_history": [{
            "id": "f1", "failed_at": "2026-12-11T05:30:00", "failed_by": "시험기사일",
            "reason": "product_defect", "detail": "문짝 흠집",
        }],
        "construction_photos": [], "photo_groups": [],
        "signature": {
            "id": ids["signature"], "view_url": "/api/files/view/seed/signature_new.jpg",
            "small_url": "/api/files/thumb/seed/signature_new.jpg", "signed_by_name": "시험서명인",
        },
        "photo_count": 0, "as_photo_count": 0,
        "address": "서울 어딘가 1", "phone": "010-0000-0001", "workers": ["시험기사일"], "worker_count": 1, "worker_items": [],
        "as_workers": ["시험기사이", "시험기사삼"], "completed_at": "2026-12-14 14:30", "main_done": True,
        "completion_note": "서랍 레일 맞춤",
        "remaining_summary": "12/17 시험 문짝 재시공 · 12/17 시험 선반 재시공",
        "construction_iso": "2026-12-14", "construction_label": "12-14(월)",
        "as_received_date": "2026-12-08", "as_completed_date": "2026-12-15",
        "as_visit_date": "2026-12-16", "as_visit_label": "오늘", "this_week": True,
        "remake": {
            "status": "MAKING", "label": "제작 중", "items_text": "시험 문짝 · 시험 선반",
            "visit_date": "2026-12-17", "visit_label": "12-17(목)",
        },
    }


def test_filled_order_row(client, full) -> None:
    assert ask(client)["orders"] == [_full_row(full)]


def test_filled_order_as_visit_row(client, full) -> None:
    order_id = full["order"]
    assert ask(client)["as_visits"] == [{
        "id": f"asv-{order_id}-v1", "order_id": order_id, "order_no": f"#{order_id}",
        "customer_name": "시험손님문서", "manager_name": "시험담당문서", "round": 1, "verdict": "resolved",
        "visit_date": "2026-12-10", "visit_time": "10:00", "installer": "시험기사이", "installer_note": "경첩 교체",
        "as_content": "문짝 조정\n\n서랍 교체", "next_round": None, "photo_count": 0, "photos": [],
    }]


def test_filled_order_work_day_row(client, full) -> None:
    order_id = full["order"]
    assert ask(client)["work_days"] == [{
        "id": f"wd-{order_id}-ff1", "order_id": order_id, "order_no": f"#{order_id}",
        "customer_name": "시험손님문서", "manager_name": "시험담당문서", "visit_date": "2026-12-11",
        "visit_time": "14:30", "installer": "시험기사일", "kind": "fail", "note": "제품 불량 · 문짝 흠집",
        "photo_count": 0, "photos": [],
    }]


def test_filled_order_week_and_choices(client, full) -> None:
    body = ask(client)
    assert sorted(body) == ["as_visits", "data", "orders", "success", "work_days"]
    assert body["data"] == {
        "view": "boss", "today": "2026-12-16",
        "week": {"total": 1, "done": 1, "as": 0, "left": 0, "label": "12월 14일(월) ~ 20일(일)"},
        "options": {"workers": ["시험기사일"], "managers": ["시험담당문서"]},
    }


def _empty_row(order_id: int) -> dict:
    return {
        "id": order_id, "status": "CS", "is_self_measurement": False, "construction_date": None,
        "customer_name": "-", "manager_name": "-", "product_summary": "-", "items_label": "-",
        "as_content": "", "as_content_text": "", "construction_fail_history": [], "construction_photos": [], "photo_groups": [],
        "signature": None, "photo_count": 0, "as_photo_count": 0, "address": "서울 어딘가 3", "phone": "",
        "workers": [], "worker_count": 0, "worker_items": [], "as_workers": [], "completed_at": "", "main_done": False,
        "completion_note": "", "remaining_summary": "", "construction_iso": "", "construction_label": "",
        "as_received_date": "", "as_completed_date": "", "as_visit_date": "", "as_visit_label": "",
        "this_week": False, "remake": None,
    }


def test_empty_order_row(client, boss) -> None:
    order = add_order(customer_name="", phone="", address="서울 어딘가 3")
    assert ask(client)["orders"] == [_empty_row(order.id)]


def test_order_columns_fill_in_when_the_document_is_empty(client, boss) -> None:
    add_order(
        customer_name="시험손님칸만", manager_name="시험담당칸만", notes="비고만",
        erp_construction_date="2026-12-16",
    )
    row = ask(client)["orders"][0]
    assert row["customer_name"] == "시험손님칸만"
    assert row["manager_name"] == "시험담당칸만"
    assert row["address"] == "서울 어딘가 1"
    assert row["as_content_text"] == "비고만"
    assert (row["construction_iso"], row["construction_label"], row["this_week"]) == ("2026-12-16", "오늘", True)


def test_long_item_names_are_cut_at_eighty_letters(client, boss) -> None:
    add_order({"items": [{"product_name": "가" * 50}, {"product_name": "나" * 50}]})
    row = ask(client)["orders"][0]
    assert row["product_summary"] == "가" * 50 + ", " + "나" * 28
    assert row["items_label"] == "가" * 50 + " · " + "나" * 27


def test_unfinished_attempt_leaves_no_completion_note(client, boss) -> None:
    order = add_order()
    _attempt(order.id, "아직 하는 중", None)
    row = ask(client)["orders"][0]
    assert (row["completed_at"], row["completion_note"]) == ("", "")


def test_finished_attempt_without_a_note_has_an_empty_note(client, boss) -> None:
    order = add_order()
    _attempt(order.id, None, datetime.datetime(2026, 12, 15, 1, 0))
    row = ask(client)["orders"][0]
    assert (row["completed_at"], row["completion_note"]) == ("2026-12-15 10:00", "")


def test_error_answers_500_with_the_common_message_and_is_logged(client, boss, monkeypatch) -> None:
    def broken(*args: object, **kwargs: object) -> list:
        raise RuntimeError("시험 오류")

    logged: list[bool] = []
    for name in ("foms.api.cs.dashboard", "foms.areas.completion.routes.api"):
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError:
            continue
        monkeypatch.setattr(module, "log_handled_exception", lambda: logged.append(True))
    monkeypatch.setattr(*patch_target("load_as_visits"), broken)
    res = client.get("/api/orders/completion")
    assert res.status_code == 500
    body = res.get_json()
    assert (body["success"], body["error"]["code"]) == (False, "INTERNAL_ERROR")
    assert "시험 오류" not in res.get_data(as_text=True)
    assert logged == [True]


def _uid(number: int) -> str:
    """제품 번호. 36자가 아니면 번호로 치지 않는다."""
    return f"00000000-0000-4000-8000-{number:012d}"


def _joint_doc(shipment: dict, **more) -> dict:
    items = [
        {"uid": _uid(1), "product_name": "시험 안방장"}, {"uid": _uid(2), "product_name": "시험 신발장"},
        {"uid": _uid(3), "product_name": "시험 화장대"}, {"uid": _uid(4), "product_name": "시험 책장"},
        {"uid": _uid(5), "product_name": "시험 취소장", "cancel": {"at": "2026-12-01"}},
    ]
    return {"items": items, "schedule": {"construction": {"date": "2026-12-14"}},
            "workflow": {"stage": "COMPLETED"}, "shipment": shipment, **more}


_SPLIT = {_uid(1): ["시험기사일"], _uid(2): ["시험기사일", "시험기사이"], _uid(3): ["시험기사이"], _uid(4): [], _uid(5): ["시험기사삼"]}


@pytest.mark.parametrize("shipment", [
    {"construction_workers": ["시험기사일", "시험기사이"], "item_workers": _SPLIT},
    # AS 를 받으면 시공자 칸이 비고 본 시공자 칸으로 옮겨진다.
    {"construction_workers": [], "main_installers": ["시험기사일", "시험기사이"], "main_item_workers": _SPLIT},
])
def test_joint_installers_show_who_built_what(client, boss, shipment) -> None:
    add_order(_joint_doc(shipment), status="COMPLETED", erp_construction_date="2026-12-14")
    assert ask(client)["orders"][0]["worker_items"] == [
        {"name": "시험기사일", "items": ["시험 안방장", "시험 신발장"]},
        {"name": "시험기사이", "items": ["시험 신발장", "시험 화장대"]},
        {"name": "", "items": ["시험 책장"]},
    ]


def test_joint_installers_without_a_split_stay_as_names(client, boss) -> None:
    add_order(_joint_doc({"construction_workers": ["시험기사일", "시험기사이"]}), status="COMPLETED",
              erp_construction_date="2026-12-14")
    row = ask(client)["orders"][0]
    assert (row["workers"], row["worker_items"]) == (["시험기사일", "시험기사이"], [])


@pytest.mark.parametrize(("done", "left"), [
    ({}, ""),  # 한 번에 끝낸 집에는 '시공 끝' 표시가 없다
    ({_uid(1): {"date": "2026-12-14"}, _uid(2): {"date": "2026-12-14"}, _uid(3): {"date": "2026-12-14"}}, "12/14 시험 책장"),
])
def test_only_a_partly_built_order_has_something_left(client, boss, done, left) -> None:
    add_order(_joint_doc({}, item_construction_done=done), status="COMPLETED", erp_construction_date="2026-12-14")
    assert ask(client)["orders"][0]["remaining_summary"] == left
