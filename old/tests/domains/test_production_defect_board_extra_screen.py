"""생산 '불량' 탭 ③단계 줄 — 메모 한 줄 · 사진 작은 그림 · 크게 보기 · 쿼리 그대로(설계서 ``docs/specs/2026-12-01-production-defect-board_SPEC.md``
§2-1-3 · §2-4 · §3-5 · §4-4 · §8-1 ③, 사장님 답 132 "사진과 메모 둘 다" · 144 "같이 보이게").

서버가 그린 진짜 화면을 보고, 사진 누름은 그 화면을 Node 가짜 DOM 에 얹어 돌린다(``tests/support/production_defects_photo_node_checks.js``).
되돌리면 실패: 탭 줄에 메모 · 사진이 안 보임 · 지운 첨부가 사진으로 보임 · 메모 · 사진 없는 줄 마크업이 바뀜 · 사진 때문에 쿼리가 늘어남 ·
보기만 하는 사람(영업)에게 사진 크게 보기 JS 가 안 실림 · 사진이 없는데 JS 가 실림. 이름은 모두 지어낸 값이다(박반장 · 서하나 · 정관리 · 정하늘).
"""
from __future__ import annotations

import datetime
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from sqlalchemy import event

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from foms.services.production.defect_board import SWITCH_ENV
from foms.services.production.defect_board_read import kst_day_start_utc
from models import OrderAttachment, ProductionDefect
from tests.domains.test_production_flow_read import _order, cohort  # noqa: F401
from tests.support.production_factory_seed import PC, TABLET, factory_user, set_cookies
from tests.support.production_part_claim_seed import login, make_user
from tests.support.production_page_get import get_page as _page
from tests.support.asset_urls import hashed_asset_ref
from tests.support.production_open_home import HOME
from tests.support.production_open_sheet import SHEET
from tests.support.production_roles import label

ROOT = Path(__file__).resolve().parents[2]
DEFECTS = f"{HOME}?tab=defects"
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}


@pytest.fixture(autouse=True)
def _board_off_by_default(monkeypatch):
    monkeypatch.delenv(SWITCH_ENV, raising=False)


def _node():
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    return node


# --------------------------------------------------------------------------- #
# '불량' 탭 줄 — 메모 한 줄 · 사진 작은 그림(§2-1-3 · §3-5) · 쿼리 그대로(§4-4)
# --------------------------------------------------------------------------- #
def _photo(order_id: int, user_id: int, *, deleted: bool = False) -> tuple[int, str]:
    key = f"orders/{order_id}/production/defect/p{time.time_ns()}.jpg"
    att = OrderAttachment(order_id=order_id, filename="defect.jpg", file_type="image", category="production", file_size=10,
                          storage_key=key, user_id=user_id, deleted_at=datetime.datetime(2026, 12, 1, 1, 0) if deleted else None)
    db_session.add(att)
    db_session.commit()
    return att.id, key


def _defect(order_id: int, hour: int, **fields) -> int:
    at = kst_day_start_utc(get_today_kst()) + datetime.timedelta(hours=hour)
    row = ProductionDefect(order_id=order_id, reason="파손", reported_at=at, reported_by_name="박엣지", reported_by_label=label("edge"),
                           customer_name="정하늘", product_label="붙박이장", **fields)
    db_session.add(row)
    db_session.commit()
    return row.id


def _line(html: str, defect_id: int) -> str:
    here = html.index(f'data-foms-defect="{defect_id}"')
    start = html.rindex("<div", 0, here)
    nxt = html.find('data-foms-defect="', here + 10)
    return html[start:nxt if nxt > 0 else html.index("</div>\n</div>", here)]


def _world():
    lead = factory_user("박반장", factory=1, lead=True)
    order = _order("정하늘", 1)
    photo, key = _photo(order.id, lead.id)
    gone, _gone_key = _photo(order.id, lead.id, deleted=True)
    both = _defect(order.id, 3, memo="문짝 모서리가 찍혔어요", attachment_id=photo)
    plain = _defect(order.id, 2)
    lost = _defect(order.id, 1, attachment_id=gone)  # 첨부를 주문 첨부 화면에서 지움 → 사진만 빠진다
    return lead, order, key, both, plain, lost


def test_tab_line_shows_memo_and_photo(client, cohort, monkeypatch):
    monkeypatch.setenv(SWITCH_ENV, "on")
    lead, order, key, both, plain, lost = _world()
    html = _page(client, lead, DEFECTS)
    line = _line(html, both)
    assert (f'<a class="fdf-memo" href="{SHEET}/{order.id}">문짝 모서리가 찍혔어요</a>') in line
    assert (f'<a class="fdf-ph" href="/api/files/view/{key}" target="_blank" rel="noopener" data-foms-defect-photo'
            f' data-download-url="/api/files/download/{key}" aria-label="정하늘 불량 사진 크게 보기">'
            f'<img src="/api/files/thumb/{key}" alt="" width="48" height="48" loading="lazy" decoding="async"></a>') in line
    for other in (_line(html, plain), _line(html, lost)):
        assert "fdf-memo" not in other and "fdf-ph" not in other and "/api/files/" not in other
    pc = _page(client, make_user("정관리", role="ADMIN"), DEFECTS, PC)
    pc_line = _line(pc, both)
    assert '<span class="fpc-pr fdf-memo">문짝 모서리가 찍혔어요</span>' in pc_line and f'<img src="/api/files/thumb/{key}"' in pc_line
    assert "style=" not in line and "style=" not in pc_line


def test_photo_js_loads_for_everyone_only_when_a_photo_is_there(client, cohort, monkeypatch, tmp_path):
    monkeypatch.setenv(SWITCH_ENV, "on")
    sales = make_user("서하나", team="SALES")
    order = _order("정하늘", 1)
    _defect(order.id, 2)
    tag = hashed_asset_ref("js/production/foms-production-defects.js")
    assert tag not in _page(client, sales, DEFECTS, PHONE)  # 단추도 사진도 없으면 그대로 안 실림
    photo, key = _photo(order.id, make_user("박반장", lead=True).id)
    _defect(order.id, 3, attachment_id=photo)
    html = _page(client, sales, DEFECTS, PHONE)
    assert html.count(tag) == 1 and "data-foms-defect-act" not in html  # 영업 = 보기만(단추 0), 사진은 크게 보기
    node = _node()
    page = tmp_path / "defects.html"
    page.write_text(html, encoding="utf-8")
    proc = subprocess.run([node, str(ROOT / "tests/support/production_defects_photo_node_checks.js"), str(page), key],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr


def _count_sql(fn):
    seen = {"n": 0, "defects": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["n"] += 1
        seen["defects"] += "production_defects" in statement

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return seen


def test_photos_and_memos_add_no_queries(client, cohort, monkeypatch):
    """사진 · 메모가 있는 줄을 그려도 쿼리 수 그대로 — 첨부 key 는 목록 쿼리 한 번에 붙여 읽는다(§4-4)."""
    monkeypatch.setenv(SWITCH_ENV, "on")
    lead = factory_user("박반장", factory=1, lead=True)
    order = _order("정하늘", 1)
    for hour in (1, 2, 3):
        _defect(order.id, hour)
    login(client, lead)
    set_cookies(client, TABLET)
    assert client.get(DEFECTS).status_code == 200  # 한 번뿐인 쿼리(설정 등)를 재기에서 뺀다
    plain = _count_sql(lambda: client.get(DEFECTS))
    for hour in (4, 5, 6):
        photo, _key = _photo(order.id, lead.id)
        _defect(order.id, hour, memo=f"메모 {hour}", attachment_id=photo)
    with_photos = _count_sql(lambda: client.get(DEFECTS))
    assert with_photos["defects"] == plain["defects"] == 1
    assert with_photos["n"] == plain["n"], (plain, with_photos)
