"""생산 첫 화면 카드 자재 칸 · 입력 창 싣기(SQLite 레인) — 설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §4 · §5 · §11 C.

시안 ``docs/plans/mockups/2026-12-17-production-materials.html`` 탭 ②(카드 칸 :233-282). 이름은 모두 지어낸 값이다(정하늘 · 한바다 · 문가람).

되돌리면 실패: 스위치 꺼짐에 칸 · CSS · 창 · 스크립트가 섞임 · 꺼짐 화면이 기록에 따라 달라짐 · 칸 글 셋(미입력 · 일부 · 다 넣음) 틀림 ·
카드 칸 쿼리가 1번보다 많거나 주문 수만큼 늘어남 · PC 공정 칸을 다시 그리면(part-sheet) 자재 칸이 사라짐.
대조군: 꺼짐이면 part-sheet 공정 칸에 자재 칸 없음 · 켬이어도 도면 탭 밖(PC 찾기 탭 말고)은 칸 없음.
"""
from __future__ import annotations

import datetime
import re
from itertools import count

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.drawing_fix import fix_ident
from foms.services.production import materials
from models import Order, ProductionMaterial, User
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_open_home import HOME
from tests.support.query_count import count_queries

TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
MARKS = ("fmat-cell", "has-mat", "data-foms-mat", "materials.css", "foms-production-materials", "foms-prod-home__mat", "/erp/production/materials")
_seq = count(1)


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.delenv(materials.SWITCH_ENV, raising=False)
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")


def _cookies(client, values: dict[str, str]) -> None:
    for key in ("foms_ptr", "foms_vw", "foms_scr"):
        client.delete_cookie(key, domain="localhost")
    for key, value in values.items():
        client.set_cookie(key, value, domain="localhost")


def _login(client) -> None:
    user = User(username=f"mat_scr_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="박반장", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _order(name: str, sheets: int = 2) -> int:
    """내일 시공 · 생산 단계 · 확정 도면 ``sheets`` 장(처음 여는 날 장에 선다)."""
    day = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    n = next(_seq)
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": name, "phone": f"010-5000-{n:04d}"}},
          "schedule": {"construction": {"date": day}}, "items": [{"product_name": "붙박이장", "spec_width": "1500"}],
          "drawing_current_files": [{"key": f"orders/scr{n}/drawing/{j}.png", "filename": f"{j}.png"} for j in range(sheets)]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone=f"010-5000-{n:04d}", address="가짜시",
                  product="붙박이장", status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION",
                  erp_construction_date=day, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _idents(order_id: int) -> list[str]:
    db_session.expire_all()
    return [fix_ident(e) for e in db_session.get(Order, order_id).structured_data["drawing_current_files"]]


def _put(client, order_id: int, ident: str, lines=None, none: bool = False) -> None:
    resp = client.put(f"/api/orders/{order_id}/production/materials/{ident}", json={"lines": lines or [], "none": none})
    assert resp.status_code == 200, resp.get_data(as_text=True)


def _seed(client):
    """칸 글 셋: 미입력(정하늘) · 일부(한바다 1/2) · 다 넣음(문가람 — 판재 한 장 + 자재 없음 한 장)."""
    mdf = ProductionMaterial(name="18T MDF", category="BOARD", unit="장", models=[], pinned=True, active=True, sort_order=10)
    db_session.add(mdf)
    db_session.commit()
    empty, half, full = _order("정하늘"), _order("한바다"), _order("문가람")
    return empty, half, full, mdf.id


def _fill(client, half: int, full: int, mdf: int) -> None:
    _put(client, half, _idents(half)[0], [{"material_id": mdf, "qty": 2}])
    a, b = _idents(full)
    _put(client, full, a, [{"material_id": mdf, "qty": 3}])
    _put(client, full, b, none=True)


def _html(client, url: str = HOME) -> str:
    resp = client.get(url)
    assert resp.status_code == 200
    return with_old_tags(resp.get_data(as_text=True))


def _still(html: str) -> str:
    """지금 시각(초 단위 epoch — PC 다시 받기 표)만 지운 글 — 두 번 받는 사이 초가 넘어가도 견줄 수 있게."""
    return re.sub(r'"1\d{9}"', '"T"', html)


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_switch_off_screen_is_byte_identical_and_has_no_materials(client, monkeypatch, cookies):
    _login(client)
    _cookies(client, cookies)
    empty, half, full, mdf = _seed(client)
    before = _html(client)
    assert "정하늘" in before  # 시드가 화면에 섰다(빈 화면 재기 방지)
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    _fill(client, half, full, mdf)  # 켜 둔 사이 기록을 넣어도
    monkeypatch.delenv(materials.SWITCH_ENV)
    after = _html(client)
    assert _still(after) == _still(before)  # 꺼짐 화면은 기록과 상관없이 바이트 그대로
    assert not [m for m in MARKS if m in after]


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_switch_on_draws_three_cell_words(client, monkeypatch, cookies):
    _login(client)
    _cookies(client, cookies)
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    empty, half, full, mdf = _seed(client)
    _fill(client, half, full, mdf)
    html = _html(client)
    assert all(m in html for m in MARKS)
    assert html.count('class="fmat-cell') == 3 and html.count('class="fmat-cell is-ok"') == 1
    assert f'data-foms-mat="{empty}"' in html and "미입력 · 도면 0/2" in html
    assert f'data-foms-mat="{half}"' in html and "도면 1/2 넣음" in html
    assert f'data-foms-mat="{full}"' in html and "18T MDF 3" in html
    write = "1" if cookies is TABLET else "0"  # PC 는 [고치기]를 켜야 쓴다(can_act) — 꺼져 있으면 보기 전용 창
    assert "data-foms-mat-modal" in html and f'data-foms-mat-write="{write}"' in html
    assert html.count('class="foms-prod-home__btn foms-prod-home__mat" href="/erp/production/materials"') == 1  # 위 줄 '자재 목록' 단추(PC · 태블릿)


@pytest.mark.parametrize("cookies", [TABLET, PC], ids=["tablet", "pc"])
def test_materials_button_shows_on_every_tab_when_on(client, monkeypatch, cookies):
    _login(client)
    _cookies(client, cookies)
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    for tab in ("date", "mine", "all"):
        html = _html(client, f"{HOME}?tab={tab}")
        assert html.count('foms-prod-home__mat" href="/erp/production/materials"') == 1, tab
        assert html.count('foms-prod-home__mat" href="/erp/production/materials/stats"') == 1, tab  # 옆의 '자재 통계' 단추(§7)


def test_cells_cost_one_query_and_do_not_grow_with_orders(client, monkeypatch):
    _login(client)
    _cookies(client, TABLET)
    for i in range(3):
        _order(f"쿼리{i}")
    client.get(HOME)
    _, off = count_queries(lambda: client.get(HOME))
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    client.get(HOME)
    resp, on_small = count_queries(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count('class="fmat-cell') == 3
    assert on_small - off == 1, f"자재 칸은 1번만 더 읽어야 해요(off={off}, on={on_small})"
    for i in range(6):
        _order(f"쿼리더{i}")
    resp, on_big = count_queries(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count('class="fmat-cell') == 9
    assert on_big == on_small, f"주문이 늘어 자재 칸 쿼리가 늘었어요(small={on_small}, big={on_big})"


def test_part_sheet_redraw_keeps_the_cell(client, monkeypatch):
    _login(client)
    _cookies(client, PC)
    empty, half, full, mdf = _seed(client)
    url = f"/api/production/part-sheet?order_id={half}&part=cut"
    off = client.get(url).get_json()["data"]["cells_html"]
    assert off and "fmat-cell" not in off and "has-mat" not in off  # 대조군: 꺼짐이면 칸 없음
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    _fill(client, half, full, mdf)
    cells = client.get(url).get_json()["data"]["cells_html"]
    assert f'data-foms-mat="{half}"' in cells and "도면 1/2 넣음" in cells and "has-mat" in cells
    assert "data-foms-mat-head" not in cells  # 다시 그린 칸엔 고객 이름이 없어 머리를 빼고 처음 받은 머리를 쓴다


def test_other_tabs_have_no_cells_even_when_on(client, monkeypatch):
    _login(client)
    _cookies(client, TABLET)
    monkeypatch.setenv(materials.SWITCH_ENV, "on")
    _seed(client)
    html = _html(client, HOME + "?tab=steps")
    assert "fmat-cell" not in html and "materials.css" not in html
