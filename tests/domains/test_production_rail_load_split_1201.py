"""생산 첫 화면 날짜 띠 — 상차 주문은 숫자 아래 작은 글 '상차 N'(사장님 2026-12-01, 같은 날 세 번 고침).

1차(같은 날 첫 판): "시공만 있는 건 따로 분리 해 출고는 14개 인데 15개로 집계되니깐 햇갈려"(운영 PC 12/3 줄 "11 / 15") — 답 "가. 숫자 아래
'상차 1'"으로 뒤 숫자를 '출고'(상차 뺌)로 바꿨다. 2차(같은 날): "생각 해 보니깐 상차는 실제 생산 하는거니깐 카운팅을 같이 해야 될 거같은데" —
답 "'상차 1' 글은 남기기"(시안 12/3 "11 / 15" 아래 "상차 1 포함"). 3차(같은 날): "글을 줄여 한 줄로" — '포함' 꼬리를 뺐다.

- 띠 줄 뒤 숫자 = 그날 주문 수(상차 주문도 센다 · '시공만' 알림 줄은 뺀다 — test_production_rail_build_split_1201), 상차가 있으면 그 아래
  '상차 N'. 상차가 없는 줄은 글자 하나 안 바뀐다. 띠 머리 글은 다시 '만들 것 / 전체'.
- 장 머리는 답 115 그대로 '출고 2 · 상차 1'(출고 = 상차 뺀 수). 앞 숫자(만들 것)는 상차 주문도 센다. 쿼리 수 그대로. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from itertools import count
from pathlib import Path

from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from models import Order, User

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
LOAD = '<small class="fph-sd__ld">상차&nbsp;{}</small>'
_seq = count(1)


def _login(client) -> None:
    user = User(username=f"railload_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="생산가짜", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, build: str, *, regional: bool = False, loading: str | None = None) -> int:
    sd = {"schedule": {"construction": {"date": build}},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": "PRODUCTION"},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="PRODUCTION", manager_name="영업가짜", is_erp_order=True,
                  erp_stage_code="PRODUCTION", erp_construction_date=build, is_regional=regional,
                  shipping_scheduled_date=loading, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _strip_n(html: str, key: str) -> str:
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>\s*</a>', cell, re.S).group(1)  # 안쪽 조각(<span>) 뒤까지


def _strip_row(html: str, key: str) -> str:
    return re.search(rf'<a class="fph-sd[^"]*"\s+href="[^"]*" data-foms-erp-no-shell="1" data-foms-home-daybtn="{key}".*?</a>',
                     html, re.S).group(0)


def _head(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    pane = html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def test_상차가_있는_날은_뒤_숫자에_상차를_세고_아래_상차_1(client) -> None:
    """12/3 꼴(출고 2 + 상차 1): 띠 '3 / 3' + '상차 1' — 장 머리는 답 115 그대로 '출고 2 · 상차 1 · 만들 것 3'."""
    _login(client)
    _order("보통하나가짜", _iso(2))
    _order("보통둘가짜", _iso(2))
    _order("지방상차가짜", _iso(3), regional=True, loading=_iso(2))  # 상차 D+2 · 시공 D+3
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(2)) == "<b>3</b><small> / 3</small>" + LOAD.format(1)  # 뒤 숫자 · 만들 것 모두 상차 주문도 센다
    assert _head(client, _iso(2)).startswith("출고 2 · 상차 1 · 만들 것 3")
    # 알림 줄 = 숫자 밖 '별도 1'(12-01 '시공 1' → 12-03 별도 시공 ④ 답 "별도로 합치기", 청록 조각)
    assert _strip_n(html, _iso(3)) == "<b>0</b><small> / 0</small>" + '<small class="fph-sd__ld"><span class="is-sep">별도&nbsp;1</span></small>'
    assert '<div class="fph-strip__h">출고일 2주<small>만들 것 / 전체</small></div>' in html and "만들 것 / 출고" not in html


def test_상차만_있는_날은_뒤_숫자_1_아래_상차_1(client) -> None:
    _login(client)
    _order("상차만가짜", _iso(5), regional=True, loading=_iso(2))
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(2)) == "<b>1</b><small> / 1</small>" + LOAD.format(1)
    assert 'is-zero' not in _strip_row(html, _iso(2))  # 상차가 있는 날은 빈 날이 아니다(회색 · '없음' 안 붙음)
    assert _head(client, _iso(2)).startswith("출고 0 · 상차 1 · 만들 것 1")


def test_지난_7일_묶음_줄도_장_머리와_같은_숫자(client) -> None:
    """상차일이 지난 지방 주문은 '지난 7일' 장에 선다 — 그 줄도 같은 규칙(뒤 숫자 1 + '상차 1', 장 머리 '출고 0 · 상차 1')."""
    _login(client)
    _order("지난상차가짜", _iso(1), regional=True, loading=_iso(-2))
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, "recent") == "<b>1</b><small> / 1</small>" + LOAD.format(1)
    assert _head(client, "recent").startswith("출고 0 · 상차 1 · 만들 것 1")


def test_대조군_상차가_없는_줄은_글자_그대로(client) -> None:
    """상차 없는 날 줄은 다른 날에 상차 주문이 더해져도 한 글자도 같다(머리 글만 '출고'로)."""
    _login(client)
    _order("보통하나가짜", _iso(2))
    _order("보통둘가짜", _iso(2))
    before = client.get(HOME).get_data(as_text=True)
    assert _strip_n(before, _iso(2)) == "<b>2</b><small> / 2</small>" and "fph-sd__ld" not in before
    _order("다른날상차가짜", _iso(6), regional=True, loading=_iso(4))
    after = client.get(HOME).get_data(as_text=True)
    assert _strip_row(after, _iso(2)) == _strip_row(before, _iso(2))
    assert _strip_n(after, _iso(4)) == "<b>1</b><small> / 1</small>" + LOAD.format(1)


def test_PC_띠도_같은_숫자와_머리_글(client) -> None:
    _login(client)
    _order("PC보통가짜", _iso(2))
    _order("PC지방가짜", _iso(3), regional=True, loading=_iso(2))
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    html = client.get(HOME).get_data(as_text=True)
    assert re.search(r'<section class="foms-prod-home[^"]* is-pc[ "]', html)  # PC 띠(막대 + 도면 글 갈래)
    assert _strip_n(html, _iso(2)) == "<b>2</b><small> / 2</small>" + LOAD.format(1)
    assert "<small>만들 것 / 전체</small>" in html


def test_상차_작은_글은_한_줄_아래_줄_키는_날짜_칸_안에서() -> None:
    """'상차 N'은 숫자 아래 한 줄(블록) — 두 줄 칸의 줄 키를 날짜 칸(.fph-sd__d 1.15)과 같게, 칸 글자 크기를 큰 숫자와 같게 해
    두 줄 합이 늘 날짜 칸보다 낮다(글자 150% 에서 첫 줄이 0.3px 높아져 줄이 커졌던 것 — 12-01 실화면)."""
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert ".fph-sd__n:has(> .fph-sd__ld) { font-size: calc(15px * var(--foms-fs, 1)); line-height: 1.15; }" in css
    assert ".fph-sd__n b { font-size: calc(15px * var(--foms-fs, 1));" in css  # 큰 숫자와 같은 크기
    assert ".fph-sd__ld { display: block; white-space: normal; word-break: keep-all; }" in css  # 시공 · 취소가 붙으면 ' · ' 에서만 꺾임


def _count(fn):
    seen = {"n": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        seen["n"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return result, seen["n"]


def test_상차를_떼어_적어도_쿼리_수는_그대로(client) -> None:
    _login(client)
    _order("쿼리보통가짜", _iso(1))
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    _resp, before = _count(lambda: client.get(HOME))
    for i in range(3):
        _order(f"쿼리지방가짜{i}", _iso(4 + i), regional=True, loading=_iso(1 + i))
    resp, after = _count(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count('<small class="fph-sd__ld">상차&nbsp;1</small>') == 3  # 시공일 셋은 '별도 1'(12-03)
    assert after == before, (before, after)
