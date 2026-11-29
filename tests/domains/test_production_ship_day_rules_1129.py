"""사장님 2026-11-29 답 60 · 61 — 출고 화면과 생산 첫 화면 날짜별 건수 맞추기.

물음: "11월 30일 출고는 10 건인데, 생산은 9건인 이유?" — 차이 두 갈래(``scratchpad/shipcmp_1129/cmp.py`` 실측):

- 60 "시공일 장에 놓기": 지방 주문의 상차 예정일이 **이미 지났는데 아직 제작 완료 전**(접수 ~ 생산 단계)이면 시공일 장에 놓는다.
  줄의 상차 표는 '상차 11/26 지남'. 상차일이 오늘 · 앞날이거나 제작 완료(시공 단계) 뒤면 지금처럼 상차일(음성 대조군).
- 61 "도면 기다림 칸에 "실측 전"": 시공일이 잡힌 실측 단계 주문을 그날 장 '도면 · 컨펌 기다림' 칸에 "실측 전" 줄로(이름 · 번호).
  장 · 띠 출고 건수에 같이 센다(출고 화면과 같은 숫자), 만들 것 · 카드 · 작업 시트 링크 · 행 목록에는 없다. 쿼리 수 그대로.
"""
from __future__ import annotations

import datetime
import re
from itertools import count
from types import SimpleNamespace

from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from foms.services.production.floor_alarm_timed import due_by_factory
from foms.services.production.ship_dates import SHIP_BUILD, SHIP_LOAD, live_condition, ship_dates, ship_fields
from foms.services.production_home_read_model import build_production_home, production_home_counts
from models import Order, User

D = datetime.date
TODAY = D(2026, 11, 29)  # 일
HOME = "/erp/production/home"
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
_seq = count(1)


# --------------------------------------------------------------------------- #
# 60 — 날 고르기 한 곳(ship_dates)
# --------------------------------------------------------------------------- #
def _sd(build: str | None) -> dict:
    return {"schedule": {"construction": {"date": build}} if build else {}, "items": []}


def _ship(build: str | None, loading: str | None, stage: str = "PRODUCTION", today: D | None = TODAY):
    return ship_dates(_sd(build), regional=True, loading_date=loading, partner_org_id=None, stage_code=stage, today=today)


def test_60_지난_상차일인데_제작_완료_전이면_시공일() -> None:
    for stage in ("PRODUCTION", "생산", "DRAWING", "CONFIRM", "MEASURE"):
        assert _ship("2026-11-30", "2026-11-26", stage) == [(D(2026, 11, 30), SHIP_BUILD)], stage
    assert _ship("2026-12-01, 2026-12-03", "2026-11-26") == [(D(2026, 12, 1), SHIP_BUILD), (D(2026, 12, 3), SHIP_BUILD)]


def test_60_음성_대조군_상차일이_오늘_앞날_제작_완료_뒤_시공일_없음은_상차일() -> None:
    assert _ship("2026-11-30", "2026-11-29") == [(D(2026, 11, 29), SHIP_LOAD)]  # 오늘 상차 = 지난 것이 아니다
    assert _ship("2026-12-03", "2026-12-01") == [(D(2026, 12, 1), SHIP_LOAD)]  # 앞날 상차(11-25 · 11-27 결정 그대로)
    assert _ship("2026-11-30", "2026-11-26", "CONSTRUCTION") == [(D(2026, 11, 26), SHIP_LOAD)]  # 제작 완료 = 실렸다
    assert _ship(None, "2026-11-26") == [(D(2026, 11, 26), SHIP_LOAD)]  # 놓을 시공일이 없다
    assert _ship("2026-11-30", "2026-11-26", today=None) == [(D(2026, 11, 26), SHIP_LOAD)]  # 오늘을 안 넘긴 옛 부름


def test_60_줄_표는_상차_지남_표시() -> None:
    order = SimpleNamespace(structured_data=_sd("2026-11-30"), is_regional=True, shipping_scheduled_date="2026-11-26",
                            partner_org_id=None, erp_stage_code="PRODUCTION")
    got = ship_fields(order, TODAY)
    assert got["ship_days"] == [D(2026, 11, 30)] and got["ship_kind"] == SHIP_BUILD and got["ship_due"] == D(2026, 11, 30)
    assert got["ship_mark"] == {"k": "상차", "md": "11/26", "over": True}
    order.erp_stage_code = "CONSTRUCTION"  # 대조군: 제작 완료 뒤는 상차일 그대로, 표에 over 없음
    assert ship_fields(order, TODAY)["ship_mark"] == {"k": "상차", "md": "11/26"}


# --------------------------------------------------------------------------- #
# 화면 — 시드
# --------------------------------------------------------------------------- #
def _login(client, *, team: str = "PRODUCTION", role: str = "STAFF", part: str | None = None) -> User:
    user = User(username=f"shipday_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team,
                name="생산가짜", is_active=True, production_part=part)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _iso(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _md(off: int) -> str:
    day = get_today_kst() + datetime.timedelta(days=off)
    return f"{day.month}/{day.day}"


def _order(name: str, build: str | None, *, stage: str = "PRODUCTION", regional: bool = False,
           loading: str | None = None, files: int = 0) -> Order:
    sd = {"schedule": {"construction": {"date": build}} if build else {},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}},
          "drawing_current_files": [{"key": f"sd1129/{name}/{j}.png", "filename": f"{j}.png"} for j in range(files)]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=(build or None), is_regional=regional, shipping_scheduled_date=loading,
                  structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _strip_n(html: str, key: str) -> str:
    """띠 한 줄의 '만들 것 / 전체' 글."""
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>', cell, re.S).group(1)


def test_60_지난_상차일_생산_주문은_시공일_장에_상차_지남_표_제작_완료는_그대로(client) -> None:
    _login(client)
    making = _order("상차지남가짜", _iso(1), regional=True, loading=_iso(-3))
    made = _order("상차지남완료가짜", _iso(1), stage="CONSTRUCTION", regional=True, loading=_iso(-3))
    ahead = _order("상차앞날가짜", _iso(5), regional=True, loading=_iso(2))  # 대조군: 상차일 장 그대로
    pane = _pane(client, _iso(1))
    row = pane.split(f'data-foms-home-dayrow="{making.id}"', 1)[1].split("</a>", 1)[0]
    assert (f'<span class="fph-due is-past" data-foms-home-ship><i>상차</i><b>{_md(-3)}</b><small>지남</small></span>') in row
    assert f'/{made.id}"' not in pane and f'/{ahead.id}"' not in pane
    recent = _pane(client, "recent")
    assert f'/{made.id}"' in recent and f'/{making.id}"' not in recent  # 제작 완료 = 상차일(지난 7일) 그대로
    load = _pane(client, _iso(2))
    assert f'<i>상차</i><b>{_md(2)}</b><small>D-2</small>' in load and f'/{ahead.id}"' in load
    # PC 도 같은 장, ① 칸에 상차 표
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    pc = _pane(client, _iso(1))
    assert f'data-foms-home-dayrow="{making.id}"' in pc and f"<span>상차 {_md(-3)} 지남</span>" in pc


def test_60_경계_SQL_도_같은_갈래와_현장_알람_오늘_나갈_주문(client) -> None:
    """상차 -12(7일 넘게 지남) · 시공 +2 · 생산 = 시공일로 놓이니 다 읽는 주문(캡에 안 밀린다). 오늘 시공이면 '오늘 나갈 주문'."""
    old_load = _order("옛상차가짜", _iso(2), regional=True, loading=_iso(-12))
    made = _order("옛상차완료가짜", _iso(2), stage="CONSTRUCTION", regional=True, loading=_iso(-12))  # 대조군
    cutoff = (get_today_kst() - datetime.timedelta(days=7)).isoformat()
    live = {oid for (oid,) in db_session.query(Order.id).filter(live_condition(cutoff, _iso(0))).all()}
    assert old_load.id in live and made.id not in live
    today_out = _order("오늘시공상차지남가짜", _iso(0), regional=True, loading=_iso(-2))
    names = [n for names in due_by_factory(db_session, get_today_kst()).values() for n in names]
    assert today_out.customer_name in names


# --------------------------------------------------------------------------- #
# 61 — 실측 전 줄
# --------------------------------------------------------------------------- #
def test_61_실측_단계_주문은_그날_장_기다림_칸에_실측_전_줄로_건수에_센다(client) -> None:
    user = _login(client)
    _order("생산가짜집", _iso(2), files=1)
    pre = _order("실측가짜집", _iso(2), stage="MEASURE")
    gone = _order("실측지남가짜", _iso(-2), stage="MEASURE")      # 지난 시공일 — 안 선다
    nodate = _order("실측날없음가짜", None, stage="MEASURE")         # 시공일 없음 — 안 선다
    far = _order("실측먼날가짜", _iso(20), stage="MEASURE")          # 그 뒤 장 — 안 선다(그날 장만)
    pre_id, others = pre.id, (gone.id, nodate.id, far.id)  # 요청 뒤에는 세션이 닫혀 객체를 못 읽는다
    pane = _pane(client, _iso(2))
    assert "<small>출고 2건 · 만들 것 1" in pane  # 출고 화면과 같은 건수, 만들 것은 생산 주문만
    wait = pane.split('<h3 class="fph-pane__g">도면·컨펌 기다림 1 ', 1)[1].split("<h3", 1)[0]
    line = re.search(rf'<span class="fph-wi has-why" data-foms-home-pre="{pre_id}">(.*?)</span></span>\s*</div>', wait, re.S)
    assert line, wait
    assert f'<b class="fph-wi__nm">실측가짜집</b><small>#{pre_id} · 붙박이장</small>' in line.group(1)
    assert '<span class="fph-wi__why"><b>실측 전</b> · <span>영업 영업가짜</span>' in line.group(1)
    assert f"/sheet/{pre_id}" not in pane  # 작업 시트 링크 없음(만들 것이 없다)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(2)) == "<b>1</b><small> / 2</small>"
    for oid in others:
        assert f'data-foms-home-pre="{oid}"' not in html and f"#{oid} " not in html
    for key in ("recent", "later", "none"):
        assert "data-foms-home-pre" not in _pane(client, key)
    # 행 · 탭 숫자 밖(찾기 · 바뀐 것 · 내 공정은 그대로)
    rows, _stats = build_production_home(db_session, user)
    assert pre_id not in {r["id"] for r in rows} and production_home_counts(rows)["all"] == 1
    # PC: 같은 장 · 작은 줄, 이름은 링크가 아니고 ② 칸이 '실측 전'(아래 줄은 담당만)
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    pc = _pane(client, _iso(2))
    mini = pc.split(f'data-foms-home-dayrow="{pre_id}"', 1)[1].split('<div class="fpc-r', 1)[0]
    assert f'<span class="fpc-nm"><b>실측가짜집</b><small>#{pre_id}</small></span>' in mini
    assert "<b>실측 전</b>" in mini and '<span class="fpc-why"><span>영업 영업가짜</span></span>' in mini
    assert "<small>출고 2건 · 만들 것 1" in pc


def test_61_도면_카드_판에도_카드가_안_생긴다(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _login(client, part="cut")
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    _order("카드생산가짜", _iso(1), files=2)
    pre_id = _order("카드실측가짜", _iso(1), stage="MEASURE").id
    html = client.get(HOME).get_data(as_text=True)  # 처음 여는 장 = 내일
    assert html.count("data-pp-card ") == 2  # 생산 주문 도면 2장만
    assert f'data-foms-home-pre="{pre_id}"' in html and f"/sheet/{pre_id}" not in html
    assert f'data-order-id="{pre_id}"' not in html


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


def test_61_실측_주문을_읽어도_쿼리_수는_그대로(client) -> None:
    _login(client)
    _order("쿼리생산가짜", _iso(1), files=1)
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    _resp, before = _count(lambda: client.get(HOME))
    for i in range(5):
        _order(f"쿼리실측가짜{i}", _iso(1 + i % 3), stage="MEASURE")
    resp, after = _count(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count("data-foms-home-pre=") == 2  # 내일 장(처음 여는 장)에 둘
    assert after == before, (before, after)
