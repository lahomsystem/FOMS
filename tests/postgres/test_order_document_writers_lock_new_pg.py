"""PostgreSQL 두 연결 — 새 코드도 저장 중인 주문을 기다렸다가 그 위에 적는다.

현금영수증 발행은 새 화면에서 빼기로 해 옛 코드에만 있다.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import sessionmaker

from foms.areas.alimtalk.service import channel
from foms.areas.estimate.service import order_link
from foms.areas.order_changes.service import undo_event
from foms.areas.order_edit.routes import page
from foms.areas.order_quest.service import stage_quest
from tests.postgres.test_order_document_writers_lock_pg import (  # noqa: F401
    WRITINGS,
    bound_app,
    pg_app,
    press_while_someone_saves,
)

#: 누르는 일마다 켤 구역 스위치와, 새 코드로 지나갔는지 보려고 세는 함수.
NEW_CODE = {
    "변경 되돌리기": ("order_changes", undo_event, "lock_order_row"),
    "알림톡 도착 확인": ("alimtalk", channel, "_save_channel"),
    "견적 연결 끊기": ("estimate", order_link, "_forget_estimate"),
    "할 일 만들기": ("order_quest", stage_quest, "lock_order_row"),
    "할 일 상태 바꾸기": ("order_quest", stage_quest, "lock_order_row"),
    "옛 주문 수정 화면": ("order_edit", page, "lock_order"),
}


def test_only_the_cash_receipt_has_no_new_code() -> None:
    assert WRITINGS.keys() - NEW_CODE.keys() == {"현금영수증 발행"}


@pytest.mark.parametrize("name", NEW_CODE)
def test_new_code_keeps_what_another_person_is_saving(pg_engine, bound_app, monkeypatch, name) -> None:  # noqa: F811
    switch, module, function = NEW_CODE[name]
    real, seen = getattr(module, function), []

    def counted(*given: Any) -> Any:
        seen.append(name)
        return real(*given)

    monkeypatch.setenv("FOMS_NEW_AREAS", switch)
    monkeypatch.setattr(module, function, counted)
    monkeypatch.setattr(channel, "_session_factory", sessionmaker(bind=pg_engine))
    monkeypatch.setattr(channel, "_solapi_lookup_channel", lambda _message_id: "SMS")

    press_while_someone_saves(pg_engine, bound_app, name)

    assert seen == [name], "새 코드로 지나가지 않았다"
