"""폰 출고 새 화면 ③ — [전체] 하루 출고표 · 검색 결과 · 세부 창(설계서 docs/specs/2026-12-03-mobile-shipment-my-schedule_SPEC.md §4 · §5 · §6 ③ · §7).

사장님 답(§8.1)을 시험에 옮겨 적는다(시험은 docs 를 읽지 않는다):
- 5 "넷 다 빼기" — 기간 고르기 · 필터 초기화 · AI 제안 칩 · 임박 배지가 새 화면에 없다.
- 6 "'도면 늦음' 하나만" · 7 "빨강은 지난 것만" — 목록 배지는 준비 판정(readiness.py) 그대로.
- 13 "오늘 전체 출고표" — [저장]은 지금과 같은 방아쇠(js-shipment-export-trigger) · 보는 날 칸(name=date).
- 14 "숫자 없이 '전체'" · 4 "팀마다 다르게" — CS 는 '전체'부터(탭 '내 주문 | 전체'). '내 주문' 화면 · 팀별 처음 값은
  test_shipment_phone_mine.py(④).
- 15 "날짜별로 모두" — 검색 결과 = 가까운 날부터 앞의 50건, 쿼리 한 번.
- 16 "세부 창 맨 위 한 줄" — 시공일 바뀜([확인]은 지금 권한 그대로).
- 17 "끝에는 준비 배지, 종류는 둘째 줄" — 별도 시공 줄. 외주 시공 줄은 종류 배지만.
스위치(FOMS_SHIP_PHONE_V2)를 끈 사람 = 지금 카드 화면 · 지금 쿼리 그대로. 이름 · 전화 · 주소는 지어낸 값.
"""
from __future__ import annotations

import datetime
import itertools
import re
from pathlib import Path

import pytest
from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.phone_rows import time_sort_key, time_tone
from models import Order, OrderScheduleDate, SystemSetting, User

ROOT = Path(__file__).resolve().parents[2]
URL = "/erp/shipment"
SHELL = {"X-FOMS-ERP-SHELL": "1"}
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


def _packing(n: int, total: int, **extra) -> dict:
    return {"items": [{"key": f"item{i}_body", "label": "가짜", "checked": i < n} for i in range(total)], **extra}


def _order(customer: str, *, workers: list[str], stage: str = "CONSTRUCTION", status: str | None = None,
           cons: str | None = None, as_visit: str | None = None, packing: dict | None = None, time: str = "",
           manager: str = "가짜영업", phone: str = "010-0000-0000", address: str = "가짜시 가짜구 출고로 1") -> int:
    """시공 단계 ERP 주문 + 일정 줄. 시공일 기본 = 오늘."""
    cons = _d(0) if cons is None and not as_visit else cons
    schedule: dict = {}
    if cons:
        schedule["construction"] = {"date": cons}
    if as_visit:
        schedule["as_visit"] = {"date": as_visit, "type": "AS"}
    shipment: dict = {"construction_workers": workers, "construction_time": time}
    if packing is not None:
        shipment["packing"] = packing
    sd = {
        "parties": {"manager": {"name": manager}, "customer": {"name": customer}, "orderer": {"name": "가짜대리점"}},
        "workflow": {"stage": stage},
        "items": [{"product_name": "가짜장", "spec_width": "2700", "quantity": 1}],
        "site": {"address_full": address},
        "schedule": schedule,
        "shipment": shipment,
    }
    order = Order(received_date=_d(), customer_name=customer, phone=phone, address=address, product="가짜장",
                  status=status or stage, manager_name=manager, is_erp_order=True, structured_data=sd, erp_stage_code=stage)
    db_session.add(order)
    db_session.flush()
    have = {(k, str(d)) for k, d in db_session.query(OrderScheduleDate.kind, OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id)}
    for kind, day in (("construction", cons), ("as_visit", as_visit)):
        if day and (kind, day) not in have:
            db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _seed() -> dict[str, int]:
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    db_session.commit()
    departed = datetime.datetime.combine(get_today_kst(), datetime.time(0, 12)).isoformat() + "+00:00"
    return {
        "late": _order("가짜늦음", workers=[], stage="DRAWING", time="오후 2시"),
        "make": _order("가짜제작", workers=["가짜박기사"], stage="PRODUCTION", time="오전 9시"),
        "ready": _order("가짜준비", workers=["가짜박기사"], packing=_packing(3, 3), time="오후"),
        "go": _order("가짜출발", workers=["가짜최기사"], packing=_packing(3, 3, departed_at=departed,
                                                                       departed_by_name="가짜최기사")),
        "as": _order("가짜에이에스", workers=["가짜최기사"], stage="COMPLETED", status="AS_RECEIVED", as_visit=_d(0)),
        "outsource": _order("가짜외주", workers=["가짜행거외주"]),
        "partner": _order("가짜협력", workers=["가짜부산지사"], packing=_packing(0, 3)),
    }


def _login(client, monkeypatch, *, on: bool, team: str = "CS", role: str = "STAFF") -> User:
    n = next(_seq)
    user = User(username=f"ph_{n}", password=generate_password_hash("x"), role=role, team=team, name=f"가짜사람{n}",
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
    return user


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


def _rows(body: str) -> list[str]:
    """화면 줄의 고객 이름(차례 그대로)."""
    return re.findall(r'<span class="ship-ph-row__cu">([^<]+)</span>', body)


def _section(body: str) -> str:
    start = body.index("data-ship-ph>")
    return body[start:body.index('data-ship-ph-drawer', start)]


# --------------------------------------------------------------------------- #
# 끈 길 = 지금 카드 화면
# --------------------------------------------------------------------------- #
def test_끈_사람은_지금_카드_화면_그대로(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=False)
    body = _get(client, f"{URL}?date={_d(0)}")
    for old in ("erp-shipment-mobile-controls", "erp-shipment-mobile-dates", "erp-shipment-mobile-queue",
                "erp-shipment-mobile-filter-drawer"):
        assert old in body, old
    assert "data-ship-ph" not in body and "phone-schedule.css" not in body and "ready-badge.css" not in body
    assert "가짜늦음" in body  # 지금 카드에도 그날 주문이 다 있다(대조군)


def test_켠_사람은_하루_출고표와_묶음_차례(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True)
    body = _get(client, f"{URL}?date={_d(0)}")
    for old in ("erp-shipment-mobile-controls", "erp-shipment-mobile-queue", "erp-shipment-mobile-filter-drawer"):
        assert old not in body, old
    assert "phone-schedule.css" in body and "ready-badge.css" in body
    sec = _section(body)
    # 묶음 차례 = 시공자 미정 → 설정 차례 시공자 → 맨 끝 별도 시공, AS 는 그 시공자 묶음 끝(PC 표와 같은 build_tablet_day_sheet)
    assert _rows(sec) == ["가짜늦음", "가짜제작", "가짜준비", "가짜출발", "가짜에이에스", "가짜협력", "가짜외주"]
    assert sec.index("시공자 미정 1건") < sec.index("가짜박기사") < sec.index("가짜최기사") < sec.index("별도 시공 2건")
    # 준비 배지 · 띠(답 6 · 7 — 판정은 readiness 그대로)
    assert f'data-ship-ph-row="{ids["late"]}"' in sec and 'data-ready="late"' in sec
    assert '<span class="ship-rb ship-rb--make">제작 중</span>' in sec
    assert '<span class="ship-rb ship-rb--ready">출고 준비 완료</span>' in sec
    assert '<span class="ship-rb ship-rb--go">출발</span>' in sec
    # AS 줄 = 'AS 방문' 딱지, 준비 배지 없음
    as_row = sec[sec.index(f'data-ship-ph-row="{ids["as"]}"'):]
    as_row = as_row[:as_row.index("</button>")]
    assert "AS 방문" in as_row and "ship-rb" not in as_row
    # 답 17 — 별도 시공 줄: 종류 배지는 둘째 줄 앞, 끝은 준비 배지(협력사 시공은 우리가 만든다), 외주는 종류 배지만
    out_row = sec[sec.index(f'data-ship-ph-row="{ids["outsource"]}"'):]
    out_row = out_row[:out_row.index("</button>")]
    assert 'data-sep-kind="outsource"' in out_row and "ship-rb" not in out_row
    part_row = sec[sec.index(f'data-ship-ph-row="{ids["partner"]}"'):]
    part_row = part_row[:part_row.index("</button>")]
    l1, l2 = part_row.split('<span class="ship-ph-row__l2">')
    assert "ship-rb ship-rb--made" in l1 and 'data-sep-kind="partner"' in l2
    assert l2.index('data-sep-kind="partner"') < l2.index("ship-ph-row__pr")
    # 요약 줄(건수에 드는 줄만 — AS · 별도 뺌), 도면 늦음이 맨 앞
    summ = body[body.index('class="ship-ph-sum"'):]
    summ = summ[:summ.index("</p>")]
    assert summ.index("도면 늦음 <b>1</b>") < summ.index("제작 중 <b>1</b>") < summ.index("출고 준비 완료 <b>1</b>")
    assert "출발 <b>1</b>" in summ and "제작 완료" not in summ


def test_답_5_뺀_넷과_답_14_전체는_숫자_없음(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=True)
    sec = _section(_get(client, f"{URL}?date={_d(0)}"))
    for gone in ('name="date_from"', 'name="date_to"', "초기화", "foms-graft-chip", "임박"):
        assert gone not in sec, gone
    tabs = sec[sec.index('<nav class="ship-ph-tabs"'):]
    tabs = tabs[:tabs.index("</nav>")]
    assert re.search(r'aria-current="page">전체</a>', tabs) and "건" not in tabs  # 답 14 · '전체'를 보는 동안 '내 주문'도 안 센다
    # 남긴 것: [오늘] · 날짜 칩 · [다른 날](보는 날 = [저장] 그림 제목 칸) · [AS추천] · [저장]
    assert ">오늘</a>" in sec and "다른 날" in sec and f'name="date" value="{_d(0)}"' in sec
    assert "data-shipment-as-recommend-open" in sec and "js-shipment-export-trigger" in sec
    assert len(re.findall(r'class="ship-ph-chip[ "]', sec)) == 15  # 지금 칩 범위 그대로(오늘 ~ 14일 뒤)


def test_빈_날은_목업_글(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=True)
    sec = _section(_get(client, f"{URL}?date={_d(3)}"))
    assert "이 날은 출고가 없어요" in sec and "ship-ph-row" not in sec


def test_시공시간_판정은_PC_와_같다():
    assert [time_tone(t) for t in ("오전 9시", "오후", "14:00", "9시 30분", "종일", "", "25시")] == \
        ["am", "pm", "pm", "am", "", "", ""]
    assert time_sort_key("오전 9시") < time_sort_key("오후 2시") < time_sort_key("") == 99.0


# --------------------------------------------------------------------------- #
# 검색 — 날짜별로 모두(답 15)
# --------------------------------------------------------------------------- #
def test_검색은_가까운_날부터_날짜별로_모두(app, client, monkeypatch):
    _seed()
    past = _order("가짜찾기지난", workers=["가짜박기사"], cons=_d(-3))
    far = _order("가짜찾기먼날", workers=["가짜박기사"], cons=_d(30))  # 14일 패널 밖도 나온다
    near = _order("가짜찾기가까운", workers=["가짜최기사"], cons=_d(1))
    _order("가짜다른이름", workers=["가짜최기사"], cons=_d(1))  # 음성 대조군
    _login(client, monkeypatch, on=True)
    sec = _section(_get(client, f"{URL}?q=가짜찾기"))
    assert _rows(sec) == ["가짜찾기가까운", "가짜찾기먼날", "가짜찾기지난"]
    assert "가짜다른이름" not in sec and "ship-ph-chip" not in sec and "js-shipment-export-trigger" not in sec
    heads = re.findall(r'<h3 class="ship-ph-day__h">(.*?)</h3>', sec)
    assert len(heads) == 3 and "내일" in heads[0]
    for oid, day in ((near, _d(1)), (far, _d(30)), (past, _d(-3))):
        assert f"/erp/shipment/tablet-sheet/{oid}?date={day}&amp;face=phone" in sec


def test_검색_없는_말(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=True)
    sec = _section(_get(client, f"{URL}?q=없는가짜이름"))
    assert "찾는 주문이 없어요" in sec


def test_검색_쿼리는_한_번이고_끈_길보다_적다(app, client, monkeypatch):
    _seed()
    for i in range(4):
        _order(f"가짜찾기{i}", workers=["가짜박기사"], cons=_d(i * 9))
    _login(client, monkeypatch, on=True)
    url = f"{URL}?q=가짜찾기"
    client.get(url, headers=SHELL)
    on = _statements(client, url)
    hits = [s for s in on if "order_schedule_dates" in s and "LIMIT" in s.upper() and "DISTINCT" in s.upper()]
    assert len(hits) == 1, hits
    _login(client, monkeypatch, on=False)
    client.get(url, headers=SHELL)
    off = _statements(client, url)
    assert len(on) <= len(off), (len(on), len(off))


# --------------------------------------------------------------------------- #
# 쿼리 수 — 줄 수와 상관없다 · 켠 길 ≤ 끈 길
# --------------------------------------------------------------------------- #
def test_하루_출고표_쿼리는_줄_수와_상관없고_끈_길보다_적다(app, client, monkeypatch):
    _seed()
    _login(client, monkeypatch, on=True)
    url = f"{URL}?date={_d(0)}"
    client.get(url, headers=SHELL)
    small = _statements(client, url)
    for i in range(6):
        _order(f"가짜더{i}", workers=["가짜박기사" if i % 2 else "가짜최기사"], stage="PRODUCTION" if i % 3 else "CONSTRUCTION")
    big = _statements(client, url)
    lazy = sorted({m.group(1) for s in big for m in [_LAZY_COLUMN.search(s)] if m})
    assert lazy == []
    assert len(big) - len(small) <= 2, (len(small), len(big))
    _login(client, monkeypatch, on=False)
    client.get(url, headers=SHELL)
    off = _statements(client, url)
    assert len(big) < len(off), (len(big), len(off))


# --------------------------------------------------------------------------- #
# 세부 창(face=phone)
# --------------------------------------------------------------------------- #
def _sheet(client, oid: int, day: str) -> str:
    return _get(client, f"/erp/shipment/tablet-sheet/{oid}?date={day}&face=phone")


def test_세부_창_도면_늦음_내가_할_일과_자리(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True)
    body = _sheet(client, ids["late"], _d(0))
    assert 'class="ship-ph-sheet"' in body and "foms-ship-sheet__titlebar" not in body
    assert 'data-ship-ready="late"' in body and "ship-rd__line--late" in body
    assert "전화 걸기" in body and "지도</a>" in body and "주문 열기" in body
    assert body.index("전화 걸기") < body.index("data-ship-ready") < body.index("주문 열기")
    assert "도면 창구" in body  # 지금 카드의 도면 단계 단추 → 세부 창 할 일 줄
    assert "data-foms-tl-open" in body and "QR 라벨" in body and "data-foms-packing-trigger" in body


def test_세부_창_제작_중_공정과_출발(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True)
    make = _sheet(client, ids["make"], _d(0))
    assert 'data-ship-ready="make"' in make and 'class="ship-proc"' in make
    go = _sheet(client, ids["go"], _d(0))
    assert 'data-ship-ready="go"' in go and "출발 보고를 했어요" in go


def test_세부_창_별도_시공_줄과_AS(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True)
    out = _sheet(client, ids["outsource"], _d(0))
    assert 'data-sep-kind="outsource"' in out and "건수 제외" in out and "data-ship-ready" not in out
    part = _sheet(client, ids["partner"], _d(0))
    assert 'data-sep-kind="partner"' in part and 'data-ship-ready="made"' in part
    as_body = _sheet(client, ids["as"], _d(0))
    assert "AS 내용" in as_body and "AS 방문" in as_body and "data-ship-ready" not in as_body


def test_세부_창_출고_편집_권한(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=True, team="CS")
    cs = _sheet(client, ids["ready"], _d(0))
    assert "출고 정보 수정" in cs and "data-shipment-mobile-edit-trigger" in cs
    _login(client, monkeypatch, on=True, team="SALES")
    sales = _sheet(client, ids["ready"], _d(0))
    assert "출고 정보 수정" not in sales  # D31 — 영업팀은 보기만


def test_세부_창_끈_사람은_지금_서랍_그대로(app, client, monkeypatch):
    ids = _seed()
    _login(client, monkeypatch, on=False)
    plain = _get(client, f"/erp/shipment/tablet-sheet/{ids['ready']}?date={_d(0)}")
    phone = _get(client, f"/erp/shipment/tablet-sheet/{ids['ready']}?date={_d(0)}&face=phone")
    assert phone == plain and "foms-ship-sheet__titlebar" in phone and "ship-ph-sheet" not in phone


def test_세부_창_쿼리와_도면은_누를_때(app, client, monkeypatch):
    """제작 중 줄 세부 창 = 지금 서랍 + 3 이하(도면 수 · 공정 표시 줄 · 생산 회차). 도면 미리보기는 [도면 n장]을 누를 때만."""
    ids = _seed()
    _login(client, monkeypatch, on=True)
    url = f"/erp/shipment/tablet-sheet/{ids['make']}?date={_d(0)}&face=phone"
    client.get(url, headers=SHELL)
    stmts = _statements(client, url)
    assert not [s for s in stmts if "order_attachments" in s and "count" not in s.lower()]  # 미리보기는 안 읽는다
    _login(client, monkeypatch, on=False)
    plain_url = f"/erp/shipment/tablet-sheet/{ids['make']}?date={_d(0)}"
    client.get(plain_url, headers=SHELL)
    plain = _statements(client, plain_url)
    assert len(stmts) - len(plain) <= 3, (len(plain), len(stmts))
    _login(client, monkeypatch, on=True)
    drawings = _get(client, f"/erp/shipment/tablet-sheet/{ids['make']}?face=phone&part=drawings")
    assert "도면이 없어요" in drawings


def test_프리랜서는_내_주문_세부_창만_남의_주문은_404(app, client, monkeypatch):
    """문지기(주문 번호)가 face=phone 갈래도 막는다 — 대조군: 같은 사람의 내 주문은 200 · 새 세부 창."""
    from foms.services.sales_commission.settings import load_settings, save_freelancer
    from models import OrderFreelancerLink

    _seed()
    fl = _login(client, monkeypatch, on=True, team="SALES")
    save_freelancer(db_session, fl.id, {"match_name": "가짜프리", "start_month": "2020-01", "tax_type": "NONE",
                                        "active": True}, base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    own = _order("가짜프리고객", workers=["가짜박기사"], manager="가짜프리")
    other = _order("가짜남의고객", workers=["가짜박기사"])
    if not db_session.query(OrderFreelancerLink).filter_by(order_id=own, user_id=fl.id).count():  # 저장 훅이 이미 잇기도 한다
        db_session.add(OrderFreelancerLink(order_id=own, user_id=fl.id, relation="MANAGER_PRIMARY"))
        db_session.commit()
    assert "ship-ph-sheet" in _sheet(client, own, _d(0))
    for path in (f"/erp/shipment/tablet-sheet/{other}?date={_d(0)}&face=phone",
                 f"/erp/shipment/tablet-sheet/{other}?face=phone&part=drawings"):
        assert client.get(path, headers=SHELL).status_code == 404, path
    body = _get(client, f"{URL}?date={_d(0)}")
    assert "가짜프리고객" in body and "가짜남의고객" not in body and "data-shipment-as-recommend-open" not in body


def test_세부_창_시공일_바뀜_한_줄은_맨_위(app, client, monkeypatch):
    from foms.services import shipment_change_alerts as sca

    ids = _seed()
    _login(client, monkeypatch, on=True)
    monkeypatch.setattr(sca, "collect_shipment_change_alerts", lambda db, rows, uid: {
        r.id: {"alerts": [{"kind": "construction_date", "label": "시공일", "from_md": "12/1", "to_md": "12/9",
                           "detail": ""}]} for r in rows})
    import foms.web.shipment.dashboard as dash
    monkeypatch.setattr(dash, "collect_shipment_change_alerts", sca.collect_shipment_change_alerts)
    body = _sheet(client, ids["ready"], _d(0))
    assert "erp-ship-change" in body and "js-shipment-change-ack" in body
    assert body.index("erp-ship-change") < body.index("전화 걸기")


# --------------------------------------------------------------------------- #
# 자산 · 마크업 규칙
# --------------------------------------------------------------------------- #
def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


PHONE_TEMPLATES = ("shipment_phone.html", "shipment_phone_head.html", "shipment_phone_day.html",
                   "shipment_phone_search.html", "shipment_phone_rows.html", "shipment_phone_sheet.html",
                   "shipment_phone_drawings.html", "shipment_mobile_edit_sheet.html")


def test_새_조각에_인라인_스타일이_없다():
    for name in PHONE_TEMPLATES:
        src = _read(f"templates/shipment/partials/{name}")
        assert 'style="' not in src, name


def test_JS_는_300줄_아래_싱글턴_jQuery_없음_entry_핀():
    js = _read("static/js/shipment/phone-ship-sheet.js")
    assert len(js.splitlines()) < 300 and "jQuery(" not in js and "$(" not in js
    assert "window.__FOMS_SHIP_PHONE_BOUND" in js and "catch (err)" in js and "res.ok" in js
    entry = _read("static/js/shipment/shipment-entry.js")
    assert "'/static/js/shipment/phone-ship-sheet.js?v=20261203a'" in entry
    assert entry.index("pc-ship-sheet.js") < entry.index("phone-ship-sheet.js") < entry.index("foms-packing.js")
    assert "shipment-entry.js') }}?v=20261203y" in _read("templates/shipment/partials/dashboard_scripts.html")
    main = _read("templates/shipment/partials/dashboard_main.html")
    assert "phone-schedule.css') }}?v=20261203c" in main


def test_CSS_는_폰_문지기_안_글자_크기_배율_무채색_배지_없음():
    css = _read("static/css/contexts/shipment/phone-schedule.css")
    body = re.sub(r"/\*.*?\*/", "", css, flags=re.S).strip()
    assert body.startswith("@media (max-width: 991.98px),")
    assert body.count("@media") == 1 and body.endswith("}")
    for size in re.findall(r"font-size:\s*([^;]+);", body):
        assert size.startswith("calc(") and "var(--foms-fs, 1)" in size, size
        assert int(re.search(r"(\d+)px", size).group(1)) >= 14, size
    assert "88vh / var(--foms-ui-zoom, 1)" in body
    for rule in ("ship-ph-as", "ship-ph-urgent", "ship-ph-tm[data-tone"):
        block = body[body.index(rule):]
        block = block[:block.index("}")]
        for hexv in re.findall(r"#([0-9a-fA-F]{6})\b", block):
            r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
            assert not (r == g == b and hexv.lower() != "ffffff"), (rule, hexv)


def test_지금_카드_화면의_수정_시트는_공용_조각과_바이트가_같다(app):
    """수정 시트 · 저장 스크립트를 공용 조각으로 뺐다 — 끈 길(ship_phone_edit_reload 없음) 출력에 새 줄이 없다."""
    from flask import render_template_string

    with app.test_request_context():
        off = render_template_string("{% include 'shipment/partials/shipment_mobile_edit_sheet.html' %}")
        on = render_template_string("{% set ship_phone_edit_reload = true %}"
                                    "{% include 'shipment/partials/shipment_mobile_edit_sheet.html' %}")
    assert off.startswith('<div class="offcanvas offcanvas-bottom"') and off.endswith("</script>")
    assert "foms:ship-phone-edit-saved" not in off and "foms:ship-phone-edit-saved" in on
    assert "window.__FOMS_SHIPMENT_MOBILE_EDIT_BOUND" in off
