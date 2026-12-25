"""지방 실측 단계 주문 — 상차일이 오늘 · 지난 날이어도 시공일 장에 '시공만' 알림 줄이 선다(2026-12-01 사장님 답 102 '셋 다 고치기').

고치기 전: '실측 전' 줄(``pre_measure.pre_measure_row``)은 놓을 날(상차일)이 그날 장에 안 서면 줄 자체를 None 으로 버렸고, 알림 줄은
그 줄에서 만들어져 시공일 장에 '시공만' 줄이 안 섰다(출고 화면은 그 날 1건 ↔ 생산 0건). 생산 단계 주문은 같은 꼴에서 알림 줄이 섰다.

고친 뒤: '실측 전' 줄이 그날 장에 안 서도 시공일 장의 알림 줄은 선다 — 글 · 생김새 · 세는 규칙(12-01 뒤 결정: '출고' · 띠 뒤 숫자에서 빼
따로 '시공 N', '만들 것'에는 안 셈)은 생산 단계 주문의 알림 줄과 같다. '실측 전' 줄 자체는 지금처럼 그날 장에만. 쿼리 수 그대로. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re
from itertools import count

from werkzeug.security import generate_password_hash

from db import db_session
from foms.areas.production_floor.service.pre_measure import pre_measure_row as new_pre_measure_row
from foms.core.area import one_job
from foms.services.datetime_kst import get_today_kst
from foms.services.production.pre_measure import pre_measure_row
from models import Order, User
from tests.support.production_open_home import HOME
from tests.support.query_count import count_queries as _count

_seq = count(1)


def _login(client) -> None:
    user = User(username=f"premeas_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="생산가짜", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _day(off: int) -> datetime.date:
    return get_today_kst() + datetime.timedelta(days=off)


def _iso(off: int) -> str:
    return _day(off).isoformat()


def _md(off: int) -> str:
    return f"{_day(off).month}/{_day(off).day}"


def _order(name: str, build: str, *, stage: str = "MEASURE", regional: bool = True, loading: str | None = None) -> int:
    sd = {"schedule": {"construction": {"date": build}},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}}}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=build.split(",")[0].strip(), is_regional=regional,
                  shipping_scheduled_date=loading, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def _strip_n(html: str, key: str) -> str:
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>\s*</a>', cell, re.S).group(1)  # 안쪽 조각(<span>) 뒤까지


def _notice(pane: str, oid: int) -> str:
    found = re.search(rf'<span class="fph-wi has-ship is-notice" data-foms-home-notice="{oid}">(.*?)</span></span>', pane,
                      re.S)
    assert found, f"알림 줄 #{oid} 없음"
    return found.group(1)


def test_지난_상차일_지방_실측_주문도_시공일_장에_시공만_줄과_건수(client) -> None:
    _login(client)
    oid = _order("지방실측가짜", _iso(2), loading=_iso(-1))
    pane = _pane(client, _iso(2))
    assert '<h3 class="fph-pane__g is-notice">시공만 1</h3>' in pane
    line = _notice(pane, oid)
    assert '<b class="fph-wi__nm">지방실측가짜</b>' in line and f"<small>#{oid} · 붙박이장</small>" in line
    assert f'<span class="fph-due"><i>상차</i><b>{_md(-1)}</b><small>지남</small>' in line  # 아직 실측 = '지남'(생산 단계와 같은 글)
    assert "href" not in line and "실측 전" not in line
    assert '<span class="fph-kb" data-sep-kind="load">지방 상차</span>' in line  # 12-03 별도 시공 ④ — 알림 줄 이름 뒤 배지
    assert _head(pane).startswith('출고 0 · <span class="fph-sep-n">별도 1</span> · 만들 것 0')  # 출고 + 별도 = 출고 화면 건수(12-01 '시공' → 12-03 '별도') — 만들 것에는 안 센다
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(2)) == '<b>0</b><small> / 0</small><small class="fph-sd__ld"><span class="is-sep">별도&nbsp;1</span></small>'
    for key in (_iso(2), "recent"):  # '실측 전' 줄 자체는 지금처럼 그날 장에만(상차일 = 지난 날이라 어디에도 안 선다)
        assert f'data-foms-home-pre="{oid}"' not in _pane(client, key)


def test_오늘_상차_지방_실측_주문도_시공일_장에_알림_줄_꼬리_없음(client) -> None:
    _login(client)
    oid = _order("오늘상차실측가짜", _iso(3), loading=_iso(0))
    pane = _pane(client, _iso(3))
    assert _notice(pane, oid).endswith(f'<span class="fph-due"><i>상차</i><b>{_md(0)}</b>')
    assert _head(pane).startswith('출고 0 · <span class="fph-sep-n">별도 1</span> · 만들 것 0')  # 12-03 '시공 1' → '별도 1'


def test_대조군_앞날_상차_지방_실측_수도권_실측은_그대로(client) -> None:
    """상차일이 앞날이면 상차일 장 '실측 전' 줄 + 시공일 장 알림 줄(고치기 전부터) · 수도권 실측은 '실측 전' 줄만."""
    _login(client)
    ahead = _order("앞날상차실측가짜", _iso(5), loading=_iso(2))
    metro = _order("수도권실측가짜", _iso(4), regional=False)
    load = _pane(client, _iso(2))
    assert f'data-foms-home-pre="{ahead}"' in load and "is-notice" not in load
    assert _head(load).startswith("출고 0 · 상차 1 · 만들 것 0")  # 상차일 장은 상차를 따로(사장님 2026-12-01 답 115)
    assert _notice(_pane(client, _iso(5)), ahead)
    build = _pane(client, _iso(4))
    assert f'data-foms-home-pre="{metro}"' in build and "is-notice" not in build
    assert _head(build).startswith("출고 1건 · 만들 것 0")




def test_알림_줄을_그려도_쿼리_수는_그대로(client) -> None:
    _login(client)
    _order("쿼리생산가짜", _iso(1), stage="PRODUCTION", regional=False)
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    _resp, before = _count(lambda: client.get(HOME))
    for i in range(4):
        _order(f"쿼리지방실측가짜{i}", _iso(1), loading=_iso(-1 - i))
    resp, after = _count(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count("data-foms-home-notice=") == 4  # 내일 장(처음 여는 장)에 넷
    assert after == before, (before, after)


def test_new_code_makes_the_same_row(app):
    """새 구역 코드도 '실측 전' 줄의 칸이 모두 같다. 설 장이 없으면 둘 다 None 이다."""
    seen = set()
    for build in (_iso(-3), _iso(0), _iso(2), f"{_iso(1)},{_iso(5)}", _iso(60)):
        for loading in (None, _iso(-1), _iso(0), _iso(1)):
            order = db_session.get(Order, _order("홍길동", build, regional=loading is not None, loading=loading))
            for parties in (order.structured_data["parties"], None, {"customer": "글자", "orderer": {"name": " 박민수 "}}):
                order.structured_data = {**order.structured_data, "parties": parties}
                old = pre_measure_row(order, _day(0))
                with one_job():
                    assert new_pre_measure_row(order, _day(0)) == old
                seen.add((old["ship_mark"] or {}).get("k") if old else "줄 없음")
            db_session.rollback()
    assert {"줄 없음", "상차"} <= seen
