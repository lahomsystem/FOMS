"""출고 화면 '잔금 완료' 배지(사장님 2026-12-24, 시안 docs/design/mockups/pc-shipment-balance-paid-badge.html 안 2).

사장님이 고르신 것: ① 이름 옆 배지 + 시공자 이름판 안내(배정은 막지 않는다) ② '잔금 확인'을 누른 주문에만(0원이라고 저절로 붙지
않는다) ③ PC · 태블릿 · 폰 모두, 사무실 직원에게만(시공 기사님께는 안 보인다). 이름 · 전화 · 주소는 지어낸 값.
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.services.shipment.balance_badge import balance_paid
from models import Order
from tests.domains.test_shipment_phone_schedule import URL, _d, _get, _login, _order, _section
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture

ROOT = Path(__file__).resolve().parents[2]
BADGE = '<span class="ship-paid">잔금 완료</span>'
OFFICE = SimpleNamespace(role="STAFF", team="CS", partner_org_id=None, id=1)


def _pay(order_id: int, **payment) -> None:
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    sd["payment"] = payment
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def _seed() -> tuple[int, int]:
    """(확인 누른 주문, 받을 잔금 0원이지만 확인은 안 누른 주문)."""
    paid, zero = _order("가짜완납", workers=["가짜박기사"]), _order("가짜영원", workers=[])
    _pay(paid, balance_confirmed=True)
    _pay(zero, balance=0, balance_confirmed=False)
    return paid, zero


def _row(body: str, row_id: str) -> str:
    start = body.index(f'<tr id="{row_id}"')
    return body[start:body.index("</tr>", start)]


@pytest.mark.parametrize("value,want", [(True, True), ("true", True), (False, False), ("false", False), (None, False)])
def test_확인을_누른_주문만_완료다(value, want):
    order = SimpleNamespace(structured_data={"payment": {"balance_confirmed": value, "balance": 0}})
    assert balance_paid(order, OFFICE) is want


@pytest.mark.parametrize("user", [
    None,
    SimpleNamespace(role="STAFF", team="CONSTRUCTION", partner_org_id=None, id=1),
    SimpleNamespace(role="STAFF", team="CS", partner_org_id=3, id=1),
])
def test_사무실_직원이_아니면_값을_싣지_않는다(user):
    assert balance_paid(SimpleNamespace(structured_data={"payment": {"balance_confirmed": True}}), user) is None


def test_PC표와_태블릿_줄에_배지와_이름판_값이_실린다(app, client, monkeypatch):
    paid, zero = _seed()
    _login(client, monkeypatch, on=False)
    body = _get(client, f"{URL}?date={_d(0)}&ship_pc_table=1")
    assert "balance-badge" in body
    for prefix in ("shipment-row-", "shipment-tgrid-row-"):
        yes, no = _row(body, f"{prefix}{paid}"), _row(body, f"{prefix}{zero}")
        assert yes.count(BADGE) == 1 and 'data-ship-pay="1"' in yes, prefix
        assert BADGE not in no and 'data-ship-pay="0"' in no, prefix


def test_폰_새_화면과_세부_창(app, client, monkeypatch):
    paid, zero = _seed()
    _login(client, monkeypatch, on=True)
    for url in (f"{URL}?date={_d(0)}", f"{URL}?q=가짜완납"):
        sec = _section(_get(client, url))
        # 첫 줄은 준비 배지 · 상차 칩으로 차 있어 이름이 눌린다 — 배지는 이름 바로 아랫줄 맨 앞이다.
        assert f'<span class="ship-ph-row__l2">{BADGE}' in sec, url
        assert sec.count(BADGE) == 1, url
    sheet = _get(client, f"{URL}/tablet-sheet/{paid}?date={_d(0)}&face=phone")
    assert f"가짜완납{BADGE}" in sheet and 'data-ship-pay="1"' in sheet
    sheet = _get(client, f"{URL}/tablet-sheet/{zero}?date={_d(0)}&face=phone")
    assert BADGE not in sheet and 'data-ship-pay="0"' in sheet


def test_폰_옛_카드_화면(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=False)
    body = _get(client, f"{URL}?date={_d(0)}")
    queue = body[body.index("erp-shipment-mobile-queue"):]
    assert re.search(r'foms-queue-card-v2__customer">가짜완납</span>' + re.escape(BADGE), queue)
    assert not re.search(r'foms-queue-card-v2__customer">가짜영원</span>' + re.escape(BADGE), queue)


@pytest.mark.parametrize("on", [True, False])
def test_시공_기사님_화면에는_아무것도_없다(app, client, monkeypatch, on):
    paid, _zero = _seed()
    user = _login(client, monkeypatch, on=on, team="CONSTRUCTION")
    order = db_session.get(Order, paid)
    sd = copy.deepcopy(order.structured_data)
    sd["shipment"]["construction_workers"] = [user.name]
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    urls = [f"{URL}?date={_d(0)}", f"{URL}?date={_d(0)}&ship_pc_table=1", f"{URL}?q=가짜완납",
            f"{URL}/tablet-sheet/{paid}?date={_d(0)}" + ("&face=phone" if on else "")]
    seen = [_get(client, url) for url in urls]
    assert any("가짜완납" in body for body in seen)  # 빈 화면이라 통과하는 것이 아니다
    for url, body in zip(urls, seen):
        assert "잔금 완료" not in body and "data-ship-pay" not in body and "balance-badge" not in body, url


def test_시공자_고르는_창_제목은_고객_이름이다(app, client, monkeypatch):
    """시안대로 '고객 · 제품' — 대리점 이름과 줄 번호는 안 나온다(사장님 2026-12-24)."""
    paid, _zero = _seed()
    order = db_session.get(Order, paid)
    sd = copy.deepcopy(order.structured_data)
    sd.setdefault("parties", {})["orderer"] = {"name": "가짜대리점"}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()
    _login(client, monkeypatch, on=False)
    body = _get(client, f"{URL}?date={_d(0)}&ship_pc_table=1")
    assert "가짜대리점" in body
    titles = re.findall(r'data-(?:iw-)?label="([^"]* · [^"]*)"', body)
    assert sum(t.startswith("가짜완납 · ") for t in titles) >= 2, titles  # PC 표 · 태블릿 표
    assert not any("가짜대리점" in t for t in titles)
    js = (ROOT / "static/js/shipment/tablet-ship-assign.js").read_text(encoding="utf-8")
    assert "번 · " not in js


def test_이름판_안내_문구와_저장_그림():
    js = (ROOT / "static/js/shipment/tablet-ship-assign.js").read_text(encoding="utf-8")
    assert "[data-ship-pay]" in js and "아직 잔금 확인이 안 된 주문입니다" in js
    # [저장] 그림은 기사님께도 나간다 — 고객 이름에서 배지 글을 뺀다.
    assert ".badge, .ship-paid" in (ROOT / "static/js/shipment/image-export.js").read_text(encoding="utf-8")


@pytest.mark.parametrize("cell,same_line", [(82, False), (104, False), (197, True)])
def test_PC_고객_칸이_좁아도_이름이_눌리지_않는다(cell, same_line):
    """100% 배율이면 고객 칸이 82px 이라 배지가 이름을 15px 로 눌렀다(2026-12-24 스테이징 실측)."""
    sync_api = pytest.importorskip("playwright.sync_api")
    css = (ROOT / "static/css/contexts/shipment/balance-badge.css").read_text(encoding="utf-8")
    with sync_api.sync_playwright() as p:
        if not Path(p.chromium.executable_path).exists():
            pytest.skip("크롬이 깔려 있지 않다")
        browser = p.chromium.launch()
        page = browser.new_page()
        page.set_content(f'<style>{css}</style><div style="width:{cell}px;font-size:13px"><div class="ship-cust">'
                         f'<span class="ship-cust__n">가나다</span>{BADGE}</div></div>')
        clipped, name_y, badge_y = page.evaluate("""() => {
            const n = document.querySelector('.ship-cust__n'), b = document.querySelector('.ship-paid');
            const mid = e => { const r = e.getBoundingClientRect(); return r.y + r.height / 2; };
            return [n.scrollWidth > n.clientWidth, mid(n), mid(b)];
        }""")
        browser.close()
    assert not clipped
    assert (abs(name_y - badge_y) < 6) is same_line
