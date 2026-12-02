"""생산 불량 ⑤ — 영업 폰 주문 목록 '불량' 표(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md`` §13,
사장님 답 175 "주문 목록 카드 + 그날 현장 목록" · 176 "최근 14일 안 · 처리 전만" · 177 "카드의 표를 누르면 '불량' 탭으로" ·
178 "진한 빨강 바탕에 흰 글").

불량은 실제 길로 만든다 — 반장이 ``POST /api/orders/<id>/production/defect`` 로 알리고 ``.../defects/<id>/resolve`` 로 처리한다.
주문 다섯: 가 처리 전 한 건(보류도 걸림) · 나 처리함 · 다 처리 전인데 15일 전 · 라 불량 없음 · 마 두 건 가운데 하나만 처리. 표는 가 · 마에만
붙는다(나 · 다 · 라는 같은 화면 안의 음성 대조군). 실측 단계 주문 바(처리 전 한 건)도 주문 목록 · 그날 현장(실측 줄)에는 붙고, 같은 카드를
쓰는 실측 폰 목록에서는 안 붙는지 보는 데 쓴다.

되돌리면 실패: 표가 처리한 · 14일 지난 · 불량 없는 주문에 붙음 · 타워 첫 화면 · PC 표 · 태블릿 표 · 실측 · 출고 폰 목록에 붙음 ·
스위치(둘 중 하나) 꺼짐에 붙거나 쿼리가 늚 · 꺼짐 화면 바이트가 "켬 + 처리 전 0" 과 다름 · 주문 수에 따라 쿼리가 늚(N+1) ·
처리 · 처리 취소가 다음 받기에 반영되지 않음 · 14일 경계가 '불량' 탭과 어긋남 · 색이 이웃 표와 가깝거나 무채색 · 인라인 스타일.
쿼리 수는 캐시를 끈 로컬 SQLite 로 잰다. 이름 · 전화는 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.services import dashboard_counts
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board, defect_board_read
from foms.services.production.nav_target import PRODUCTION_DEFECTS_HREF
from models import ProductionDefect
from tests.support.color_contrast import contrast_ratio, hex_rgb, pair_distances
from tests.support.freelancer_production_home_seed import make_order
from tests.support.production_factory_seed import factory_user
from tests.support.production_part_claim_seed import login, make_user

ROOT = Path(__file__).resolve().parents[2]
CARD_TAG = f'<a class="foms-defect-tag" href="{PRODUCTION_DEFECTS_HREF}">불량</a>'
FIELD_TAG = '<span class="foms-defect-tag">불량</span>'
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
PC = {"foms_ptr": "fine", "foms_vw": "wide"}
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
SHELL = {"X-FOMS-ERP-SHELL": "1"}
TOWER_LABEL = 'aria-label="모바일 홈 컨트롤 타워"'  # 타워 · 큐 가르기는 aria-label 로(data-foms-tower 글은 공용 스크립트에도 있다)
QUEUE_LABEL = 'aria-label="모바일 홈 대시보드"'
MANAGER = "가짜영업"
TAG_ENV = "FOMS_PRODUCTION_DEFECT_TAG"  # 설계서 §13-3-5 이름 그대로(코드 상수와 같은지는 스위치 시험이 본다)
BOARD_ENV = "FOMS_PRODUCTION_DEFECT_BOARD"


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    monkeypatch.setenv(BOARD_ENV, "on")
    monkeypatch.setenv(TAG_ENV, "on")
    _clear_counts()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _clear_counts() -> None:
    with dashboard_counts._cache_lock:
        dashboard_counts._cache.clear()


def _tomorrow() -> str:
    return (get_today_kst() + datetime.timedelta(days=1)).isoformat()


def _report(client, order_id: int) -> int:
    r = client.post(f"/api/orders/{order_id}/production/defect", json={"reason": "파손"})
    assert r.status_code == 200, r.get_data(as_text=True)
    return int(r.get_json()["data"]["defect_id"])


def _resolve(client, order_id: int, defect_id: int, done: bool = True) -> None:
    r = client.post(f"/api/orders/{order_id}/production/defects/{defect_id}/resolve", json={"done": done})
    assert r.status_code == 200, r.get_data(as_text=True)


@pytest.fixture
def world(client):
    admin = make_user("정관리", role="ADMIN", team=None)
    sales = make_user(MANAGER, team="SALES")
    lead = factory_user("박반장", lead=True)
    ga, na, da, ra, ma = (make_order(8820001 + i, f"가짜손님{c}", f"{4100 + i}", manager=MANAGER)
                          for i, c in enumerate("가나다라마"))
    ba = make_order(8820009, "가짜손님바", "4109", manager=MANAGER, stage="MEASURE",
                    extra={"schedule": {"measurement": {"date": _tomorrow()}}})
    login(client, admin)
    r = client.post(f"/api/orders/{ga.id}/production/hold", json={"active": True, "reason": "손님 사정"})  # 가 = 보류 + 불량
    assert r.status_code == 200, r.get_data(as_text=True)
    login(client, lead)
    defects = {o.id: _report(client, o.id) for o in (ga, na, da, ba)}
    ma_first, ma_second = _report(client, ma.id), _report(client, ma.id)
    _resolve(client, na.id, defects[na.id])
    _resolve(client, ma.id, ma_first)
    old = db_session.get(ProductionDefect, defects[da.id])  # 다: 처리 전인데 15일 전(시험 시계 = 한국 날짜)
    old.reported_at = defect_board_read.kst_day_start_utc(get_today_kst() - datetime.timedelta(days=15)) + datetime.timedelta(hours=1)
    db_session.commit()
    return SimpleNamespace(client=client, admin=admin, sales=sales, lead=lead, ga=ga, na=na, da=da, ra=ra, ma=ma, ba=ba,
                           defects=defects, ma_second=ma_second, tagged={ga.id, ma.id, ba.id}, plain={na.id, da.id, ra.id})


def _get(client, url: str, cookies: dict[str, str], headers: dict | None = None):
    for key in ("foms_ptr", "foms_vw", "foms_scr"):
        client.delete_cookie(key, domain="localhost")
    for key, value in cookies.items():
        client.set_cookie(key, value, domain="localhost")
    resp = client.get(url, headers=headers or {})
    assert resp.status_code == 200, (url, resp.status_code)
    return resp


def _html(client, url: str, cookies: dict[str, str] = PHONE, headers: dict | None = None) -> str:
    resp = _get(client, url, cookies, headers)
    return resp.get_json()["data"]["html"] if "/field-ops" in url else resp.get_data(as_text=True)


def _card(html: str, oid: int) -> str:
    start = html.find(f'<article class="queue-card foms-queue-card-v2" data-order-id="{oid}"')
    assert start >= 0, oid
    return html[start:html.find("</article>", start)]


def _field_row(html: str, oid: int) -> str:
    start = html.find(f'href="/erp/orders/{oid}/mobile"')
    assert start >= 0, oid
    return html[start:html.find("</a>", start)]


def _list_screens() -> dict[str, tuple[str, dict | None]]:
    return {"queue": ("/erp/dashboard?view=queue", None), "mine": ("/erp/dashboard?mine=1&view=queue", None),
            "shell": ("/erp/dashboard?view=queue", SHELL), "chunk": ("/erp/dashboard?view=queue&mobile_chunk=1&page=1", SHELL)}


# --------------------------------------------------------------------------- #
# 표가 붙는 곳 · 안 붙는 곳(답 175 · 176 · 177)
# --------------------------------------------------------------------------- #
def test_tag_only_on_open_defects_in_14_days_on_card_and_field_list(world):
    client = world.client
    login(client, world.sales)
    for name, (url, headers) in _list_screens().items():
        html = _html(client, url, headers=headers)
        if name != "chunk":
            assert QUEUE_LABEL in html and TOWER_LABEL not in html, name
        for oid in world.tagged:
            assert _card(html, oid).count(CARD_TAG) == 1, (name, oid)
        for oid in world.plain:
            assert "foms-defect-tag" not in _card(html, oid), (name, oid)
        assert html.count("foms-defect-tag") == len(world.tagged), name
        # 자리: '보류' 표 바로 뒤(가), 보류가 아니면 단계 표 바로 뒤(마). 표는 링크 — 폰 알림과 같은 '불량' 탭 주소.
        assert f'<span class="foms-hold-tag">보류</span>{CARD_TAG}' in _card(html, world.ga.id), name
        assert f'foms-stage-badge--production">생산</span>{CARD_TAG}' in _card(html, world.ma.id), name
    assert PRODUCTION_DEFECTS_HREF == f"/erp/production/home?tab={defect_board.DEFECTS_TAB}"
    field = _html(client, f"/erp/dashboard/field-ops?date={_tomorrow()}")
    for oid in world.tagged:  # 줄 전체가 주문 상세 링크 — 표는 보이기만(링크 안 링크 없음)
        assert _field_row(field, oid).count(f'</span>{FIELD_TAG}') == 1, oid
    assert "가짜손님바" in field  # 실측 줄(바)에도 — 처리 전 한 건
    for oid in world.plain:
        assert "foms-defect-tag" not in _field_row(field, oid), oid
    assert field.count("foms-defect-tag") == len(world.tagged)
    tower = _html(client, "/erp/dashboard")
    assert TOWER_LABEL in tower and 'class="queue-card foms-queue-card-v2"' not in tower and "foms-defect-tag" not in tower


def test_resolve_and_unresolve_show_on_next_fetch(world):
    """[처리했어요] 뒤 다음 받기에 표 없음, [처리 취소]면 다시 붙음 — 마는 남은 한 건까지 처리해야 빠진다(캐시 없음)."""
    client = world.client
    login(client, world.lead)
    _resolve(client, world.ga.id, world.defects[world.ga.id])
    login(client, world.sales)
    html = _html(client, "/erp/dashboard?view=queue")
    assert "foms-defect-tag" not in _card(html, world.ga.id) and CARD_TAG in _card(html, world.ma.id)
    assert FIELD_TAG not in _field_row(_html(client, f"/erp/dashboard/field-ops?date={_tomorrow()}"), world.ga.id)
    login(client, world.lead)
    _resolve(client, world.ma.id, world.ma_second)
    _resolve(client, world.ga.id, world.defects[world.ga.id], done=False)
    login(client, world.sales)
    html = _html(client, "/erp/dashboard?view=queue")
    assert CARD_TAG in _card(html, world.ga.id) and "foms-defect-tag" not in _card(html, world.ma.id)


def test_other_screens_with_same_orders_have_no_tag(world):
    """PC 표 · 태블릿 표(같은 대시보드) · 실측 · 출고 폰 목록(같은 카드 매크로) — 주문은 보이고(양성 대조) 표는 0."""
    client = world.client
    login(client, world.admin)
    for cookies in (PC, TABLET):
        html = _html(client, "/erp/dashboard", cookies)
        assert all(f'data-order-id="{oid}"' in html for oid in world.tagged), cookies
        assert "foms-defect-tag" not in html, cookies
    shipment = _html(client, f"/erp/shipment?date={_tomorrow()}", PHONE)
    assert any(f'data-order-id="{oid}"' in shipment for oid in world.tagged) and "foms-defect-tag" not in shipment
    measurement = _html(client, f"/erp/measurement?date={_tomorrow()}", PHONE)
    assert f'data-order-id="{world.ba.id}"' in measurement and "foms-defect-tag" not in measurement


# --------------------------------------------------------------------------- #
# 스위치 · 쿼리 수 · 바이트(§13-3-2 · §13-3-5)
# --------------------------------------------------------------------------- #
def _count(fn) -> int:
    n = {"q": 0}

    def _before(*_a, **_k):
        n["q"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return n["q"]


_COUNTED = {
    "queue": ("/erp/dashboard?view=queue", PHONE, None, 1),
    "shell": ("/erp/dashboard?view=queue", PHONE, SHELL, 1),
    "chunk": ("/erp/dashboard?view=queue&mobile_chunk=1&page=1", PHONE, SHELL, 1),
    "field": (f"/erp/dashboard/field-ops?date={'{tomorrow}'}", PHONE, None, 1),
    "tower": ("/erp/dashboard", PHONE, None, 0),
    "pc": ("/erp/dashboard", PC, None, 0),
    "tablet": ("/erp/dashboard", TABLET, None, 0),
}


def _queries(client, name: str) -> int:
    url, cookies, headers, _ = _COUNTED[name]
    url = url.replace("{tomorrow}", _tomorrow())
    _get(client, url, cookies, headers)  # 예열(처음 한 번만 도는 쿼리 빼기)
    _clear_counts()
    return _count(lambda: _get(client, url, cookies, headers))


@pytest.mark.parametrize("who", ["admin", "sales"])
def test_query_count_plus_one_only_on_list_screens_and_flat_in_order_count(world, monkeypatch, who):
    client = world.client
    login(client, getattr(world, who))
    on = {name: _queries(client, name) for name in _COUNTED}
    monkeypatch.setenv(TAG_ENV, "off")
    off = {name: _queries(client, name) for name in _COUNTED}
    assert {name: on[name] - off[name] for name in _COUNTED} == {name: v[3] for name, v in _COUNTED.items()}, (on, off)
    # 주문 수와 상관없다(N+1 아님): 처리 전 불량 주문 7건을 더해도 켬 쿼리 수 그대로
    monkeypatch.setenv(TAG_ENV, "on")
    login(client, world.lead)
    for i in range(7):
        _report(client, make_order(8820100 + i, f"가짜더{i}", f"{5200 + i}", manager=MANAGER).id)
    login(client, getattr(world, who))
    more = {name: _queries(client, name) for name in _COUNTED}
    assert more == on, (on, more)
    assert _html(client, "/erp/dashboard?view=queue").count(CARD_TAG) == len(world.tagged) + 7


@pytest.mark.parametrize("switch", [TAG_ENV, BOARD_ENV])
def test_switch_off_no_tag_no_query_same_bytes_as_no_open_defect(world, monkeypatch, switch):
    """둘 중 하나라도 꺼지면 표 0 · 새 표를 묻지 않음 · 화면이 "켬 + 처리 전 불량 0" 과 바이트까지 같다."""
    client = world.client
    login(client, world.sales)
    asked: list[str] = []

    def _spy(_conn, _cur, statement, *_a, **_k):
        if "production_defects" in statement:
            asked.append(statement)

    urls = [("/erp/dashboard?view=queue", None), ("/erp/dashboard?view=queue", SHELL),
            ("/erp/dashboard?view=queue&mobile_chunk=1&page=1", SHELL), (f"/erp/dashboard/field-ops?date={_tomorrow()}", None)]
    monkeypatch.setenv(switch, "off")
    event.listen(engine, "before_cursor_execute", _spy)
    try:
        off = [_html(client, url, headers=h) for url, h in urls]
    finally:
        event.remove(engine, "before_cursor_execute", _spy)
    assert asked == [] and not any("foms-defect-tag" in h for h in off)
    assert defect_board.tag_on() is False and (defect_board.TAG_ENV, defect_board.SWITCH_ENV) == (TAG_ENV, BOARD_ENV)
    monkeypatch.setenv(switch, "on")
    db_session.query(ProductionDefect).update({ProductionDefect.resolved_at: datetime.datetime(2026, 12, 1)})
    db_session.commit()
    none_open = [_html(client, url, headers=h) for url, h in urls]
    assert off == none_open


def test_window_boundary_is_the_tab_window(world, monkeypatch):
    """14일 경계 = '불량' 탭과 같은 함수(window_start_utc) — 경계 시각 줄은 표 · 탭 둘 다, 1초 앞 줄은 둘 다 없음."""
    today = get_today_kst()
    since = defect_board_read.window_start_utc(today)
    assert since == defect_board_read.kst_day_start_utc(today - datetime.timedelta(days=defect_board.WINDOW_DAYS - 1))
    inside, outside = world.ra, world.na
    db_session.query(ProductionDefect).delete()
    db_session.add_all([ProductionDefect(order_id=inside.id, reason="파손", reported_at=since, customer_name="가짜손님라"),
                        ProductionDefect(order_id=outside.id, reason="파손", reported_at=since - datetime.timedelta(seconds=1),
                                         customer_name="가짜손님나")])
    db_session.commit()
    rows = [{"id": inside.id}, {"id": outside.id}, {"id": None}]
    defect_board_read.mark_open_defects(db_session, rows, today)
    assert rows == [{"id": inside.id, "has_open_defect": True}, {"id": outside.id}, {"id": None}]
    tab = defect_board_read.board(db_session, [], today, viewer=None, scene=False, mine_only=False, partner_org="")
    assert [line["order_id"] for g in tab["groups"] for line in g["lines"]] == [inside.id]
    monkeypatch.setenv(TAG_ENV, "off")
    rows = [{"id": inside.id}]
    assert _count(lambda: defect_board_read.mark_open_defects(db_session, rows, today)) == 0 and rows == [{"id": inside.id}]
    monkeypatch.setenv(TAG_ENV, "on")
    assert _count(lambda: defect_board_read.mark_open_defects(db_session, [], today)) == 0  # 빈 목록 = 쿼리 0


# --------------------------------------------------------------------------- #
# 색 · 꼴 · 핀(답 178, §13-3-4)
# --------------------------------------------------------------------------- #
def _rule(css: str, selector: str) -> str:
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


def test_color_is_existing_danger_red_far_from_neighbours_and_no_inline_style():
    pro = (ROOT / "static/css/foundation/erp-pro.css").read_text(encoding="utf-8")
    tag = _rule(pro, ".foms-defect-tag")
    assert "background: var(--fph-danger, #b91c1c)" in tag and "color: #fff" in tag and "border-radius: 999px" in tag
    assert "font-size: calc(12px * var(--foms-fs, 1))" in tag and "font-weight: 800" in tag
    assert "font-size: calc(11px * var(--foms-fs, 1))" in _rule(pro, ".foms-tower__field-line > .foms-defect-tag")
    home = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert "--fph-danger: #b91c1c;" in home  # 대체값 = 생산 화면 토큰 그대로(새 색 없음)
    bg, white = hex_rgb("#b91c1c"), hex_rgb("#ffffff")
    assert contrast_ratio(white, bg) >= 4.5
    neighbours = {
        "보류": "#fed7aa", "긴급 계열": "#fef2f2", "준비 칩 초록": "#ecfdf5", "준비 칩 호박": "#fffbeb", "준비 칩 빨강": "#fef2f2",
        **{f"단계 {k}": v for k, v in {"received": "#6b7380", "happycall": "#06b6d4", "measure": "#3b82f6", "drawing": "#8b5cf6",
                                       "confirm": "#5a67d8", "production": "#f59e0b", "shipment": "#ec4899",
                                       "construction": "#10b981", "cs": "#ef4444", "completed": "#4b525d"}.items()},
    }
    tokens = (ROOT / "static/css/foundation/foms-tokens.css").read_text(encoding="utf-8")
    for name, value in neighbours.items():
        if name.startswith("단계 "):
            assert f"--foms-stage-{name[3:]}: {value};" in tokens, name  # 이웃 값이 실제 토큰과 같은지(낡은 표 막기)
        normal, deut, prot = pair_distances(bg, hex_rgb(value))
        assert normal >= 10 and deut >= 6 and prot >= 6, (name, normal, deut, prot)
    r, g, b = bg
    assert max(r, g, b) - min(r, g, b) > 60  # 무채색 아님
    for rel in ("templates/partials/shared/erp_mobile_queue_card_v2.html",
                "templates/orders/partials/dashboard_mobile_tower_field_list.html"):
        line = next(ln for ln in (ROOT / rel).read_text(encoding="utf-8").splitlines() if "foms-defect-tag" in ln)
        assert "style=" not in line, rel
    head = (ROOT / "templates/partials/shared/layout_head.html").read_text(encoding="utf-8")
    pin = head.split("erp-pro.css') }}?v=", 1)[1].split('"', 1)[0]
    assert pin > "20261129h"


def test_card_tag_tap_area_is_44px_but_looks_the_same():
    """사장님 답 202 "누르는 칸만 넓히기" — 카드의 '불량' 표(링크)는 보이는 크기 그대로, 눈에 안 보이는 누르는 칸만 가로 · 세로 44px 이상.

    되돌리면 실패: 누르는 칸이 없거나 44px 보다 작음 · 보이는 꼴(여백 · 글 크기 · 줄 높이 · 알약)이 바뀜 · 그날 현장 줄의 표(``<span>``, 보이기만)까지
    넓힘(줄 전체가 이미 주문 링크다) · 캐시 핀을 안 올려 기기에 옛 CSS 가 남음. 옆 표 · 단추를 가리지 않는지는 실화면(폰 390 폭)에서 잰다.
    """
    pro = (ROOT / "static/css/foundation/erp-pro.css").read_text(encoding="utf-8")
    look = _rule(pro, ".foms-defect-tag")
    for prop in ("display: inline-block", "padding: 2px 8px", "line-height: 1.3", "font-size: calc(12px * var(--foms-fs, 1))"):
        assert prop in look, prop
    assert "position: relative" in _rule(pro, "a.foms-defect-tag")  # 넓힌 칸의 기준 = 표 자신
    hit = _rule(pro, "a.foms-defect-tag::after")
    for prop in ('content: ""', "position: absolute", "min-width: 44px", "min-height: 44px", "transform: translate(-50%, -50%)"):
        assert prop in hit, prop
    assert "background" not in hit and "border" not in hit  # 눈에 안 보인다
    # 넓힌 칸은 머리 줄의 다른 표 · 단추 밑(머리가 두 줄로 꺾여 이력 단추가 그 자리에 와도 단추가 눌린다) — 겹은 머리 줄 안에서만 나눈다.
    assert "z-index: -1" in hit
    assert "isolation: isolate" in _rule(pro, ".foms-queue-card-v2__head:has(> a.foms-defect-tag)")
    assert "::after" not in _rule(pro, ".foms-tower__field-line > .foms-defect-tag")
    assert re.findall(r"[^\n{}]*foms-defect-tag::(?:after|before)[^{]*\{", pro) == ["a.foms-defect-tag::after {"]
    for rel in ("templates/partials/shared/layout_head.html", "templates/partner/layout.html"):
        pin = (ROOT / rel).read_text(encoding="utf-8").split("erp-pro.css') }}?v=", 1)[1].split('"', 1)[0]
        assert pin > "20261202d", rel  # 누르는 칸을 더하며 올림(부르는 곳 둘 같은 값)
