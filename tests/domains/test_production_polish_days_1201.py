"""생산 태블릿 다듬기(사장님 2026-12-01 답 105 · 108 ~ 110 · 113 · 115, D7) — 크게 보기 아래 줄 · 날짜 줄 · 날짜 장 머리 · 작업 시트 머리.

* 답 105(D1): 도면 크게 보기에서 [크게]를 누르면 단추 글이 '원래대로'로 두 글자 길어져 담당 글 칸이 좁아지고, 1280 태블릿 단추 둘 카드에서
  '검수 미정' 조각이 셋째 줄로 밀려 숨었다(줄은 두 줄까지만 보임). 누른 동안만 세 줄까지 보이게 한다 — 단추 글은 그대로.
* 답 108(D4): [수정 제작]한 주문이 날짜 줄에서 새 주문과 똑같이 보였다 → '바뀜' 자리에 빨간 작은 표 '수정 제작'(작업 시트 머리와 같은 판정).
* 답 109(D5): 상차일이 지난 지방 주문만 시공 칩에서 '내일'이 빠졌다(상차 표가 남은 날을 가져감) → 다른 주문처럼 '시공 내일 12/2 (수)'.

이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from itertools import count
from pathlib import Path

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from models import Order, User

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
_seq = count(1)
PARTS_CSS = (ROOT / "static/css/contexts/production/parts.css").read_text(encoding="utf-8")
STYLES = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
ZOOM_JS = (ROOT / "static/js/production/foms-production-parts-zoom.js").read_text(encoding="utf-8")


def _rule(css: str, selector: str) -> str:
    """선택자 그대로 시작하는 규칙 몸(첫 번째)."""
    m = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert m, selector
    return m.group(1)


# ── 답 105(D1) 크게 보기 아래 줄 ─────────────────────────────────────────────────────────────


def test_d1_pressed_big_lets_holder_line_use_three_lines():
    """[크게]를 누른 동안(aria-pressed=true — 손가락 확대도 같은 상태) 담당 글은 세 줄까지 보인다."""
    body = _rule(PARTS_CSS, '.pp-vbot:has(> .pp-vbig[aria-pressed="true"]) .pp-by')
    assert "max-height: calc(69px * var(--foms-fs, 1) + 2px)" in body


def test_d1_control_unpressed_line_and_button_text_unchanged():
    """대조군: 안 누른 때 담당 글은 그대로 두 줄(45px × 배율) · 단추 글은 '크게' ↔ '원래대로' 그대로 · 핀 b."""
    rules = re.findall(r"\.pp-vbot \.pp-by \{([^}]*)\}", PARTS_CSS)
    assert any("max-height: calc(45px * var(--foms-fs, 1) + 2px)" in r for r in rules)
    assert "big.textContent = s.scale > 1 ? '원래대로' : '크게';" in ZOOM_JS
    assert "css/contexts/production/parts.css') }}?v=20261201b" in STYLES


# ── 날짜 장 공용 ─────────────────────────────────────────────────────────────────────────────


def _login(client, *, lead: bool = False) -> None:
    user = User(username=f"polishd_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="반장가짜" if lead else "생산가짜", is_active=True)
    if lead:
        user.production_lead = True
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, build: str | None, *, stage: str = "PRODUCTION", production: dict | None = None,
           regional: bool = False, loading: str | None = None, partner_org_id: int | None = None,
           wish: str | None = None) -> int:
    sd = {"schedule": {"construction": {"date": build}} if build else {},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}}}
    if production:
        sd["production"] = production
    if wish:
        sd["partner_intake"] = {"requested_construction": {"date": wish, "time": "오후"}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=(build or "").split(",")[0].strip() or None, is_regional=regional,
                  shipping_scheduled_date=loading, partner_org_id=partner_org_id, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _row(pane: str, oid: int) -> str:
    found = re.search(rf'data-foms-home-dayrow="{oid}">(.*?)</a>', pane, re.S)
    assert found, f"줄 #{oid} 없음"
    return found.group(1)


def _sg(row: str) -> str:
    return re.search(r'<span class="fph-dr__sg">(.*?)</span>\s*<span class="fph-dr__who">', row, re.S).group(1)


# ── 답 108(D4) 날짜 줄 '수정 제작' 표 ──────────────────────────────────────────────────────────


def test_d4_rework_order_row_has_rework_tag(client):
    _login(client, lead=True)
    rework = _order("수정가짜", _iso(2), production={"rework": {"active": True, "count": 1, "reason": "문짝 흠", "by_name": "반장가짜"}})
    sg = _sg(_row(_pane(client, _iso(2)), rework))
    assert '<small class="is-rework">수정 제작</small>' in sg


def test_d4_control_new_and_finished_rework_rows_have_no_tag(client):
    """대조군: 새 주문 · 수정 제작을 끝낸 주문(active 꺼짐 — 회차 기록은 남음)은 표가 없다(지금 그대로)."""
    _login(client, lead=True)
    new = _order("새주문가짜", _iso(2))
    done = _order("끝난수정가짜", _iso(2), production={"rework": {"active": False, "count": 1, "reason": "문짝 흠"}})
    pane = _pane(client, _iso(2))
    for oid in (new, done):
        assert "수정 제작" not in _sg(_row(pane, oid))
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    body = _rule(css, ".fph-dr .fph-dr__sg small.is-rework")
    assert "color: var(--fph-danger)" in body and "background: var(--fph-danger-50)" in body  # 카드 · 시트 표와 같은 빨강, 무채색 아님
    assert "css/contexts/production/home.css') }}?v=20261201a" in STYLES


# ── 답 109(D5) 상차일 지난 주문 시공 칩 '내일' ──────────────────────────────────────────────────


def _due(row: str) -> str:
    return re.search(r'<span class="fph-due[^"]*" data-foms-home-due>(.*?)</span>', row, re.S).group(1)


def _plain(off: int) -> str:
    day = get_today_kst() + datetime.timedelta(days=off)
    return f"{day.month}/{day.day} ({'월화수목금토일'[day.weekday()]})"


def test_d5_past_loading_row_build_chip_says_tomorrow(client):
    _login(client, lead=True)
    oid = _order("지방지남가짜", _iso(1), regional=True, loading=_iso(-3))  # 상차일 지남 → 지난 7일 장
    due = _due(_row(_pane(client, "recent"), oid))
    assert f"<i>시공</i><b>내일 {_plain(1)}</b>" in due


def test_d5_control_future_loading_row_keeps_plain_build_chip(client):
    """대조군: 상차일이 아직인 지방 주문은 지금처럼 시공 칩은 날만(남은 날은 상차 표 'D-2')."""
    _login(client, lead=True)
    oid = _order("지방앞날가짜", _iso(5), regional=True, loading=_iso(2))
    row = _row(_pane(client, _iso(2)), oid)
    assert f"<i>시공</i><b>{_plain(5)}</b>" in _due(row)
    assert "data-foms-home-ship><i>상차</i>" in row
