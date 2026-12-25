"""새 코드가 남긴 것을 옛 코드가 그대로 읽는지, 저장되는 이름과 모양이 그대로인지 본다.

새 코드를 켰다가 끄면 그사이 쌓인 주문 문서 · 쓰다 만 주문 · 영수증 · 예약된 일을 옛 코드가 읽는다. 그래서 두 코드를 나란히
불러 한쪽이 쓴 것을 다른 쪽으로 읽고, 적힌 모양은 이 파일에 굳혀 둔 값과 견준다.
"""
from __future__ import annotations

import datetime
import importlib
import itertools
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import Any

import pytest
from flask import session

from db import db_session
from foms.services.common import dashboard_cache
from foms.services.jobs import queue, tasks
from foms.services.order_geocode_outbox import enqueue_order_address_geocode
from models import (
    DomainSideEffectOutbox,
    Order,
    OrderDraft,
    OrderEvent,
    OrderMutationReceipt,
)
from tests.support.client_helpers import client_for_user_id
from tests.support.new_names import find
from tests.support.quest_seed import confirm_quest_open
from tests.support.users import create_user

ROOT = Path(__file__).resolve().parents[3]
NOW = datetime.datetime(2030, 5, 10, 9, 30, 0)
SIDES = ("옛", "새")
CROSS = (("옛", "새"), ("새", "옛"))
_seq = itertools.count(1)

#: 이름 → (옛 모듈, 새 모듈)
MODULES = {
    "quests": ("foms.services.orders.erp_policy_quests", "foms.areas.order_rules.service.quest_policy"),
    "wizard": ("foms.api.erp_order_draft", "foms.areas.order_new.service.draft_payload"),
    "autosave": ("foms.api.erp_orders_structured", "foms.areas.order_save.service.draft_session"),
    "drafts": ("foms.services.order_draft_service", "foms.areas.order_new.service.drafts"),
    "receipts": ("foms.services.orders.revision", "foms.areas.order_rules.service.mutation"),
    "moves": ("foms.services.orders.order_transition_service", "foms.areas.order_rules.service.transition"),
    "commands": ("foms.services.orders.order_transition_service", "foms.areas.order_rules.service.transition_commands"),
    "cookie": ("foms.api.orders.draft_session", "foms.areas.order_save.service.draft_cookie"),
}


def _module(name: str, side: str) -> ModuleType:
    """이름에 맞는 옛 모듈이나 새 모듈."""
    return importlib.import_module(MODULES[name][SIDES.index(side)])


def _user(role: str = "ADMIN") -> Any:
    """시험마다 겹치지 않는 사람."""
    return create_user(username=f"shapes_{next(_seq)}", role=role, team="CS")


def _order(stage: str = "RECEIVED", **document: Any) -> Order:
    """그 단계에 있는 주문 하나."""
    order = Order(
        received_date="2030-05-01",
        customer_name="홍길동",
        phone="010-0000-0000",
        address="서울 시험로 1",
        product="붙박이장",
        status=stage,
        erp_stage_code=stage,
        is_erp_order=True,
        structured_data={"workflow": {"stage": stage}, **document},
    )
    db_session.add(order)
    db_session.commit()
    return order


# 주문 문서

WIZARD_DATA = {
    "customer_name": "홍길동",
    "phone": "010-0000-0000",
    "address": "서울 시험로 1",
    "orderer": "시험 발주사",
    "deposit": "100,000",
    "items": [
        {
            "product_name": "붙박이장",
            "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2300"}],
            "color": "흰색",
            "price": "1,000,000",
        }
    ],
    "schedule": {
        "measurement_date": "2030-05-12",
        "measurement_time": "10:00",
        "construction_date": "2030-05-20",
        "construction_time": "09:00",
        "load_date": "2030-05-19",
        "sales_manager": "시험 담당",
        "construction_manager": "시험 시공",
        "notes": "메모",
    },
    "flags": {"regional_order": True, "urgent": True, "urgent_reason": "입주", "factory2": True},
}

WIZARD_DOCUMENT = {
    "parties": {
        "customer": {"name": "홍길동", "phone": "010-0000-0000"},
        "orderer": {"name": "시험 발주사"},
        "manager": {"name": "시험 담당"},
    },
    "site": {"address_full": "서울 시험로 1"},
    "items": [
        {
            "product_name": "붙박이장",
            "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2300"}],
            "internal": "",
            "color": "흰색",
            "option_detail": "",
            "handle": "",
            "misc": "",
            "price": "1,000,000",
            "measurement_date": "",
            "construction_date": "",
            "extra_input": "",
            "attachments": [],
        }
    ],
    "workflow": {"stage": "MEASURE"},
    "schedule": {
        "measurement": {"date": "2030-05-12", "time": "10:00"},
        "construction": {"date": "2030-05-20", "time": "09:00"},
        "load": {"date": "2030-05-19"},
    },
    "meta": {"wizard_v1": True},
    "assignments": {"construction_manager": "시험 시공"},
    "notes": "메모",
    "flags": {"urgent": True, "urgent_reason": "입주", "factory2": True},
    "payment": {"deposit": 100000},
    "totals": {
        "items_total": 1000000,
        "deposit_amount": 100000,
        "discount_amount": 0,
        "balance_amount": 900000,
        "final_amount": 900000,
    },
}


@pytest.mark.parametrize("side", SIDES)
def test_new_order_document(app, side):
    """새 주문 화면이 만드는 주문 문서의 칸 이름과 값."""
    with app.app_context():
        document = find(_module("wizard", side), "_draft_payload_to_structured")(WIZARD_DATA)
    changed_at = document["workflow"].pop("stage_updated_at")

    assert datetime.datetime.fromisoformat(changed_at).tzinfo is None
    assert document == WIZARD_DOCUMENT


@pytest.mark.parametrize("side", SIDES)
def test_autosaved_order_document(app, side):
    """자동 저장이 만드는 초안 주문의 문서와 열."""
    user = _user()
    with app.test_request_context():
        session["user_id"] = user.id
        order = _module("autosave", side)._create_session_draft(db_session, "token-1")
        document = dict(order.structured_data)

    assert set(document["workflow"]) == {"stage", "stage_updated_at"}
    assert document["workflow"]["stage"] == "RECEIVED"
    assert {key: value for key, value in document.items() if key != "workflow"} == {
        "flags": {"urgent": False},
        "assignments": {},
        "schedule": {},
        "meta": {"draft": True, "created_via": "ADD_ORDER_AUTOSAVE", "draft_token": "token-1"},
    }
    assert (order.status, order.is_erp_order, order.structured_schema_version) == ("DRAFT", True, 1)


@pytest.mark.parametrize("writer, reader", CROSS)
def test_autosaved_order_is_found_by_its_token(app, writer, reader):
    """한쪽이 만든 초안 주문을 다른 쪽이 토큰으로 찾는다."""
    finders = {
        "옛": importlib.import_module("foms.api.erp_orders_structured"),
        "새": importlib.import_module("foms.areas.order_save.service.draft_session"),
    }
    user = _user()
    token = f"token-{next(_seq)}"
    with app.test_request_context():
        session["user_id"] = user.id
        made = _module("autosave", writer)._create_session_draft(db_session, token)
        found = find(finders[reader], "_find_existing_draft_by_token")(db_session, token)

        assert found is not None and found.id == made.id


# 단계 할 일

BY_PERSON = {"approved": False, "approved_by": None, "approved_by_name": None, "approved_at": None}
BY_TEAM = {"approved": False, "approved_by": None, "approved_at": None}
QUEST_KEYS = [
    "stage", "title", "description", "owner_team", "owner_person", "status", "required_approvals",
    "team_approvals", "approval_mode", "assignee_approval", "created_at", "updated_at",
]


@pytest.mark.parametrize("side", SIDES)
@pytest.mark.parametrize(
    "stage, mode, approval",
    [("RECEIVED", "team", None), ("MEASURE", "assignee", BY_PERSON), ("CONFIRM", "assignee", BY_PERSON)],
)
def test_stage_quest_shape(app, side, stage, mode, approval):
    """단계 할 일 한 줄의 칸 이름과 처음 값."""
    quest = _module("quests", side).create_quest_from_template(stage, "시험 담당", {})

    assert list(quest) == QUEST_KEYS
    assert (quest["stage"], quest["status"], quest["owner_person"]) == (stage, "OPEN", "시험 담당")
    assert (quest["approval_mode"], quest["assignee_approval"]) == (mode, approval)
    teams = quest["required_approvals"] if mode == "team" else []
    assert quest["required_approvals"]
    assert quest["team_approvals"] == {team: BY_TEAM for team in teams}


@pytest.mark.parametrize("writer, reader", CROSS)
@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "CONFIRM"])
def test_stage_quest_is_read_by_the_other_side(app, writer, reader, stage):
    """한쪽이 만든 할 일의 승인을 다른 쪽이 센다."""
    quest = _module("quests", writer).create_quest_from_template(stage, None, {})
    document = {"workflow": {"stage": stage}, "quests": [quest]}
    check = _module("quests", reader).check_quest_approvals_complete

    done, missing = check(document, stage)
    assert not done and missing

    for row in quest["team_approvals"].values():
        row["approved"] = True
    if quest["assignee_approval"]:
        quest["assignee_approval"]["approved"] = True
    assert check(document, stage) == (True, [])


def test_quest_closed_by_hand(app):
    """관리자가 손으로 끝낸 할 일에는 누가 언제 왜 끝냈는지가 남는다."""
    user_id, order_id = _user().id, _order("CONFIRM", quests=[confirm_quest_open()]).id
    client = client_for_user_id(app, user_id)

    answer = client.put(f"/api/orders/{order_id}/quest/status", json={"status": "COMPLETED", "reason": "전화로 확인"})

    assert answer.status_code == 200, answer.get_data(as_text=True)
    db_session.expire_all()
    quest = db_session.get(Order, order_id).structured_data["quests"][0]
    assert quest["status"] == "COMPLETED"
    assert set(quest) == {*confirm_quest_open(), "updated_at", "completed_at", "manual_status"}
    at = quest["manual_status"].pop("at")
    assert at == quest["completed_at"]
    assert quest["manual_status"] == {"status": "COMPLETED", "by": user_id, "reason": "전화로 확인"}


# 쓰다 만 주문

DRAFT_PAYLOAD = {"schema_version": 1, "step": 2, "data": WIZARD_DATA}


@pytest.mark.parametrize("writer, reader", CROSS)
def test_half_written_order(app, writer, reader):
    """한쪽이 저장한 쓰다 만 주문을 다른 쪽이 읽고, 받은 시각을 되돌려 보내 이어 저장한다."""
    user = _user()
    key = f"new.shapes-{next(_seq)}"
    saved = _module("drafts", writer).upsert_draft(
        db_session, user_id=user.id, draft_key=key, step=2, payload=DRAFT_PAYLOAD
    )
    db_session.commit()
    row = db_session.query(OrderDraft).filter_by(user_id=user.id, draft_key=key).one()
    assert (row.id, row.step, row.schema_version, row.order_id) == (saved.id, 2, 1, None)
    assert row.payload == DRAFT_PAYLOAD

    other = _module("drafts", reader)
    answer = other.draft_to_api_dict(row)
    assert set(answer) == {"draft_key", "step", "payload", "schema_version", "updated_at", "order_id"}
    assert answer["payload"] == DRAFT_PAYLOAD
    assert answer["updated_at"] == row.updated_at.strftime("%Y-%m-%d %H:%M:%S")

    again = other.upsert_draft(
        db_session, user_id=user.id, draft_key=key, step=3,
        payload={**DRAFT_PAYLOAD, "step": 3}, if_match=answer["updated_at"],
    )
    assert (again.id, again.step, again.payload["step"]) == (row.id, 3, 3)
    with pytest.raises(other.OrderDraftConflictError):
        other.upsert_draft(
            db_session, user_id=user.id, draft_key=key, step=1,
            payload=DRAFT_PAYLOAD, if_match="2001-01-01 00:00:00",
        )


@pytest.mark.parametrize("side", SIDES)
def test_half_written_order_lifetime_and_keys(app, side):
    """쓰다 만 주문이 남는 동안, 꼭 있어야 하는 칸, 보낸 기록의 이름."""
    drafts = _module("drafts", side)

    assert drafts._expires_at_for_key("new.1", NOW) - NOW == datetime.timedelta(days=7)
    assert drafts._expires_at_for_key("edit.1", NOW) - NOW == datetime.timedelta(hours=24)
    for key in ("schema_version", "step", "data"):
        with pytest.raises(ValueError, match=key):
            drafts.validate_draft_payload({k: v for k, v in DRAFT_PAYLOAD.items() if k != key})
    assert drafts.SEND_KIND_ALIMTALK == "alimtalk_measurement"
    assert drafts.SEND_KIND_CHANNEL_MEASURE == "channeltalk_push_measure_room"


@pytest.mark.parametrize("writer, reader", CROSS)
def test_half_written_order_send_history(app, writer, reader):
    """한쪽이 적은 보낸 기록을 다른 쪽이 읽는다."""
    user = _user()
    key = f"new.shapes-{next(_seq)}"
    writing = _module("drafts", writer)
    writing.upsert_draft(db_session, user_id=user.id, draft_key=key, step=1, payload={**DRAFT_PAYLOAD, "step": 1})
    writing.record_draft_send(
        db_session, draft_key=key, user_id=user.id, kind="alimtalk_measurement", entry={"sent": True}
    )
    db_session.commit()

    history = _module("drafts", reader).get_draft_send_history(db_session, draft_key=key, user_id=user.id)
    assert history == {"alimtalk_measurement": {"sent": True}}


# 저장 영수증


def _save_with_key(side: str, order_id: int, user_id: int, key: str, **more: Any) -> Any:
    """같은 열쇠로 주문을 한 번 저장한다. 업무 변경은 메모 한 줄이다."""

    def write(_session: Any, locked: list[Order]) -> dict[int, list[str]]:
        locked[0].notes = f"{side} 코드가 씀"
        return {locked[0].id: ["ORDERS_INDEX"]}

    result = _module("receipts", side).execute_order_mutation(
        db_session, actor_user_id=user_id, policy_id="SHAPES_STAY", order_ids=[order_id],
        scope_hash="a" * 64, request_hash="b" * 64, mutation=write, idempotency_key=key, now=NOW, **more,
    )
    db_session.commit()
    return result


@pytest.mark.parametrize("writer, reader", CROSS)
def test_save_receipt(app, writer, reader):
    """한쪽이 남긴 영수증으로 다른 쪽이 같은 답을 돌려주고 주문은 다시 고치지 않는다."""
    user_id, order_id, key = _user().id, _order().id, f"receipt-{next(_seq)}"
    before = db_session.get(Order, order_id).mutation_version

    first = _save_with_key(writer, order_id, user_id, key)
    row = db_session.query(OrderMutationReceipt).filter_by(idempotency_key=key).one()
    assert first.body == {
        "mutation_receipt": str(row.read_receipt_id),
        "resources": [
            {"order_id": order_id, "resulting_version": before + 1, "changed_cache_families": ["ORDERS_INDEX"]}
        ],
    }
    assert (row.actor_user_id, row.policy_id, row.response_status) == (user_id, "SHAPES_STAY", 200)
    assert (row.scope_hash, row.request_hash) == ("a" * 64, "b" * 64)
    assert row.response_body == first.body
    assert row.resulting_versions == {str(order_id): before + 1}
    assert row.read_expires_at == NOW + datetime.timedelta(minutes=2)
    assert row.expires_at == NOW + datetime.timedelta(hours=24)

    second = _save_with_key(reader, order_id, user_id, key)
    assert (second.replayed, second.body) == (True, first.body)
    order = db_session.get(Order, order_id)
    assert (order.notes, order.mutation_version) == (f"{writer} 코드가 씀", before + 1)
    assert db_session.query(OrderMutationReceipt).filter_by(idempotency_key=key).count() == 1


# 단계 옮기기와 바깥 일 상자

EFFECTS = {
    "REQUEST_MEASUREMENT": ("STATE_REQUEST_MEASUREMENT", "MEASUREMENT_REQUESTED", "STAGE_NOTIFICATION"),
    "COMPLETE_MEASUREMENT": ("STATE_COMPLETE_MEASUREMENT", "MEASUREMENT_COMPLETED", "STAGE_NOTIFICATION"),
    "CUSTOMER_CONFIRM": ("STATE_CUSTOMER_CONFIRM", "CUSTOMER_CONFIRMED", "STAGE_NOTIFICATION"),
    "SET_LOGISTICS_STATUS": ("STATE_SET_LOGISTICS_STATUS", "LOGISTICS_STATUS_CHANGED", "LOGISTICS_NOTIFICATION"),
    "HOLD_ORDER": ("STATE_HOLD_ORDER", "ORDER_HELD", "HOLD_NOTIFICATION"),
    "RELEASE_HOLD": ("STATE_RELEASE_HOLD", "ORDER_HOLD_RELEASED", "HOLD_NOTIFICATION"),
}


@pytest.mark.parametrize("side", SIDES)
def test_outside_work_names(app, side):
    """단계를 옮길 때 예약하는 바깥 일의 이름."""
    registry = _module("commands", side).COMMAND_REGISTRY

    names = {key: (row.policy_id, row.event_type, row.effect_type) for key, row in registry.items() if key in EFFECTS}
    assert names == EFFECTS


def _move(side: str, order_id: int, user_id: int, command: str, start: str, end: str) -> Any:
    """명령 하나로 주문을 옮긴다."""
    result = _module("moves", side).transition_order(
        db_session, command_id=command, order_id=order_id, actor_user_id=user_id, expected_from=start,
        target_value=end, scope_hash="a" * 64, request_hash="b" * 64, reason="시험", now=NOW,
    )
    db_session.commit()
    return result


@pytest.mark.parametrize("writer, reader", CROSS)
def test_held_order_is_released_by_the_other_side(app, writer, reader):
    """한쪽이 보류한 주문을 다른 쪽이 푼다. 예약된 바깥 일의 몸통도 그대로다."""
    user_id, order_id = _user().id, _order("MEASURE").id

    held = _move(writer, order_id, user_id, "HOLD_ORDER", "NONE", "HELD")
    freed = _move(reader, order_id, user_id, "RELEASE_HOLD", "HELD", "NONE")

    for result, command, start, end in (
        (held, "HOLD_ORDER", "NONE", "HELD"), (freed, "RELEASE_HOLD", "HELD", "NONE"),
    ):
        row = db_session.get(DomainSideEffectOutbox, result.outbox_id)
        assert (row.source_domain, row.order_event_id) == ("ORDER_EVENT", result.event_id)
        assert row.effect_type == "HOLD_NOTIFICATION"
        assert row.dedupe_key == f"HOLD_NOTIFICATION:{result.event_id}"
        assert row.payload == {"order_id": order_id, "command": command, "axis": "HOLD", "from": start, "to": end}
        assert db_session.get(OrderEvent, result.event_id).payload == {
            "command": command, "axis": "HOLD", "from": start, "to": end,
            "reason": "시험", "source_screen": None, "emergency_override": False,
        }


def test_both_sides_leave_the_same_document_after_a_move(app):
    """같은 주문을 같은 때에 옮기면 두 코드가 남기는 문서가 똑같다."""
    user_id = _user().id
    left = {}
    for side in SIDES:
        order_id = _order("RECEIVED").id
        _move(side, order_id, user_id, "REQUEST_MEASUREMENT", "RECEIVED", "MEASURE")
        _move(side, order_id, user_id, "HOLD_ORDER", "NONE", "HELD")
        left[side] = db_session.get(Order, order_id).structured_data

    assert left["옛"] == left["새"]
    at = "2030-05-10T09:30:00"
    assert left["새"] == {
        "workflow": {
            "stage": "MEASURE",
            "stage_updated_at": at,
            "hold": {"active": True, "held_at": at, "held_by": user_id, "reason": "시험"},
        }
    }


@pytest.mark.parametrize("side", SIDES)
def test_thrown_away_draft_reserves_file_deletion(app, side):
    """버린 초안의 파일은 바깥 일 상자를 거쳐 지운다."""
    user_id = _user().id
    key = f"new.shapes-{next(_seq)}"
    wizard = _module("wizard", side)
    folder = wizard.draft_attachment_folder(user_id, key)
    data = {**WIZARD_DATA, "items": [{"attachments": [{"tmp_key": f"{folder}/a.jpg"}, {"tmp_key": "orders/1/b.jpg"}]}]}
    row = OrderDraft(
        user_id=user_id, draft_key=key, step=1, payload={**DRAFT_PAYLOAD, "data": data}, schema_version=1,
        expires_at=NOW,
    )
    db_session.add(row)
    db_session.flush()

    assert find(wizard, "_enqueue_draft_attachment_cleanup")(db_session, user_id, key, row) == 1
    waiting = db_session.query(DomainSideEffectOutbox).filter_by(dedupe_key=f"order_draft:{row.id}:0").one()
    assert (waiting.source_domain, waiting.effect_type) == ("WIZARD_PENDING", "STORAGE_DELETE")
    assert waiting.payload == {"object_key": f"{folder}/a.jpg", "order_id": None}


def test_address_lookup_is_reserved_by_the_same_name(app):
    """주소가 바뀌면 좌표 찾기를 같은 이름으로 예약한다."""
    order = _order()

    row = enqueue_order_address_geocode(db_session, order, address="서울 시험로 2", actor_user_id=None, now=NOW)

    assert (row.source_domain, row.effect_type) == ("ORDER_EVENT", "GEOCODE")
    assert row.dedupe_key == f"GEOCODE:{row.order_event_id}"
    assert row.payload == {"order_id": order.id, "address": "서울 시험로 2"}
    assert db_session.get(OrderEvent, row.order_event_id).event_type == "ADDRESS_CHANGED"


# 대기열


def test_queued_address_lookup(app, monkeypatch):
    """대기열에 넣는 함수 길과 넘기는 값. 이미 쌓인 일도 이 길로 불린다."""
    sent = []
    monkeypatch.setattr(
        queue, "get_rq_queue", lambda: SimpleNamespace(enqueue=lambda *args, **kwargs: sent.append((args, kwargs)))
    )

    assert queue.enqueue_geocode_order_address("7") is True
    assert sent == [(("foms.services.jobs.tasks.geocode_order_address", 7), {"job_timeout": "2m"})]
    assert callable(tasks.geocode_order_address)


@pytest.mark.parametrize(
    "module",
    ["foms.web.orders.edit", "foms.api.erp_orders_structured",
     "foms.areas.order_edit.routes.page"],
)
def test_saving_uses_the_same_queue_door(app, module):
    """주소를 고치는 길은 옛 코드도 새 코드도 같은 함수로 대기열에 넣는다."""
    assert importlib.import_module(module).enqueue_geocode_order_address is queue.enqueue_geocode_order_address


# 현황판 캐시


def test_dashboard_cache_keys(app):
    """현황판 캐시 열쇠의 모양과 갈래 이름."""
    key = dashboard_cache.build_dashboard_cache_key("orders", "summary_counts", {"b": 1, "a": "가"})

    assert key == "foms:dashcache:v1:orders:summary_counts:6a338187fb939bcfaae6"
    names = {name: value for name, value in vars(dashboard_cache).items() if name.startswith("DASHBOARD_FAMILY_")}
    assert sorted(names.values()) == [
        "construction", "drawing", "history", "measurement", "orders", "production", "shipment",
    ]


@pytest.mark.parametrize("side", SIDES)
def test_save_marks_the_same_dashboard_cache(app, side):
    """저장한 뒤 비울 현황판을 같은 자리에 같은 모양으로 적는다."""
    order_id, user_id = _order("MEASURE").id, _user().id

    def write(db: Any, locked: list[Order]) -> dict[int, list[str]]:
        return {order_id: ["TRASH_INDEX"]}

    _module("receipts", side).execute_order_mutation(
        db_session, actor_user_id=user_id, policy_id="SHAPES_STAY", order_ids=[order_id],
        scope_hash="a" * 64, request_hash="b" * 64, mutation=write, now=NOW,
    )
    mark = db_session().info.get("foms_dashcache_mutation_intent")
    db_session.rollback()

    assert mark == {"broad": True, "stages": ["MEASURE", "MEASURE", "MEASURE"]}


# 세션에 둔 임시 저장


@pytest.mark.parametrize("writer, reader", CROSS)
def test_draft_numbers_in_the_session(app, writer, reader):
    """한쪽이 세션에 적은 초안 번호를 다른 쪽이 읽고 지운다."""
    writing, reading = _module("cookie", writer), _module("cookie", reader)
    with app.test_request_context():
        for number in (11, 12, 13, 14, 15):
            writing.use_draft(number)
        assert dict(session) == {"erp_draft_order_id": 15, "erp_waiting_draft_ids": [14, 13, 12]}
        assert reading.current_draft_id() == 15
        assert reading.known_draft_ids() == [15, 14, 13, 12]

        reading.forget_draft(15)
        assert dict(session) == {"erp_waiting_draft_ids": [14, 13, 12]}
        reading.use_draft(13)
        writing.hold_current_draft()
        assert dict(session) == {"erp_waiting_draft_ids": [13, 14, 12]}


# 브라우저에 둔 것

BROWSER_KEYS = [
    ("static/js/orders/erp-order-autosave.js", 'var LS_KEY_PREFIX = "foms:erp-add-autosave:v1";'),
    ("static/js/orders/erp-order-autosave.js", 'return uid ? LS_KEY_PREFIX + ":u" + uid : LS_KEY_PREFIX + ":anon";'),
    (
        "static/js/orders/erp-order-autosave.js",
        'return LS_KEY_PREFIX + ":edit:" + (uid ? "u" + uid : "anon") + ":o" + resolvedEditOrderId();',
    ),
    ("static/js/orders/erp-order-autosave.js", 'return workStorageKey() + ":waiting";'),
    ("static/js/orders/estimate-table-columns.js", "var STORAGE_KEY = 'foms.estimatePane.columnWidths.v1';"),
    (
        "static/js/orders/dashboard/erp-dashboard-detail-dom.js",
        "storageKey: 'foms:erp-dashboard:boundary-widths:v2'",
    ),
    ("static/js/orders/erp-order-shared.js", "sessionStorage.setItem('foms:reload-order-list-after-erp-save'"),
    ("static/js/orders/as-receive-draft.js", "const DB_NAME = 'foms-as-receive-draft';"),
    ("static/js/orders/as-receive-draft.js", "const STORE = 'drafts';"),
    ("static/js/foms/erp-quest-approve.js", "var RESTORE_KEY = 'foms:quest-approve:restore';"),
    ("static/js/foms/mobile-detail-delete.js", "var UNDO_KEY = 'foms:mdel:undo';"),
]


@pytest.mark.parametrize("path, line", BROWSER_KEYS)
def test_browser_storage_keys(path, line):
    """브라우저에 남아 있는 작업본과 칸 너비를 찾는 열쇠."""
    assert line in (ROOT / path).read_text(encoding="utf-8")
