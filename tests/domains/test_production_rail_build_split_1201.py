"""생산 첫 화면 날짜 띠 — 지방 시공일('시공만' 알림 줄)은 뒤 숫자에서 빼고 숫자 아래 '시공 N'(사장님 2026-12-01).

"지방 시공이 있는 날짜 줄에는 '시공' 이라고 별도 카운트 해(상차 와 같이)" — 답 "뒤 숫자에서 빼고 '시공 1' 따로"(시안 12/4 "8 / 17" 아래
'시공 1' — 17 + 시공 1 = 출고 화면 건수). 같은 날 "상차는 실제 생산 하는거니깐 카운팅을 같이" — 상차는 숫자에 다시 센다('상차 1 포함').

- 띠 뒤 숫자 = 그날 주문 수(상차 포함 · 알림 줄 뺌), 아래 작은 글 한 줄 '상차 1 시공 1'(겹치면 빈칸으로 잇는다 — 같은 날 "글을 줄여 한 줄로":
  '포함' 꼬리 · 조각 사이 점을 뺐다).
- 장 머리 = '출고 N · 상차 M · 시공 K'(출고 = 상차 · 알림 줄 뺀 수, 답 115 그대로) — 둘 다 없는 장은 '출고 N건' 그대로.
- 만들 것 · 막대 · 도면 x/n 에는 알림 줄이 원래 안 든다(그대로). 시공만 있는 날도 빈 날이 아니다. 쿼리 수 그대로. 이름은 지어낸 값이다.
- 2026-12-03 별도 시공 ④(설계서 2026-12-03-separate-install-count §9.1 — 사장님 답 "별도로 합치기"): '시공 N'은 '별도 N'으로 합쳐졌다
  (띠 아래 · 장 머리 모두 청록 조각 — 띠 ``<span class="is-sep">`` · 장 머리 ``<span class="fph-sep-n">``). 셈은 그대로(알림 줄 1 = 별도 1).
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
TAGS = '<small class="fph-sd__ld">{}</small>'
NB = "&nbsp;"  # 낱말과 숫자 사이 안 꺾이는 빈칸 — 좁은 칸에서 '시공' / '1' 로 갈리지 않게(PC 14px 실측)
SEP = '<span class="is-sep">별도&nbsp;{}</span>'  # 띠 숫자 아래 '별도 n'(청록 — 옛 '시공 n', 별도 시공 ④)
HEAD_SEP = '<span class="fph-sep-n">별도 {}</span>'  # 장 머리 '별도 n'(청록)
_seq = count(1)


def _login(client) -> None:
    user = User(username=f"railbuild_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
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


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def test_시공만_줄이_있는_날은_뒤_숫자가_하나_줄고_아래_시공_1(client) -> None:
    """12/4 꼴: 만들 주문 2 + 지방 시공일 1 → 띠 '2 / 2' + '별도 1'(예전 '2 / 3' · 12-01 '시공 1'), 장 머리 '출고 2 · 별도 1 · 만들 것 2'."""
    _login(client)
    _order("보통하나가짜", _iso(3))
    _order("보통둘가짜", _iso(3))
    _order("지방시공가짜", _iso(3), regional=True, loading=_iso(1))  # 상차 D+1 장 · 시공 D+3 = 알림 줄
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(3)) == "<b>2</b><small> / 2</small>" + TAGS.format(SEP.format(1))
    pane = _pane(client, _iso(3))
    assert _head(pane).startswith(f"출고 2 · {HEAD_SEP.format(1)} · 만들 것 2 · ")
    assert '<h3 class="fph-pane__g is-notice">시공만 1</h3>' in pane  # 알림 줄 묶음은 그대로
    # 장 머리 출고 + 시공 = 띠 뒤 숫자 + 시공(상차가 없는 날은 장 머리 '출고'와 띠 뒤 숫자가 같은 수)
    head = _head(pane)
    assert int(re.search(r"출고 (\d+)", head).group(1)) == int(re.search(r"/ (\d+)<", _strip_n(html, _iso(3))).group(1))


def test_상차_시공_같은_날은_한_줄로_잇는다(client) -> None:
    """상차 1(숫자 안) + 별도 1(숫자 밖) 같은 날: 띠 '2 / 2' + '상차 1 별도 1', 장 머리 '출고 1 · 상차 1 · 별도 1 · 만들 것 2'."""
    _login(client)
    _order("보통가짜", _iso(4))
    _order("지방상차가짜", _iso(8), regional=True, loading=_iso(4))  # 상차 D+4(만들 줄)
    _order("지방시공가짜", _iso(4), regional=True, loading=_iso(2))  # 시공 D+4(알림 줄)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(4)) == "<b>2</b><small> / 2</small>" + TAGS.format(f"상차{NB}1 " + SEP.format(1))  # 점 · '포함' 없이 빈칸 하나(조각 안은 안 꺾임)
    assert _head(_pane(client, _iso(4))).startswith(f"출고 1 · 상차 1 · {HEAD_SEP.format(1)} · 만들 것 2 · ")


def test_시공만_있는_날도_빈_날이_아니다(client) -> None:
    _login(client)
    _order("지방시공가짜", _iso(6), regional=True, loading=_iso(2))
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(6)) == "<b>0</b><small> / 0</small>" + TAGS.format(SEP.format(1))
    assert "is-zero" not in _strip_row(html, _iso(6)) and " · 없음" not in _strip_row(html, _iso(6))
    pane = _pane(client, _iso(6))
    assert _head(pane).startswith(f"출고 0 · {HEAD_SEP.format(1)} · 만들 것 0") and "이 날은 출고가 없어요" not in pane


def test_대조군_상차도_시공도_없는_줄은_글자_그대로(client) -> None:
    """다른 날에 시공만 줄이 더해져도 상차 · 시공 없는 날 줄 · 장은 한 글자도 같다(장 머리 '출고 N건')."""
    _login(client)
    _order("보통하나가짜", _iso(2))
    _order("보통둘가짜", _iso(2))
    before = client.get(HOME).get_data(as_text=True)
    before_pane = _pane(client, _iso(2))
    assert _strip_n(before, _iso(2)) == "<b>2</b><small> / 2</small>" and "fph-sd__ld" not in before
    _order("다른날지방가짜", _iso(7), regional=True, loading=_iso(5))
    after = client.get(HOME).get_data(as_text=True)
    assert _strip_row(after, _iso(2)) == _strip_row(before, _iso(2))
    assert _pane(client, _iso(2)) == before_pane and _head(before_pane).startswith("출고 2건 · 만들 것 2")
    assert _strip_n(after, _iso(7)) == "<b>0</b><small> / 0</small>" + TAGS.format(SEP.format(1))


def test_PC_띠와_장_머리도_같은_규칙(client) -> None:
    _login(client)
    _order("PC보통가짜", _iso(3))
    _order("PC지방가짜", _iso(3), regional=True, loading=_iso(1))
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    html = client.get(HOME + f"?day={_iso(3)}").get_data(as_text=True)
    assert re.search(r'<section class="foms-prod-home[^"]* is-pc[ "]', html)
    assert _strip_n(html, _iso(3)) == "<b>1</b><small> / 1</small>" + TAGS.format(SEP.format(1))
    assert f"<small>출고 1 · {HEAD_SEP.format(1)} · 만들 것 1" in html  # PC 장 머리(home_pc_day_pane)도 같은 글


def test_작은_글은_빈칸_자리에서만_꺾인다() -> None:
    """'상차 1 시공 1'이 숫자 칸보다 길면 칸 밖으로 넘치지 않고 빈칸에서만 다음 줄로(낱말 안은 안 꺾음 — 줄이 커진 값은 보고)."""
    css = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    assert ".fph-sd__ld { display: block; white-space: normal; word-break: keep-all; }" in css
    assert ".fph-sd__n { text-align: right; white-space: nowrap; }" in css  # 숫자 줄('2 / 17')은 그대로 한 줄
    # 폰 · 세로 태블릿 가로 띠: 작은 글이 있는 칸만 날짜 칸이 제 글 폭 아래로 안 준다('일 · D-5'가 '상차'에 붙었다 — 폰 390 실측)
    assert ".fph-sd:has(.fph-sd__ld) { grid-template-columns: minmax(min-content, 1fr) auto; }" in css


def test_숫자_칸은_태블릿_64_PC_75_폰_내_공정은_그대로() -> None:
    """사장님 2026-12-01 "태블릿 2px · PC 13px 넓히기" — 작은 글 둘('상차 1 취소 1' 태블릿 63.4px · PC 14px 74.3px, 1280 · 1920 실측)이
    한 줄에 들어가게 날짜 탭 띠 숫자 칸만 넓힌다. 폰 가로 띠(991px 아래) · '내 공정' 띠(같은 .fph-sd 줄)는 그대로."""
    home = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8")
    pc = (ROOT / "static/css/contexts/production/pc.css").read_text(encoding="utf-8")
    assert ("@media (min-width: 992px) { [data-foms-home-date] .fph-sd { grid-template-columns: calc(88px * var(--foms-fs, 1)) "
            "minmax(0, 1fr) calc(64px * var(--foms-fs, 1)); } }") in home
    assert ("@media (min-width: 992px) { .foms-prod-home.is-pc .fph-sd { grid-template-columns: calc(94px * var(--foms-fs, 1)) "
            "minmax(0, 1fr) calc(75px * var(--foms-fs, 1)); } }") in pc
    # 바탕 줄(내 공정 띠가 쓰는 62px)과 폰 가로 띠 규칙은 그대로
    assert "grid-template-columns: calc(88px * var(--foms-fs, 1)) minmax(0, 1fr) calc(62px * var(--foms-fs, 1));" in home
    assert "  .fph-sd { flex: 0 0 calc(152px * var(--foms-fs, 1)); width: auto; grid-template-columns: minmax(0, 1fr) auto;" in home
    date = (ROOT / "templates/production/partials/home_date.html").read_text(encoding="utf-8")
    mine = (ROOT / "templates/production/partials/home_mine.html").read_text(encoding="utf-8")
    assert "data-foms-home-date>" in date and "data-foms-home-date" not in mine  # 넓힌 규칙은 날짜 탭 띠에만 걸린다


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


def test_시공을_떼어_적어도_쿼리_수는_그대로(client) -> None:
    _login(client)
    _order("쿼리보통가짜", _iso(1))
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    _resp, before = _count(lambda: client.get(HOME))
    for i in range(3):
        _order(f"쿼리지방가짜{i}", _iso(4 + i), regional=True, loading=_iso(1))
    resp, after = _count(lambda: client.get(HOME))
    html = resp.get_data(as_text=True)
    assert all(_strip_n(html, _iso(4 + i)).endswith(TAGS.format(SEP.format(1))) for i in range(3))
    assert after == before, (before, after)
