"""정산 실무 목록이 틀린 날짜 · 틀린 문서 · 주소의 이상한 값을 어떻게 받는지 확인한다.

여기 적은 답은 지금 화면이 내는 답 그대로다. 500 이 나는 자리도 바꾸지 않는다.
"""
from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import Order

from tests.domains.test_auth_finance import _login, _make_user
from tests.domains.test_settlement_rows_behavior import (  # noqa: F401 — 뒤의 둘은 fixture 다
    NOON,
    URL,
    _order,
    _tables,
    at,
)


@pytest.fixture
def get(client: Any, at: Any) -> Any:
    """관리자로 들어가 2026-12-16 한낮에 목록 주소를 부르고 응답을 주는 함수."""
    _login(client, _make_user(role="ADMIN", team=None))

    def call(**query: str) -> Any:
        at(NOON)
        return client.get(URL, query_string=query)

    return call


@pytest.mark.parametrize(
    "written,shown,bucket",
    [
        ("2026-13-01", "", ""),
        ("2026-00-10", "", ""),
        ("2026-10-0a", "", ""),
        ("0000-01-01", "", ""),
        ("0001-01-01", "0001-01-01", "D91_PLUS"),
        ("9999-12-31", "9999-12-31", "LE7"),
    ],
)
def test_odd_construction_date_does_not_break_the_list(get: Any, written: str, shown: str, bucket: str) -> None:
    _order(completion=written)

    response = get()

    assert response.status_code == 200, response.get_data(as_text=True)
    row = response.get_json()["data"]["rows"][0]
    assert (row["completion_date"], row["aging"]) == (shown, bucket)


@pytest.mark.parametrize(
    "date_from,date_to",
    [("2026/10/01", "2026/10/31"), ("2026-13-01", "2026-12-31"), ("0000-01-01", "0000-12-31")],
)
def test_wrong_date_in_the_address_is_refused_in_korean(get: Any, date_from: str, date_to: str) -> None:
    response = get(date_from=date_from, date_to=date_to)

    assert response.status_code == 400
    wanted = f"date_from 은(는) 'YYYY-MM-DD' 형식의 실제 날짜여야 합니다: {date_from!r}"
    assert wanted in response.get_json().values()


def test_asking_without_login_goes_to_the_login_page(client: Any) -> None:
    response = client.get(URL)

    assert response.status_code == 302
    assert "/login" in response.headers["Location"]


@pytest.mark.parametrize(
    "document",
    ["5", {"totals": {"items_total": "inf"}}],
    ids=["document-is-a-string", "price-is-infinite"],
)
def test_broken_order_stays_a_server_error(app: Any, get: Any, monkeypatch: Any, document: Any) -> None:
    """400 으로 바꾸면 화면이 영어 오류 글을 그대로 보여 준다."""
    monkeypatch.setitem(app.config, "PROPAGATE_EXCEPTIONS", False)
    _order(doc={}, price=None)
    _break_document(document)

    assert get().status_code == 500


def test_superscript_date_is_read_before_the_money(get: Any) -> None:
    """시공일과 돈이 함께 틀리면 시공일에서 먼저 걸려 400 이다."""
    _order(completion="²026-11-01", doc={"totals": {"items_total": "inf"}})

    assert get().status_code == 400


def _break_document(document: Any) -> None:
    """방금 넣은 주문의 문서를 통째로 바꿔 놓는다."""
    order = db_session.query(Order).one()
    order.structured_data = document
    db_session.commit()
