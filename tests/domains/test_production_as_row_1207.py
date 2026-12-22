"""생산 첫 화면 AS 주문 줄(사장님 2026-12-07 "AS 는 별도로 표시해 줘 · 도면도 AS 도면 · 없으면 AS 내용").

(a) AS 도면 파일 2개 → 'AS 도면 2장' 과 AS 칩 (b) 도면 없음 + 접수 내용 → 'AS: …' (c) 일반 주문은 AS 칩 · AS 글 없음(음성 대조군).
"""

from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from foms.services.orders.as_drawing import as_drawing_files
from foms.services.production.as_row import as_drawing_label
from foms.services.production.lang import EN
from db import db_session
from models import OrderAttachment
from tests.domains.test_production_home_tabs import HOME, _add_order, _make_user
from tests.support.production_home_step_panel_seed import set_cookies

PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}  # 마우스 기기 = PC 판(태블릿 날짜 판 · 전체 판은 기본)

_AS_FILES = [
    {"key": "orders/1/as/a.png", "filename": "a.png", "sheet_id": "s1"},
    {"key": "orders/1/as/b.png", "filename": "b.png", "sheet_id": "s2"},
]


def _make_as(order, *, files=None, content: str = "") -> None:
    """주문을 AS 계열 상태로 바꾸고 AS 도면 차수 · 접수 내용을 넣는다(단계는 생산 그대로)."""
    sd = copy.deepcopy(order.structured_data)
    if files is not None:
        sd["as_drawing"] = {"rounds": [{"round_id": "asd_1", "status": "CONFIRMED", "files": files}]}
    if content:
        sd["shipment"] = {"as_content": content}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.status = "AS_RECEIVED"
    db_session.commit()


def _html(client, query: str = "") -> str:
    return client.get(HOME + query).get_data(as_text=True)


def test_AS_주문_도면_칸은_AS_도면_장수와_AS_칩(client) -> None:
    _make_user(client, "as_row_a", "PRODUCTION")
    _make_as(_add_order("PRODUCTION", "김소현에이에스", 1, with_run=True), files=_AS_FILES, content="문짝 틀어짐")
    for query in ("", "?tab=all"):
        html = _html(client, query)
        assert "김소현에이에스" in html, query
        assert "AS 도면 2장" in html and 'class="fph-as">AS</em>' in html, query
        assert "문짝 틀어짐" not in html, query  # AS 도면이 있으면 내용 글은 도면 자리에 안 나온다


def test_사무실이_올린_AS_도면도_장수에_든다(client) -> None:
    _make_user(client, "as_row_office", "PRODUCTION")
    order = _add_order("PRODUCTION", "정사무에이에스", 1, with_run=True)
    _make_as(order, content="문짝 틀어짐")
    db_session.add(OrderAttachment(order_id=order.id, filename="o.png", file_type="image", file_size=1, category="as",
                                   as_kind="drawing", storage_key="orders/office/o.png"))
    db_session.commit()
    html = _html(client)
    assert "AS 도면 1장" in html and "AS: 문짝 틀어짐" not in html


def test_PC_판도_AS_칩과_도면_칸(client) -> None:
    _make_user(client, "as_row_pc", "PRODUCTION")
    set_cookies(client, PC)
    _make_as(_add_order("PRODUCTION", "김소현피씨", 1, with_run=True), files=_AS_FILES)
    _make_as(_add_order("PRODUCTION", "박내용피씨", 1, with_run=True), content="문짝 틀어짐")
    _add_order("PRODUCTION", "일반피씨", 1, with_run=True)
    for query in ("", "?tab=all"):
        html = _html(client, query)
        assert 'class="fpc-dw is-as"' in html and "fpc-r" in html, query
        assert "AS 도면 2장" in html and "AS: 문짝 틀어짐" in html, query
        assert html.count('class="fph-as">AS</em>') == 2, query  # 일반 주문 줄에는 칩이 없다


def test_AS_도면_없으면_도면_자리에_AS_내용(client) -> None:
    _make_user(client, "as_row_b", "PRODUCTION")
    _make_as(_add_order("PRODUCTION", "박내용에이에스", 1, with_run=True), content="문짝 틀어짐")
    html = _html(client)
    assert "AS: 문짝 틀어짐" in html and 'class="fph-as">AS</em>' in html
    assert "AS 도면 없음" not in html and "AS 도면 2장" not in html


def test_AS_도면도_내용도_없으면_AS_도면_없음(client) -> None:
    _make_user(client, "as_row_c", "PRODUCTION")
    _make_as(_add_order("PRODUCTION", "최빈에이에스", 1, with_run=True))
    assert "AS 도면 없음" in _html(client)


def test_일반_주문은_AS_칩도_AS_글도_없다(client) -> None:
    _make_user(client, "as_row_d", "PRODUCTION")
    _add_order("PRODUCTION", "일반주문", 1, with_run=True)
    for query in ("", "?tab=all"):
        html = _html(client, query)
        assert "일반주문" in html, query
        assert 'fph-as"' not in html and "AS 도면" not in html and "AS:" not in html, query
        assert "도면 없음" in html, query


def test_AS_도면_파일_고르기와_영어_글() -> None:
    assert as_drawing_files({}) == []
    sd = {"as_drawing": {"rounds": [
        {"status": "TRANSFERRED", "files": [{"key": "k1"}]},
        {"status": "CANCELLED", "files": [{"key": "k2"}, {"key": "k3"}]},
        {"status": "WAITING", "files": []},
    ]}}
    assert [f["key"] for f in as_drawing_files(sd)] == ["k1"]  # 그만둔 차수 · 파일 없는 차수는 건너뛴다
    assert as_drawing_label(2, "", EN) == "2 AS drawings" and as_drawing_label(0, "", EN) == "No AS drawing"
    assert as_drawing_label(0, "문짝", EN) == "AS: 문짝"
