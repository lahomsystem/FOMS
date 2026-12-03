"""폰 출고 새 화면 ④ — '내 주문' 2주 일정표 · '내 주문 | 전체' 전환 · 사람별 처음 화면
(설계서 docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md §4.1 · §4.3 · §5 · §6 ④ · §7).

사장님 답(§8.1)을 시험에 옮겨 적는다(시험은 docs 를 읽지 않는다):
- 2 "2주만 보이기" — 오늘 ~ 14일 뒤(지금 날짜 패널 범위)만, 그 뒤 주문은 없다(더 보기 없음).
- 3 "넣기" — 내 AS 방문 줄도 'AS 방문' 딱지로 들어간다.
- 4 "팀마다 다르게" — 영업팀 '내 주문', CS · 회계 · 출고팀 · 관리자 '전체', 시공팀 · 프리랜서는 늘 자기 것.
  '내 작업만 보기'를 켜 둔 분은 '내 주문'부터. 전환은 출고 화면에만(mine 값을 쓰지 않는다). 마지막 고른 것을 기억하지 않는다.
- 13 "오늘 전체 출고표" — '내 주문' 화면의 [저장]도 오늘 전체 출고표.
- 14 "숫자 없이 '전체'".
- 17 "끝에는 준비 배지, 종류는 둘째 줄".
스위치(FOMS_SHIP_PHONE_V2)를 끈 사람 = 지금 카드 화면 · 지금 쿼리 그대로. 이름 · 전화 · 주소는 지어낸 값.
"""
from __future__ import annotations

import datetime
import itertools
import re
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.phone_rows import mine_pairs
from foms.services.shipment.phone_scope import phone_scope, table_args, team_start
from models import Order, OrderScheduleDate, SystemSetting, User

URL = "/erp/shipment"
SHELL = {"X-FOMS-ERP-SHELL": "1"}
ME = "가짜영업"
_seq = itertools.count(1)
SETTINGS = {
    "construction_workers": [{"name": "가짜박기사", "capacity": 30, "off_dates": []},
                             {"name": "가짜최기사", "capacity": 30, "off_dates": []}],
    "as_technicians": ["가짜AS기사"],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"}],
}
_LAZY_COLUMN = re.compile(r"SELECT orders\.(\w+) AS \w+\s+FROM orders\s+WHERE orders\.id = ")


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _order(customer: str, *, days: tuple[str, ...] = (), manager: str = ME, workers: tuple[str, ...] = ("가짜박기사",),
           stage: str = "CONSTRUCTION", status: str | None = None, as_visit: str | None = None,
           items: list | None = None, time: str = "") -> int:
    """ERP 주문 + 일정 줄(시공일 여럿 · AS 방문). 시공일 기본 = 오늘(AS 방문만 준 주문은 시공일 없음)."""
    days = days or ((_d(0),) if not as_visit else ())
    schedule: dict = {"construction": {"date": ",".join(days)}} if days else {}
    if as_visit:
        schedule["as_visit"] = {"date": as_visit, "type": "AS"}
    sd = {
        "parties": {"manager": {"name": manager}, "customer": {"name": customer}},
        "workflow": {"stage": stage},
        "items": items or [{"product_name": "가짜장", "spec_width": "2700", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 출고로 1"},
        "schedule": schedule,
        "shipment": {"construction_workers": list(workers), "construction_time": time},
    }
    order = Order(received_date=_d(), customer_name=customer, phone="010-0000-0000", address="가짜시 가짜구 출고로 1",
                  product="가짜장", status=status or stage, manager_name=manager, is_erp_order=True, structured_data=sd,
                  erp_stage_code=stage)
    db_session.add(order)
    db_session.flush()
    have = {(k, str(d)) for k, d in db_session.query(OrderScheduleDate.kind, OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id)}
    for kind, day in [("construction", d) for d in days] + ([("as_visit", as_visit)] if as_visit else []):
        if (kind, day) not in have:
            db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _seed() -> dict[str, int]:
    """내 주문(영업 가짜영업) 여섯 줄 + 남의 주문(음성 대조군) — 대조군은 같은 날 · 같은 시공자라 '전체'에는 보인다."""
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    return {
        "late": _order("가짜늦음", workers=(), stage="DRAWING", time="오후 2시"),
        "make": _order("가짜제작", stage="PRODUCTION", time="오전 9시"),
        "tomorrow": _order("가짜내일", days=(_d(1),)),
        "edge": _order("가짜마지막날", days=(_d(14),)),
        "beyond": _order("가짜보름뒤", days=(_d(15),)),
        "past": _order("가짜어제", days=(_d(-1),)),
        "as": _order("가짜에이에스", stage="COMPLETED", status="AS_RECEIVED", as_visit=_d(2), workers=("가짜최기사",)),
        "partner": _order("가짜협력", workers=("가짜부산지사",), days=(_d(3),)),
        "other": _order("가짜남의주문", manager="가짜남의영업"),
    }


def _login(client, monkeypatch, *, on: bool = True, team: str = "SALES", role: str = "STAFF", name: str = ME) -> int:
    n = next(_seq)
    user = User(username=f"pm_{n}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True)
    db_session.add(user)
    db_session.commit()
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    if on:
        monkeypatch.setenv("FOMS_SHIP_PHONE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_SHIP_PHONE_V2_COHORT", str(user.id))
    else:
        monkeypatch.delenv("FOMS_SHIP_PHONE_V2_ENABLED", raising=False)
        monkeypatch.delenv("FOMS_SHIP_PHONE_V2_COHORT", raising=False)
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user.id


def _get(client, url: str) -> str:
    resp = client.get(url, headers=SHELL)
    assert resp.status_code == 200, (url, resp.status_code)
    return resp.get_data(as_text=True)


def _statements(client, url: str) -> list[str]:
    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):
        seen.append(statement)

    dc.reset_dashboard_cache_runtime_for_tests()
    event.listen(engine, "before_cursor_execute", _before)
    try:
        assert client.get(url, headers=SHELL).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return seen


def _section(body: str) -> str:
    start = body.index("data-ship-ph>")
    return body[start:body.index("data-ship-ph-drawer", start)]


def _rows(sec: str) -> list[str]:
    return re.findall(r'<span class="ship-ph-row__cu">([^<]+)</span>', sec)


def _tabs(sec: str) -> str:
    if "ship-ph-tabs" not in sec:
        return ""
    part = sec[sec.index('<nav class="ship-ph-tabs"'):]
    return part[:part.index("</nav>")]


def _row(sec: str, oid: int, day: str) -> str:
    part = sec[sec.index(f'data-ship-ph-row="{oid}" data-ship-ph-sheet="/erp/shipment/tablet-sheet/{oid}?date={day}'):]
    return part[:part.index("</button>")]


def _mode(sec: str) -> str:
    if "ship-ph-list is-mine" in sec:
        return "mine"
    return "search" if "ship-ph-list is-find" in sec else "day"


# --------------------------------------------------------------------------- #
# '내 주문' 2주 일정표
# --------------------------------------------------------------------------- #
def test_영업팀은_내_주문_2주부터_남의_주문은_안_섞인다(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch)
    sec = _section(_get(client, URL))
    assert _mode(sec) == "mine"
    # 날짜 차례 → 그날 시공시간 차례. 2주 끝날(14일 뒤)은 들고 보름 뒤 · 어제는 없다(답 2). AS 방문 줄도 든다(답 3).
    assert _rows(sec) == ["가짜제작", "가짜늦음", "가짜내일", "가짜에이에스", "가짜협력", "가짜마지막날"]
    assert "가짜보름뒤" not in sec and "가짜어제" not in sec and "다음 2주" not in sec
    # 음성 대조군 — 남의 주문은 같은 날 같은 시공자인데 '내 주문'엔 없고 '전체'엔 있다(모집단 안의 대조군).
    assert "가짜남의주문" not in sec
    assert "가짜남의주문" in _section(_get(client, f"{URL}?ship_view=all"))
    heads = re.findall(r'<h3 class="ship-ph-day__h">(.*?)</h3>', sec)
    assert len(heads) == 5 and "오늘" in heads[0] and "내일" in heads[1]
    # 줄 = 시공시간 · 고객 · 끝 준비 배지 / 제품 · 시공자(없으면 '시공자 미정'), 도면 늦음은 빨간 띠
    late = _row(sec, ids["late"], _d(0))
    assert 'data-ready="late"' in late and "ship-rb--late" in late and "시공자 미정" in late
    assert 'data-tone="pm"' in late and "오후 2시" in late
    make = _row(sec, ids["make"], _d(0))
    assert "data-ready" not in make and '<span class="ship-rb ship-rb--make">제작 중</span>' in make
    as_row = _row(sec, ids["as"], _d(2))
    assert "AS 방문" in as_row and "ship-rb" not in as_row
    # 답 17 — 별도 시공(협력사 시공) 줄: 끝은 준비 배지, 종류 배지는 둘째 줄 앞
    l1, l2 = _row(sec, ids["partner"], _d(3)).split('<span class="ship-ph-row__l2">')
    assert "ship-rb ship-rb--" in l1 and 'data-sep-kind="partner"' in l2
    assert l2.index('data-sep-kind="partner"') < l2.index("ship-ph-row__pr")


def test_탭_숫자는_내_주문만_전체는_숫자_없음(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch)
    tabs = _tabs(_section(_get(client, URL)))
    mine, whole = tabs.split("</a>")[:2]
    # 건 = 건수에 드는 줄(AS · 별도 뺌 — 날짜 칩 숫자와 같은 셈), 늦음 = 빨간 띠 줄
    assert 'aria-current="page"' in mine and "ship-ph-tab__dot" in mine
    assert '<span class="ship-ph-tab__n">4건</span>' in mine and "· 늦음 1" in mine
    assert whole.rstrip().endswith(">전체") and "건" not in whole and "aria-current" not in whole  # 답 14
    # '전체'를 보는 동안은 '내 주문'을 세지 않는다(2주 패널 전량을 거르지 않게) — 글자만
    tabs_all = _tabs(_section(_get(client, f"{URL}?ship_view=all")))
    mine_all, whole_all = tabs_all.split("</a>")[:2]
    assert "건" not in mine_all and "aria-current" not in mine_all and 'aria-current="page"' in whole_all


def test_시공일이_여럿인_주문은_날마다_한_줄_그날_품목만(app, client, monkeypatch):
    _seed()
    oid = _order("가짜여러날", days=(_d(4), _d(6)), items=[
        {"product_name": "가짜앞날장", "spec_width": "2700", "quantity": 1, "construction_date": _d(4)},
        {"product_name": "가짜뒷날장", "spec_width": "1800", "quantity": 1, "construction_date": _d(6)},
    ])
    _login(client, monkeypatch)
    sec = _section(_get(client, URL))
    first, second = _row(sec, oid, _d(4)), _row(sec, oid, _d(6))
    assert "가짜앞날장" in first and "가짜뒷날장" not in first
    assert "가짜뒷날장" in second and "가짜앞날장" not in second
    assert _rows(sec).count("가짜여러날") == 2


def test_빈_화면_글(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, name="가짜새영업")
    sec = _section(_get(client, URL))
    assert "앞으로 2주 동안 내 주문 출고가 없어요" in sec and "ship-ph-row" not in sec
    assert "건</span>" not in _tabs(sec)  # 0건을 두 번 말하지 않는다


def test_내_주문_화면의_저장은_오늘_전체_출고표(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch)
    client.set_cookie("foms_ptr", "coarse")  # 폰(터치 + 992 미만 창) — PC 표 대신 늦게 받는 자리표
    client.set_cookie("foms_vw", "narrow")
    body = _get(client, URL)
    sec = _section(body)
    # 머리: [저장]은 있고 [AS추천]은 '전체' 하루 출고표에만 · 그림 제목 날 = 오늘(숨은 날짜 칸)
    assert "js-shipment-export-trigger" in sec and "data-shipment-as-recommend-open" not in sec
    assert f'<input type="hidden" name="date" value="{_d(0)}">' in sec and "ship-ph-chip" not in sec
    src = re.search(r'data-ship-pc-table-src="([^"]+)"', body).group(1).replace("&amp;", "&")
    assert f"date={_d(0)}" in src and "mine=&" in src + "&" and "ship_view" not in src and "ship_pc_table=1" in src
    table = _get(client, src)
    assert f'data-order-id="{ids["other"]}"' in table and f'data-order-id="{ids["tomorrow"]}"' not in table


# --------------------------------------------------------------------------- #
# 사람별 처음 화면 · 전환
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("team, role, mode, tabs", [
    ("SALES", "STAFF", "mine", True),
    ("MEASURE", "STAFF", "mine", True),
    ("CS", "STAFF", "day", True),
    ("ACCOUNTING", "STAFF", "day", True),
    ("SHIPMENT", "STAFF", "day", True),
    ("SALES", "ADMIN", "day", True),
    ("CONSTRUCTION", "STAFF", "mine", False),
    ("DRAWING", "STAFF", "day", False),  # 답에 없는 팀 — ③ 화면 그대로
])
def test_팀별_처음_화면(app, client, monkeypatch, team, role, mode, tabs):
    _seed()
    _login(client, monkeypatch, team=team, role=role)
    sec = _section(_get(client, URL))
    assert _mode(sec) == mode
    assert bool(_tabs(sec)) is tabs


def test_내_작업만_보기를_켠_분은_내_주문부터(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, team="CS")
    client.set_cookie("erp_mine_only", "1")
    assert _mode(_section(_get(client, URL))) == "mine"
    client.delete_cookie("erp_mine_only")
    assert _mode(_section(_get(client, f"{URL}?mine=1"))) == "mine"
    assert _mode(_section(_get(client, URL))) == "day"  # 마지막 고른 것을 기억하지 않는다


def test_전환은_출고_화면에만_mine_값을_안_쓴다(app, client, monkeypatch):
    """탭 · 칩 · [오늘] · 폼은 ship_view 만 잇는다 — erp-mine-only.js 는 mine 이 든 링크를 누를 때만 전역 쿠키를 바꾼다."""
    _seed()
    _login(client, monkeypatch, team="CS")
    client.set_cookie("erp_mine_only", "1")
    resp = client.get(f"{URL}?ship_view=all&mine=1", headers=SHELL)  # 셸이 쿠키를 보고 mine=1 을 붙여 와도
    sec = _section(resp.get_data(as_text=True))
    assert _mode(sec) == "day" and "가짜남의주문" in sec  # '전체'는 전체
    assert "erp_mine_only" not in " ".join(resp.headers.getlist("Set-Cookie"))
    hrefs = re.findall(r'href="(/erp/shipment[^"]*)"', sec)
    assert hrefs and all("mine=" not in h for h in hrefs), hrefs
    assert all("ship_view=" in h for h in hrefs), hrefs
    assert sec.count('<input type="hidden" name="ship_view" value="all">') == 2  # 찾기 폼 · [다른 날] 폼
    assert 'name="mine"' not in sec
    client.delete_cookie("erp_mine_only")


def test_날짜를_집어_들어온_주소는_그날_전체(app, client, monkeypatch):
    """알림 · 옛 링크(?date=)는 지금처럼 그날 출고표 — ship_view 가 있으면 그것이 앞선다."""
    _seed()
    _login(client, monkeypatch)
    sec = _section(_get(client, f"{URL}?date={_d(1)}"))
    assert _mode(sec) == "day" and _rows(sec) == ["가짜내일"]
    assert _mode(_section(_get(client, f"{URL}?date={_d(1)}&ship_view=mine"))) == "mine"


def test_시공팀은_내_주문_고정(app, client, monkeypatch):
    _seed()
    _order("가짜다른기사일", workers=("가짜최기사",), manager="가짜남의영업")
    _login(client, monkeypatch, team="CONSTRUCTION", name="가짜박기사")
    for url in (URL, f"{URL}?ship_view=all", f"{URL}?date={_d(0)}"):
        sec = _section(_get(client, url))
        assert _mode(sec) == "mine" and not _tabs(sec), url
        assert "가짜남의주문" in sec and "가짜다른기사일" not in sec  # 시공 범위(내가 가는 집)


def test_프리랜서는_내_주문_고정(app, client, monkeypatch):
    from foms.services.sales_commission.settings import load_settings, save_freelancer
    from models import OrderFreelancerLink

    _seed()
    uid = _login(client, monkeypatch, name="가짜프리사람")
    save_freelancer(db_session, uid, {"match_name": "가짜프리", "start_month": "2020-01", "tax_type": "NONE",
                                      "active": True}, base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    own = _order("가짜프리고객", manager="가짜프리", days=(_d(2),))
    if not db_session.query(OrderFreelancerLink).filter_by(order_id=own, user_id=uid).count():
        db_session.add(OrderFreelancerLink(order_id=own, user_id=uid, relation="MANAGER_PRIMARY"))
        db_session.commit()
    sec = _section(_get(client, f"{URL}?ship_view=all"))
    assert _mode(sec) == "mine" and not _tabs(sec)
    assert _rows(sec) == ["가짜프리고객"]


def test_검색은_보는_탭_범위를_따른다(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch)
    mine = _section(_get(client, f"{URL}?q=가짜&ship_view=mine"))
    whole = _section(_get(client, f"{URL}?q=가짜&ship_view=all"))
    assert _mode(mine) == "search" and "가짜남의주문" not in mine and "가짜내일" in mine
    assert "가짜남의주문" in whole
    # 찾는 동안에도 탭이 있고 찾을 말을 잇는다 · 닫기는 그 탭으로
    tabs = _tabs(mine)
    assert "ship_view=all&amp;q=" in tabs and "ship_view=mine&amp;q=" in tabs
    assert '<input type="hidden" name="ship_view" value="mine">' in mine
    assert 'class="ship-ph-find__x" href="/erp/shipment?ship_view=mine"' in mine


ADD_HREF = "/add?open=erp-order&amp;wizard=1"


def _head(sec: str) -> str:
    part = sec[sec.index('<div class="ship-ph-head">'):]
    return part[:part.index("</div>")]


@pytest.mark.parametrize("team, url, mode", [
    ("SALES", URL, "mine"),
    ("CS", URL, "day"),
    ("SALES", f"{URL}?q=가짜&ship_view=all", "search"),
    ("CONSTRUCTION", URL, "mine"),
])
def test_주문_만들기는_떠_있지_않고_머리_줄_끝에(app, client, monkeypatch, team, url, mode):
    """사장님 12-03 "+ 단추 가림부터 고치기" — 떠 있는 + 가 오른쪽 아래 줄의 준비 배지를 가렸다. 새 화면은 머리 줄 끝 [+]."""
    _seed()
    _login(client, monkeypatch, team=team)
    sec = _section(_get(client, url))
    assert _mode(sec) == mode and "foms-shell-fab" not in sec
    head = _head(sec)
    add = f'<a class="ship-ph-hbtn ship-ph-hbtn--add" href="{ADD_HREF}" aria-label="주문 생성">'
    assert add in head and head.rstrip().endswith("</a>")  # 같은 주소 · 같은 이름, 머리 줄 맨 끝
    assert head.index('class="ship-ph-find') < head.index(add)
    assert ('has-x' in head) is (mode == "search")  # [찾기 닫기]가 있을 때만 찾기 칸 오른쪽 자리를 비운다


def test_끈_사람의_떠_있는_주문_만들기는_그대로(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=False)
    body = _get(client, URL)
    assert f'<a class="foms-shell-fab" href="{ADD_HREF}" aria-label="주문 생성">' in body  # 같은 주소 · 같은 이름(대조)
    assert "ship-ph-hbtn--add" not in body


# --------------------------------------------------------------------------- #
# 스위치 꺼짐 · 쿼리
# --------------------------------------------------------------------------- #
def test_끈_사람은_ship_view_를_모른다(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=False)
    plain_url, view_url = f"{URL}?date={_d(0)}", f"{URL}?date={_d(0)}&ship_view=mine"
    client.get(plain_url, headers=SHELL)
    plain, viewed = _statements(client, plain_url), _statements(client, view_url)
    assert plain == viewed
    body = _get(client, view_url)
    assert "erp-shipment-mobile-queue" in body and "ship-ph-tabs" not in body and "data-ship-ph" not in body
    assert "가짜남의주문" in body  # 지금 카드는 '전체'(쿠키 없음)


def test_내_주문_쿼리는_줄_수와_상관없고_거르기는_한_번(app, client, monkeypatch):
    import foms.web.shipment.dashboard as dash

    _seed()
    _login(client, monkeypatch)
    client.get(URL, headers=SHELL)
    small = _statements(client, URL)
    for i in range(6):
        _order(f"가짜더{i}", days=(_d(i), _d(i + 5)), stage="PRODUCTION" if i % 2 else "CONSTRUCTION")
    calls: list[int] = []
    real = dash.is_order_related_to_user
    monkeypatch.setattr(dash, "is_order_related_to_user", lambda o, u, **kw: calls.append(o.id) or real(o, u, **kw))
    big = _statements(client, URL)
    assert calls and sorted(set(calls)) == sorted(calls), "같은 주문을 두 번 거른다(mine 이중 적용)"
    assert [m.group(1) for s in big for m in [_LAZY_COLUMN.search(s)] if m] == []
    assert len(big) == len(small), (len(small), len(big))
    # '전체' 하루 보기와 견줘도 늘지 않는다(거르기 하이드레이트 1 · 날 열네 개도 쿼리 0)
    whole = _statements(client, f"{URL}?ship_view=all")
    assert len(big) <= len(whole) + 1, (len(big), len(whole))


# --------------------------------------------------------------------------- #
# 순수 함수
# --------------------------------------------------------------------------- #
def _user(team: str, role: str = "STAFF") -> SimpleNamespace:
    return SimpleNamespace(team=team, role=role)


def test_처음_화면_표():
    assert [team_start(_user(t), freelancer=False) for t in ("SALES", "MEASURE", "CS", "ACCOUNTING", "SHIPMENT")] == \
        ["mine", "mine", "all", "all", "all"]
    assert team_start(_user("SALES", "ADMIN"), freelancer=False) == "all"
    assert team_start(_user("CONSTRUCTION", "ADMIN"), freelancer=False) == "fixed"
    assert team_start(_user("SALES"), freelancer=True) == "fixed"
    assert team_start(_user("DRAWING"), freelancer=False) is None and team_start(_user("PRODUCTION"), freelancer=False) is None
    sales = _user("SALES")
    assert phone_scope(sales, freelancer=False, global_mine=False, view_arg=None, day_arg=False).view == "mine"
    assert phone_scope(sales, freelancer=False, global_mine=False, view_arg="all", day_arg=False).mine_only is False
    assert phone_scope(sales, freelancer=False, global_mine=True, view_arg="all", day_arg=False).mine_only is False
    assert phone_scope(sales, freelancer=False, global_mine=False, view_arg="엉뚱", day_arg=True).view == "all"
    cs = phone_scope(_user("CS"), freelancer=False, global_mine=True, view_arg=None, day_arg=False)
    assert (cs.view, cs.mine_only, cs.keep) == ("mine", True, {"ship_view": "mine"})
    legacy = phone_scope(_user("DRAWING"), freelancer=False, global_mine=True, view_arg="mine", day_arg=False)
    assert (legacy.view, legacy.tabs, legacy.mine_only, legacy.keep) == ("all", False, True, {"mine": "1"})
    fixed = phone_scope(_user("CONSTRUCTION"), freelancer=False, global_mine=True, view_arg="all", day_arg=True)
    assert (fixed.view, fixed.tabs, fixed.mine_only, fixed.keep) == ("mine", False, True, {})


def test_저장_표_주소_값():
    sales_mine = phone_scope(_user("SALES"), freelancer=False, global_mine=False, view_arg=None, day_arg=False)
    assert table_args(sales_mine, {"ship_view": "mine", "date": "2099-01-09"}, today="2099-01-01") == \
        {"date": "2099-01-01", "mine": ""}
    cs_all = phone_scope(_user("CS"), freelancer=False, global_mine=True, view_arg="all", day_arg=True)
    assert table_args(cs_all, {"ship_view": "all", "date": "2099-01-09", "mine": "1"}, today="2099-01-01") == \
        {"date": "2099-01-09", "mine": ""}
    fixed = phone_scope(_user("CONSTRUCTION"), freelancer=False, global_mine=True, view_arg=None, day_arg=False)
    assert table_args(fixed, {}, today="2099-01-01") == {"date": "2099-01-01"}


def test_내_주문_짝은_기간_안_날만_날마다_한_짝():
    def order(oid: int, cons: list[str], visits: list[str] = (), status: str = "CONSTRUCTION"):
        lines = [SimpleNamespace(kind="construction", date=d) for d in cons]
        lines += [SimpleNamespace(kind="as_visit", date=d) for d in visits]
        return SimpleNamespace(id=oid, status=status, schedule_dates=lines, structured_data={})

    two_days = order(1, ["2099-01-02", "2099-01-05", "2099-01-20"])
    as_same_day = order(2, ["2099-01-03"], ["2099-01-03"], status="AS_RECEIVED")
    wish = SimpleNamespace(id=3, status="CONSTRUCTION", structured_data={})  # 일정 줄을 안 읽는다(속성 자체가 없다)
    pairs = mine_pairs([two_days, as_same_day, wish], [(wish, "2099-01-04"), (wish, "2099-01-30")],
                       date_from="2099-01-01", date_to="2099-01-15")
    assert [(o.id, d) for o, d in pairs] == [(1, "2099-01-02"), (2, "2099-01-03"), (3, "2099-01-04"), (1, "2099-01-05")]
