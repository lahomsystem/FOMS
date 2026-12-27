"""새 코드가 남긴 바깥 일 · 캐시 · 브라우저에 담는 이름이 옛것과 같은지 본다."""
import importlib
from types import SimpleNamespace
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
)
from tests.areas.order_rules.shapes import (
    CROSS,
    DRAFT_PAYLOAD,
    NOW,
    ROOT,
    SIDES,
    WIZARD_DATA,
    make_order,
    make_user,
    module_of,
    seq,
)
from tests.support.new_names import find


@pytest.mark.parametrize("side", SIDES)
def test_thrown_away_draft_reserves_file_deletion(app, side):
    """버린 초안의 파일은 바깥 일 상자를 거쳐 지운다."""
    user_id = make_user().id
    key = f"new.shapes-{next(seq)}"
    wizard = module_of("wizard", side)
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
    order = make_order()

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


def test_saving_uses_the_same_queue_door(app, monkeypatch):
    """주소를 고치는 길은 옛 코드도 새 코드도 같은 함수로 대기열에 넣는다."""
    for name in ("foms.web.orders.edit", "foms.api.erp_orders_structured"):
        assert importlib.import_module(name).enqueue_geocode_order_address is queue.enqueue_geocode_order_address
    asked: list[int] = []
    monkeypatch.setattr(queue, "enqueue_geocode_order_address", asked.append)
    for name in ("foms.areas.order_edit.routes.page", "foms.areas.order_save.service.put_after"):
        importlib.import_module(name).enqueue_geocode_order_address(7)
    assert asked == [7, 7]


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
    order_id, user_id = make_order("MEASURE").id, make_user().id

    def write(db: Any, locked: list[Order]) -> dict[int, list[str]]:
        return {order_id: ["TRASH_INDEX"]}

    module_of("receipts", side).execute_order_mutation(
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
    writing, reading = module_of("cookie", writer), module_of("cookie", reader)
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
