"""켜진 프리랜서의 생산 '불량' 탭(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §4-5 · §8-1 ① · §13-3-11) — 내 주문만.

사장님 답 179(2026-12-02) "탭을 넓히기": 내 주문(연결 표 — 영업 폰 목록과 같은 조건)의 줄은 생산 첫 화면에 있든 없든 14일 안이면
모두 보인다(끝난 주문은 그때 적어 둔 이름 · 품목으로, 생산 단계에서 지운 내 주문은 '취소'로). 탭 숫자(오늘 알린 수)도 같은 범위로 센다.
남의 주문 줄은 목록 · 숫자 · 직접 주소 · 사진 주소 어디서도 새지 않는다. 준비물 · 새는지 보는 법은
``test_freelancer_production_home.py`` 와 같다(``tests/support/freelancer_production_home_seed.py``). 모든 이름 · 번호는 가짜 값이다.

⑤ 영업 폰 주문 목록 '불량' 표(§13): 내 카드 · 내 그날 줄에만 붙고 남의 주문은 화면에 0. 표를 누르면 탭에 늘 그 줄이 있다(§13-3-9 의
어긋남을 답 179 로 고쳤다).
"""
from __future__ import annotations

import copy
import datetime
import time
from typing import Any

from sqlalchemy import event
from sqlalchemy.orm.attributes import flag_modified

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board_read
from models import Order, OrderAttachment, ProductionDefect
from tests.security.test_freelancer_production_home import _WRITE_MARKERS, _get, world  # noqa: F401 — fixture
from tests.support.freelancer_production_home_seed import DEVICES, HOME, SHELL, client_for, leaks, tomorrow
from tests.support.production_floor_paths import swap

_DEFECTS = f"{HOME}?tab=defects"
_NUMBER = '불량 <small class="is-hot">{}</small>'


def _today_at() -> datetime.datetime:
    return defect_board_read.kst_day_start_utc(get_today_kst()) + datetime.timedelta(minutes=30)


def _open_defects(orders, *, photo: bool = False) -> dict[int, str]:
    """주문마다 오늘 불량 한 줄(그때 이름 · 품목을 적는다). ``photo`` 면 사진 첨부도 하나씩 — 주문 번호 → 사진 key."""
    keys: dict[int, str] = {}
    for order in orders:
        attachment_id = None
        if photo:
            key = f"orders/{order.id}/production/defect/p{time.time_ns()}.jpg"
            att = OrderAttachment(order_id=order.id, filename="defect.jpg", file_type="image", category="production",
                                  file_size=10, storage_key=key)
            db_session.add(att)
            db_session.flush()
            attachment_id, keys[order.id] = att.id, key
        db_session.add(ProductionDefect(order_id=order.id, reason="파손", reported_at=_today_at(), customer_name=order.customer,
                                        product_label="가짜장 · 900", reported_by_name="가짜엣지", reported_by_label="엣지",
                                        attachment_id=attachment_id))
    db_session.commit()
    return keys


def _leave_home(*orders) -> None:
    """생산 첫 화면을 떠나게(CS 단계) — 주문 큰 JSON 은 deepcopy → 고침 → 다시 넣기 → flag_modified."""
    for target in orders:
        order = db_session.get(Order, target.id)
        sd = copy.deepcopy(order.structured_data)
        sd["workflow"] = {"stage": "CS"}
        order.structured_data, order.status, order.erp_stage_code = sd, "CS", "CS"
        flag_modified(order, "structured_data")
    db_session.commit()


def _line_of(html: str, order: Any) -> str:
    """그 주문의 불량 줄 하나(줄 상자 안에는 div 가 없어 첫 ``</div>`` 가 줄 끝이다)."""
    defect_id = db_session.query(ProductionDefect.id).filter_by(order_id=order.id).scalar()
    here = html.index(f'data-foms-defect="{defect_id}"')
    return html[here:html.index("</div>", here)]


def test_defects_tab_is_own_only(world, app, monkeypatch):
    """남의 주문 · 남의 묘비 불량이 있는 상태에서: 프리랜서 가 = 내 줄 둘(내 주문 · 생산 단계에서 지운 내 주문 '취소') · 숫자 2,
    회사 영업 직원(대조군) = 전부.

    음성 대조군 둘: 거르기를 끄면 프리랜서에게도 남의 줄이 샌다 · 스위치를 끄면 탭이 없다.
    """
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    _open_defects([world.own, world.own_tomb, *world.foreign])
    for device in sorted(DEVICES):
        mine = _get(app, world.fl_a, _DEFECTS, device)
        assert leaks(mine, world.foreign) == [], device
        assert _NUMBER.format(2) in mine and mine.count("data-foms-defect=") == 2, device
        tomb_line = _line_of(mine, world.own_tomb)  # 첫 화면 밖 내 묘비 = '취소'(답 179)
        assert world.own_tomb.customer in tomb_line and "<b>취소</b>" in tomb_line, device
        assert world.own.customer in _line_of(mine, world.own) and "취소" not in _line_of(mine, world.own), device
        assert [m for m in _WRITE_MARKERS if m in mine] == [], device
        staff = _get(app, world.staff, _DEFECTS, device)
        assert [o.customer for o in [world.b_order, world.staff_order, *world.other_tombs] if o.customer not in staff] == []
    assert _NUMBER.format(2) in _get(app, world.fl_a, f"{HOME}?tab=all", "tablet")  # 다른 탭 숫자도 같은 범위
    swap(monkeypatch, "mine_only_defects", lambda user: False)
    assert leaks(_get(app, world.fl_a, _DEFECTS, "tablet"), world.foreign) != []  # 거르기를 끄면 샌다(빈 검사가 아니다)
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "off")
    assert "data-foms-defect" not in _get(app, world.fl_a, _DEFECTS, "tablet")


def test_defects_tab_never_leaks_foreign_lines_numbers_or_photos(world, app, monkeypatch):
    """답 179 로 넓힌 범위가 남의 주문으로 번지지 않는다 — 내 주문과 남의 주문(연결 표 대조군 · 담당 이름이 내 계정 이름인 함정 ·
    영업 담당 id 가 나인 함정 · 남의 묘비)이 모두 첫 화면을 떠났고 사진이 있을 때.

    * 목록(PC · 태블릿 · 폰 · 셸 조각): 내 줄 하나와 내 사진 주소만, 남의 이름 · 번호 · 전화 끝자리 · 사진 key 0.
    * 숫자: '불량' 탭과 다른 탭 모두 목록 줄 수와 같다(1).
    * 직접 주소: ``?tab=defects`` 에 남의 번호(``order`` · ``focus_order`` · 셸 조각) = 404, 남의 글 0.
    * 사진 주소: 남의 불량 사진 보기 · 작은 그림 · 받기 = 403(내 사진 · 직원은 막히지 않음 — 대조군).
    """
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    keys = _open_defects([world.own, *world.foreign], photo=True)
    _leave_home(world.own, *world.others)
    foreign_keys = [keys[o.id] for o in world.foreign]
    pages = {device: _get(app, world.fl_a, _DEFECTS, device) for device in sorted(DEVICES)}
    pages["fragment"] = _get(app, world.fl_a, f"{_DEFECTS}&view=fragment", "tablet", SHELL)
    for where, html in pages.items():
        assert html.count("data-foms-defect=") == 1 and world.own.customer in html and keys[world.own.id] in html, where
        assert leaks(html, world.foreign) == [] and [k for k in foreign_keys if k in html] == [], where
    for device in sorted(DEVICES):
        assert _NUMBER.format(1) in pages[device] and _NUMBER.format(1) in _get(app, world.fl_a, f"{HOME}?tab=date", device)
    for other in world.foreign:
        for path in (f"{_DEFECTS}&order={other.id}", f"{_DEFECTS}&focus_order={other.id}",
                     f"{_DEFECTS}&view=fragment&order={other.id}"):
            assert leaks(_get(app, world.fl_a, path, "tablet", SHELL, status=404), world.foreign) == [], path
    client = client_for(app, world.fl_a, "tablet")
    for key in foreign_keys:
        for route in ("view", "thumb", "download"):
            resp = client.get(f"/api/files/{route}/{key}")
            assert resp.status_code == 403 and leaks(resp.get_data(as_text=True), world.foreign) == [], (route, key)
    assert client.get(f"/api/files/view/{keys[world.own.id]}").status_code != 403  # 대조군: 내 사진은 문지기를 지난다
    assert client_for(app, world.staff).get(f"/api/files/view/{foreign_keys[0]}").status_code != 403  # 대조군: 직원
    staff = _get(app, world.staff, _DEFECTS, "tablet")
    assert world.b_order.customer in staff and keys[world.b_order.id] in staff  # 같은 화면에서 직원은 본다(빈 검사가 아니다)


def _defect_statements(app, user, path: str) -> dict[str, int]:
    seen = {"n": 0, "defects": 0}

    def _before(_conn, _cursor, statement, *_a, **_k):
        seen["n"] += 1
        seen["defects"] += "production_defects" in statement

    client = client_for(app, user, "tablet")
    assert client.get(path).status_code == 200  # 데우기(템플릿 · 설정 캐시)
    event.listen(engine, "before_cursor_execute", _before)
    try:
        assert client.get(path).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return seen


def test_freelancer_defects_tab_query_count(world, app, monkeypatch):
    """프리랜서 '불량' 탭 · 날짜 탭 = 불량 쿼리 한 번(연결 표는 같은 문장의 하위 질의), 전체는 직원 + 1 이하.
    첫 화면 행이 없어도(내 주문이 모두 떠남) 한 번 묻는다 — 떠난 내 주문 줄이 있을 수 있어서(답 179)."""
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    _open_defects([world.own, *world.foreign])
    for path in (_DEFECTS, f"{HOME}?tab=date"):
        staff, mine = _defect_statements(app, world.staff, path), _defect_statements(app, world.fl_a, path)
        assert mine["defects"] == 1 and mine["n"] <= staff["n"] + 1, (path, staff, mine)
    _leave_home(world.own)
    for path in (_DEFECTS, f"{HOME}?tab=date"):
        assert _defect_statements(app, world.fl_a, path)["defects"] == 1, path


# ⑤ 영업 폰 주문 목록 '불량' 표(설계서 §13-3-5 · §13-3-8 · §13-3-9, 답 175 ~ 179)
_CARD = '<article class="queue-card foms-queue-card-v2" data-order-id="{}"'
_LIST_PATHS = ("/erp/dashboard?view=queue", "/erp/dashboard?mine=1&view=queue")


def _tag_on(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_BOARD", "on")
    monkeypatch.setenv("FOMS_PRODUCTION_DEFECT_TAG", "on")


def _field(app, user) -> str:
    resp = client_for(app, user, "phone").get(f"/erp/dashboard/field-ops?date={tomorrow()}")
    assert resp.status_code == 200
    return resp.get_json()["data"]["html"]


def test_list_tag_is_own_only(world, app, monkeypatch):
    """처리 전 불량이 내 주문 · 남의 주문(모집단 안 대조군)에 다 있을 때: 프리랜서 가 = 내 카드 · 내 그날 줄에만 표, 남의 번호 · 이름 0.
    회사 영업 직원(대조군)은 같은 화면에서 남의 주문 카드에도 표를 본다(새 쿼리는 그린 번호만 묻는다 — 범위를 넓히지 않는다)."""
    _tag_on(monkeypatch)
    _open_defects([world.own, *world.foreign])
    for path in _LIST_PATHS:
        mine = _get(app, world.fl_a, path, "phone")
        assert _CARD.format(world.own.id) in mine and mine.count("foms-defect-tag") == 1, path
        assert leaks(mine, world.foreign) == [], path
    field = _field(app, world.fl_a)
    assert world.own.customer in field and field.count("foms-defect-tag") == 1 and leaks(field, world.foreign) == []
    staff = _get(app, world.staff, "/erp/dashboard?view=queue", "phone")
    shown = [o for o in [world.own, *world.foreign] if _CARD.format(o.id) in staff]
    assert world.b_order in shown and staff.count("foms-defect-tag") == len(shown) >= 2


def test_list_tag_line_is_in_freelancer_defects_tab_after_leaving_home(world, app, monkeypatch):
    """답 179 "탭을 넓히기" — 내 주문이 생산 첫 화면을 떠나도(여기서는 CS 단계) 카드의 '불량' 표를 누르면 탭에 그 줄이 있다.

    첫 화면 행이 없으니 줄은 알린 때 적어 둔 이름 · 품목으로 그리고, 이름은 작업 시트 링크(내 주문이라 열린다). 숫자도 1.
    같이 떠난 남의 주문(프리랜서 나 의 주문 — 모집단 안 대조군)의 줄은 0, 회사 영업 직원(대조군)은 둘 다 본다.
    """
    _tag_on(monkeypatch)
    _open_defects([world.own, world.b_order])
    _leave_home(world.own, world.b_order)
    card = _get(app, world.fl_a, "/erp/dashboard?view=queue", "phone")
    assert _CARD.format(world.own.id) in card and card.count("foms-defect-tag") == 1  # 카드에는 표
    for device in sorted(DEVICES):
        tab = _get(app, world.fl_a, _DEFECTS, device)
        assert tab.count("data-foms-defect=") == 1 and _NUMBER.format(1) in tab, device  # 탭에도 그 줄(어긋남 없음)
        line = _line_of(tab, world.own)
        assert world.own.customer in line and "가짜장 · 900" in line and f"/erp/production/sheet/{world.own.id}" in line and "취소" not in line, device
        assert leaks(tab, [world.b_order]) == [], device
    _get(app, world.fl_a, f"/erp/production/sheet/{world.own.id}")  # 이름을 누르면 열린다(200)
    staff_tab = _get(app, world.staff, _DEFECTS, "phone")
    assert staff_tab.count("data-foms-defect=") == 2 and world.own.customer in staff_tab and world.b_order.customer in staff_tab
