"""고객이 받는 파일의 이름과 묶음의 한도: 옛 함수와 새 함수에 같은 값을 넣어 견준다."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import foms.api.share as old_share
import foms.areas.share.service.drawing_files as new_files
import foms.areas.share.service.history as new_history
import foms.areas.share.service.zip as new_zip
import foms.services.order_share_history as old_history
from db import db_session
from models import Order, OrderAttachment, OrderShareSnapshot


@pytest.mark.parametrize("names, expected", [
    (["a.png", "a.png", "a.png", "b"], ["a.png", "a (2).png", "a (3).png", "b"]),
    (["같음", "같음"], ["같음", "같음 (2)"]),
    (["orders/1/drawing/c.png", "폴더\\안\\d.png"], ["c.png", "d.png"]),
    (["", None, "???", "..."], ["도면-1", "도면-2", "도면-3", "도면-4"]),
])
def test_names_inside_the_zip(names, expected):
    for entry_name in (old_share._zip_entry_name, new_zip._zip_entry_name):
        used: set[str] = set()
        assert [entry_name(name, index, used) for index, name in enumerate(names, start=1)] == expected


@pytest.mark.parametrize("value", ["홍길동", "가" * 41, "가" * 40, " 홍/길:동 ", "", None, "///"])
def test_customer_name_inside_the_file_name(value):
    kept = new_files.safe_name_part(value, "고객")
    assert kept == old_share._safe_name_part(value, "고객")
    assert 0 < len(kept) <= 40


def test_zip_limits_are_the_same():
    assert new_zip.ZIP_MAX_TOTAL_BYTES == old_share._ZIP_MAX_TOTAL_BYTES
    assert new_zip._ZIP_SPOOL_MAX_BYTES == old_share._ZIP_SPOOL_MAX_BYTES


def test_drawing_without_a_name_is_called_by_its_key(app):
    with app.app_context():
        order = Order(received_date="2026-12-16", customer_name="김철수", phone="010-0000-0000", address="서울",
                      product="붙박이장", status="RECEIVED", structured_data={})
        db_session.add(order)
        db_session.flush()
        folder = f"orders/{order.id}/drawing"
        order.structured_data = {"drawing_current_files": [{"key": f"{folder}/second.png"}, "틀린 꼴", {}]}
        db_session.add(OrderAttachment(order_id=order.id, filename="", file_type="image", file_size=1,
                                       category="drawing", storage_key=f"{folder}/first.png"))
        db_session.commit()
        found = new_files.collect_drawing_files(order)
        assert found == old_share._collect_drawing_files(order)
        assert [item["filename"] for item in found] == ["first.png", "second.png"]


@pytest.mark.parametrize("module", [old_history, new_history])
@pytest.mark.parametrize("kind, snapshot", [("drawing", {"total": 1}), (None, {"total": 1}), ("estimate", {}),
                                            ("estimate", None), ("estimate", ["total"])])
def test_view_without_a_contract_is_not_recorded(app, module, kind, snapshot):
    with app.app_context():
        row = SimpleNamespace(id=1, order_id=1, kind=kind)
        assert module.record_snapshot_view(db_session, row, snapshot) is None
        assert not [new for new in db_session.new if isinstance(new, OrderShareSnapshot)]
