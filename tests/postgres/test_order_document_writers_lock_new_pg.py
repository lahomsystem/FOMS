"""PostgreSQL 두 연결 — 새 코드도 저장 중인 주문을 기다렸다가 그 위에 적는다.

현금영수증 발행은 새 화면에서 빼기로 해 옛 코드에만 있다.
"""

from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy.orm import sessionmaker

from foms.areas.alimtalk.service import channel, send
from foms.areas.estimate.service import order_link
from foms.areas.naver.service import attach, repay_reconcile
from foms.areas.naver_act.service import ghost
from foms.areas.order_changes.service import undo_event
from foms.areas.order_edit.routes import page
from foms.areas.order_field.service import field_update
from foms.areas.order_quest.service import stage_quest
from foms.areas.order_stage.service import status, status_bulk
from tests.postgres.test_order_document_writers_lock_pg import (  # noqa: F401
    WRITINGS,
    bound_app,
    pg_app,
    press_while_someone_saves,
    send_notice_while_someone_saves,
)

#: 누르는 일마다 켤 구역 스위치와, 새 코드로 지나갔는지 보려고 세는 함수.
NEW_CODE = {
    "변경 되돌리기": ("order_changes", undo_event, "lock_order_row"),
    "알림톡 도착 확인": ("alimtalk", channel, "_save_channel"),
    "견적 연결 끊기": ("estimate", order_link, "_forget_estimate"),
    "할 일 만들기": ("order_quest", stage_quest, "lock_order_row"),
    "할 일 상태 바꾸기": ("order_quest", stage_quest, "lock_order_row"),
    "옛 주문 수정 화면": ("order_edit", page, "lock_order"),
    "실측 안내 보내기": ("alimtalk", send, "_record_history"),
    "주문 칸 하나 고치기": ("order_field", field_update, "lock_order_row"),
    "단계 바꾸기": ("order_stage", status, "lock_order_row"),
    "여러 주문 단계 바꾸기": ("order_stage", status_bulk, "lock_orders"),
    "재결제 예정 표시 끄기": ("naver_act", ghost, "_order_to_mark"),
    "재결제 받음": ("naver_act", ghost, "_order_to_mark"),
    "네이버 결제 붙이기": ("naver_act", attach, "_lock_live_order"),
    "재결제 정리": ("naver_act", repay_reconcile, "_order_to_reconcile"),
}


@pytest.fixture
def new_app(pg_engine, bound_app, monkeypatch) -> Any:  # noqa: F811
    """새 코드의 알림톡도 시험 DB 에 묶은 앱. 솔라피에는 보내지도 묻지도 않는다."""
    for sender in (channel, send):
        monkeypatch.setattr(sender, "_session_factory", sessionmaker(bind=pg_engine))
    monkeypatch.setattr(channel, "_solapi_lookup_channel", lambda _message_id: "SMS")
    monkeypatch.setattr(send, "_solapi_send", lambda **_message: "MSG-2")
    return bound_app


def test_only_the_cash_receipt_has_no_new_code() -> None:
    assert WRITINGS.keys() - NEW_CODE.keys() == {"현금영수증 발행"}


@pytest.mark.parametrize("name", NEW_CODE)
def test_new_code_keeps_what_another_person_is_saving(pg_engine, new_app, monkeypatch, name) -> None:
    switch, module, function = NEW_CODE[name]
    real, seen = getattr(module, function), []

    def counted(*given: Any, **named: Any) -> Any:
        seen.append(name)
        return real(*given, **named)

    monkeypatch.setenv("FOMS_NEW_AREAS", switch)
    monkeypatch.setattr(module, function, counted)

    press_while_someone_saves(pg_engine, new_app, name)

    assert seen == [name], "새 코드로 지나가지 않았다"


def test_new_notice_keeps_what_was_saved_while_the_vendor_answered(pg_engine, new_app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_NEW_AREAS", "alimtalk")
    send_notice_while_someone_saves(pg_engine, new_app, monkeypatch, send)
