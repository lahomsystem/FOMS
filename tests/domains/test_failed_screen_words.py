"""옛 코드: 등록 · 삭제 · 복원이 실패하면 컴퓨터가 쓴 글 대신 직원 말을 보여 준다."""

from __future__ import annotations

import logging

import pytest

import foms.web.orders.listing as listing_page
import foms.web.orders.trash as trash_page
from foms.core.db import db_session
from models import Order
from tests.support.session_login import login_new_user

RAW = "가짜 오류 글"
NEW_ORDER = "주문을 등록하지 못했습니다. 잠시 뒤 다시 해 주세요."
DELETE = "주문을 삭제하지 못했습니다. 잠시 뒤 다시 해 주세요."
RESTORE = "주문을 복원하지 못했습니다. 잠시 뒤 다시 해 주세요."
FORM = {"customer_name": "홍길동", "phone": "010-0000-0000", "address": "시험 주소", "product": "붙박이장"}


def _boom(*_args, **_kwargs):
    raise RuntimeError(RAW)


@pytest.fixture(autouse=True)
def _old_code(monkeypatch):
    monkeypatch.setenv("FOMS_NEW_AREAS", "")


def _press(client, path, form):
    login_new_user(client, "boss", name="홍길동")
    return client.post(path, data=form, follow_redirects=True).get_data(as_text=True)


def _stacks(caplog) -> list:
    return [r for r in caplog.records if r.name == "foms.error" and r.exc_info and RAW in str(r.exc_info[1])]


def _order() -> int:
    order = Order(received_date="2026-01-05", customer_name="홍길동", phone="010-0000-0000",
                  address="시험 주소", product="붙박이장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return order.id


@pytest.mark.parametrize(
    "module, name, path, form, words",
    [
        (listing_page, "_form_owner_user_id", "/add", FORM, NEW_ORDER),
        (trash_page, "get_user_by_id", "/delete/{order}", {}, DELETE),
        (trash_page, "log_access", "/restore_orders", {"selected_order": "1"}, RESTORE),
    ],
)
def test_computer_error_is_not_shown(client, monkeypatch, caplog, module, name, path, form, words):
    monkeypatch.setattr(module, name, _boom)
    with caplog.at_level(logging.ERROR, logger="foms.error"):
        page = _press(client, path.format(order=_order()), form)
    assert words in page
    assert RAW not in page
    assert _stacks(caplog)


def test_reason_for_staff_is_still_shown(client):
    page = _press(client, "/add", {**FORM, "sales_owner_id": "abc"})
    assert "영업 담당자 지정이 올바르지 않습니다." in page
    assert NEW_ORDER not in page
