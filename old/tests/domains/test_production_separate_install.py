"""별도 시공 ④ — 생산 탭(설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §9 · §10 ④ · §11 · §2.1 답 10 ~ 12).

견본(그날 = 사흘 뒤 D3 — 띠의 날 줄, 이름 · 주소는 지어낸 값 · 전화 010-0000-0000):
- 우리 셋 — 가짜우리하나(생산) · 가짜우리둘(제작 완료) · 가짜같이(가짜우리A + 가짜행거외주, 같이 든 주문 — 출고에 센다)
- 협력사 — 가짜협력사(가짜부산지사, 생산) → '만들 것'에 그대로 + '협력사 시공' 배지(답 "협력사 것만 만듭니다")
- 외주 — 가짜외주(생산 · 시작 전) · 가짜외주실측(실측 단계) · 가짜외주도면(도면 단계) → 행 밖 · 그날 장 '시공만' 묶음 알림 줄(§12-10 · §12-12)
  가짜외주시작(생산 · 지금 회차 있음) → '만들 것'에 남고 '외주 시공' 배지(§12-10 "시작 전에만 빼기")
- 지방 — 가짜지방시공(상차 D1 · 시공 D3 → D3 '시공만' 알림 줄 + '지방 상차' 배지) · 가짜지방같은날(상차 = 시공 D3 → '상차 1 · 별도 1')

그날 생산 장: 행 6(우리 셋 · 협력사 · 외주시작 · 지방같은날) + 알림 줄 4(지방시공 · 외주 · 외주실측 · 외주도면)
  → 장 머리 '출고 3 · 상차 1 · 별도 7', 띠 '5 / 6'(만들 것 5 = 생산 단계 행) + '상차 1 별도 7'.
같은 날 출고 화면 = '3 · 별도 7'(같은 판정 separate_install.judge — §9.1 "같은 까닭"). 별도 상자를 비우면(대조군) 지방 상차만 별도.
깔때기 밖 곳(§9.3): 취소 묶음 · 묘비(시작 전 외주만 뺌) · 현장 알람 둘('오늘 출고 안 끝남' · '시공일 당겨짐' — 시작 전 외주만 안 울림) ·
도면 마감 자동 알림(답 §12-11 "보내지 않기"). 쿼리: 첫 화면 판정 0(설정은 요청 캐시), 워커는 설정 읽기 1까지.
"""
from __future__ import annotations

import datetime
import itertools
import re

from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.production import floor_alarm_timed
from foms.services.production.separate_rows import is_outsource_order, stored_sep_map
from models import Order, OrderScheduleDate, ProductionRun, SystemSetting, User
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 — autouse fixture
from tests.support.production_open_home import HOME

SHIP = "/erp/shipment"
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
_seq = itertools.count(1)
SETTINGS = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 20, "off_dates": []},
                             {"name": "가짜우리B", "capacity": 20, "off_dates": []}],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"}],
}
KB = '<span class="fph-kb" data-sep-kind="{}">{}</span>'


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _settings(value: dict | None = None) -> None:
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=value or SETTINGS, version=1))
    db_session.commit()


def _order(customer: str, *, workers: list[str], stage: str = "PRODUCTION", cons: str | None = None, run: bool = False,
           regional: bool = False, loading: str | None = None, product: str = "가짜장") -> int:
    """가짜 주문 — 시공일 기본 D3, 일정 표 줄도 같이(출고 화면은 일정 표로 센다)."""
    cons = cons or _d(3)
    sd = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer, "phone": "010-0000-0000"}},
        "workflow": {"stage": stage},
        "items": [{"product_name": product, "spec_width": "2400", "quantity": 1}],
        "site": {"address_full": "가짜시 가짜구 별도로 4"},
        "schedule": {"construction": {"date": cons, "time": "오전"}},
        "shipment": {"construction_workers": workers},
    }
    order = Order(received_date=_d(), customer_name=customer, phone="010-0000-0000", address="가짜시 가짜구 별도로 4",
                  product=product, status=stage, manager_name="가짜영업", is_erp_order=True, structured_data=sd,
                  erp_stage_code=stage, erp_construction_date=cons, is_regional=regional, shipping_scheduled_date=loading)
    db_session.add(order)
    db_session.flush()
    have = {str(d) for (d,) in db_session.query(OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id, OrderScheduleDate.kind == "construction")}
    if cons not in have:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=cons, source="beta_schedule"))
    if run:
        db_session.add(ProductionRun(order_id=order.id, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return order.id


def _seed() -> dict[str, int]:
    _settings()
    return {
        "our1": _order("가짜우리하나", workers=["가짜우리A"]),
        "our2": _order("가짜우리둘", workers=["가짜우리B"], stage="CONSTRUCTION"),
        "mixed": _order("가짜같이", workers=["가짜우리A", "가짜행거외주"]),
        "partner": _order("가짜협력사", workers=["가짜부산지사"]),
        "out": _order("가짜외주", workers=["가짜행거외주"], product="시스템행거"),
        "out_run": _order("가짜외주시작", workers=["가짜행거외주"], run=True),
        "out_pre": _order("가짜외주실측", workers=["가짜행거외주"], stage="MEASURE"),
        "out_draw": _order("가짜외주도면", workers=["가짜행거외주"], stage="DRAWING"),
        "load_only": _order("가짜지방시공", workers=[], regional=True, loading=_d(1)),
        "load_same": _order("가짜지방같은날", workers=[], regional=True, loading=_d(3)),
    }


def _login(client) -> User:
    n = next(_seq)
    user = User(username=f"prodsep_{n}", password=generate_password_hash("x"), role="ADMIN", team="CS",
                name=f"가짜관리{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?) · (?:만들 것|To make)', pane, re.S).group(1)


def _strip_n(html: str, key: str) -> str:
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>\s*</a>', cell, re.S).group(1)


def _plain(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text)


def _notice(pane: str, oid: int) -> str:
    return re.search(rf'<span class="fph-wi has-ship is-notice" data-foms-home-notice="{oid}"[^>]*>.*?</span>(?=\s*<span class="fph-wi|\s*</div>)',
                     pane, re.S).group(0)


def _ship_numbers(client, day: str) -> tuple[int, int, int]:
    """출고 화면 PC 날짜 줄 (출고, AS, 별도)."""
    html = client.get(f"{SHIP}?date={day}").get_data(as_text=True)
    cell = html[html.index(f'<a id="date-{day}"'):]
    cell = cell[:cell.index("</a>")]
    count = int(re.search(r'erp-scheduler-count">(\d+)<', cell).group(1))
    as_n = int(m.group(1)) if (m := re.search(r'erp-scheduler-count-as">AS (\d+)<', cell)) else 0
    sep = int(m.group(1)) if (m := re.search(r'erp-scheduler-count-separate">별도 (\d+)<', cell)) else 0
    return count, as_n, sep


# ── 숫자: 장 머리 · 띠 · 출고 화면과 같은 숫자 ─────────────────────────────────────────

def test_head_and_strip_numbers_match_the_shipment_screen(app, client) -> None:
    _seed()
    _login(client)
    pane = _pane(client, _d(3))
    head = _head(pane)
    assert head == '출고 3 · 상차 1 · <span class="fph-sep-n">별도 7</span>'  # '별도 7'만 청록 조각
    assert '<h3 class="fph-pane__g is-notice">시공만 4</h3>' in pane  # 묶음 머리 '시공만 n' 그대로 — 지방 1 + 외주 3(답 §12-12)
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _d(3)) == ('<b>5</b><small> / 6</small><small class="fph-sd__ld">상차&nbsp;1 '
                                    '<span class="is-sep">별도&nbsp;7</span></small>')
    # 같은 날 출고 화면 '출고' · '별도'와 같다(§9.1 — 같은 판정 한 곳)
    ship, _as, sep = _ship_numbers(client, _d(3))
    nums = dict(re.findall(r"(출고|별도) (\d+)", _plain(head)))
    assert (ship, sep) == (int(nums["출고"]), int(nums["별도"])) == (3, 7)


def test_empty_separate_box_control_only_regional_loading_is_separate(app, client) -> None:
    """대조군: 별도 상자를 비우면 외주 · 협력사 이름은 우리 이름 — 행으로 돌아오고 지방 상차만 별도(두 화면 같은 숫자)."""
    ids = _seed()
    setting = db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).one()
    setting.setting_value = {**SETTINGS, "separate_installers": []}
    db_session.commit()
    _login(client)
    pane = _pane(client, _d(3))
    assert _head(pane) == '출고 8 · 상차 1 · <span class="fph-sep-n">별도 2</span>'  # 지방시공 알림 줄 + 지방같은날
    assert f'data-foms-home-dayrow="{ids["out"]}"' in pane and "fph-kb\" data-sep-kind=\"outsource" not in pane
    ship, _as, sep = _ship_numbers(client, _d(3))
    assert (ship, sep) == (8, 2)


def test_plain_day_head_is_unchanged(app, client) -> None:
    """대조군: 별도가 없는 날은 지금 모양 그대로 — '출고 N건', 띠 숫자 아래 글 없음, 배지 없음."""
    _settings()
    _order("가짜보통", workers=["가짜우리A"], cons=_d(2))
    _login(client)
    pane = _pane(client, _d(2))
    assert _head(pane) == "출고 1건" and "fph-kb" not in pane and "fph-sep-n" not in pane
    assert _strip_n(client.get(HOME).get_data(as_text=True), _d(2)) == "<b>1</b><small> / 1</small>"


# ── 줄: 협력사 · 외주(시작함) 배지 · 외주 알림 줄은 누를 수 없음 ───────────────────────────

def test_partner_and_started_outsource_rows_stay_in_make_with_badges(app, client) -> None:
    ids = _seed()
    _login(client)
    pane = _pane(client, _d(3))
    make = pane.split("만들 것 5</h3>", 1)[1].split("<h3", 1)[0]
    rows = re.findall(r'data-foms-home-dayrow="(\d+)"', make)
    assert {int(i) for i in rows} == {ids["our1"], ids["mixed"], ids["partner"], ids["out_run"]}
    load = pane.split("지방 상차 <small>1건</small></h3>", 1)[1].split("<h3", 1)[0]  # 상차 줄은 '지방 상차' 작은 머리 아래(12-08)
    assert re.findall(r'data-foms-home-dayrow="(\d+)"', load) == [str(ids["load_same"])]
    make += load

    def row(oid: int) -> str:
        return make.split(f'data-foms-home-dayrow="{oid}"', 1)[1].split("</a>", 1)[0]

    assert KB.format("partner", "협력사 시공") in row(ids["partner"])  # 이름 옆 배지(답 "협력사 것만 만듭니다")
    assert KB.format("outsource", "외주 시공") in row(ids["out_run"])  # 시작했으면 '만들 것'에 남고 배지만(§12-10)
    assert KB.format("load", "지방 상차") in row(ids["load_same"])  # 상차일 = 시공일 — 상차 1 · 별도 1(답 §12-1)
    assert "fph-kb" not in row(ids["our1"]) and "fph-kb" not in row(ids["mixed"])  # 우리 · 같이 든 주문은 지금 그대로
    assert f'/sheet/{ids["out_run"]}"' in pane  # 시작한 외주 주문은 작업 시트로 갈 수 있다


def test_outsource_notice_lines_are_not_links_and_show_outsource_name(app, client) -> None:
    ids = _seed()
    _login(client)
    pane = _pane(client, _d(3))
    for key in ("out", "out_pre", "out_draw"):
        oid = ids[key]
        line = _notice(pane, oid)
        assert "data-foms-home-out" in line and "href" not in line and "<a" not in line  # 누를 수 없음
        assert KB.format("outsource", "외주 시공") in line and '<b class="fph-wi__out">가짜행거외주</b>' in line
        assert f'data-foms-home-dayrow="{oid}"' not in pane and f'/sheet/{oid}"' not in pane  # 행 · 기다림 · 실측 전 줄 밖
        assert f'data-foms-home-pre="{oid}"' not in pane
    local = _notice(pane, ids["load_only"])
    assert KB.format("load", "지방 상차") in local and "data-foms-home-out" not in local and "<i>상차</i>" in local
    assert "시스템행거" in _notice(pane, ids["out"])  # 누구 것인지(품목)는 그대로 보인다


def test_pc_rows_and_notice_lines_use_the_same_badges(app, client) -> None:
    ids = _seed()
    _login(client)
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    pane = _pane(client, _d(3))
    assert '<small>출고 3 · 상차 1 · <span class="fph-sep-n">별도 7</span> · 만들 것 5' in pane
    out = pane.split(f'data-foms-home-notice="{ids["out"]}"', 1)[1].split("</div>", 1)[0]
    assert '<span class="fpc-st fpc-st--out"><b>가짜행거외주</b></span>' in out and "href" not in out
    assert KB.format("outsource", "외주 시공") in out
    partner = pane.split(f'data-foms-home-dayrow="{ids["partner"]}"', 1)[1].split('class="fpc-r', 1)[0]
    assert KB.format("partner", "협력사 시공") in partner


def test_outsource_rows_leave_every_tab_and_total(app, client) -> None:
    """깔때기(build_production_home)에서 빠지면 탭 숫자 · 찾기 · '전체 N건'에서도 빠진다(§9.3) — 시작한 외주 주문은 남는다."""
    ids = _seed()
    _login(client)
    html = client.get(HOME + "?tab=all").get_data(as_text=True)
    assert 'data-foms-home-tab="all"' in html and f'/sheet/{ids["our1"]}"' in html  # 대조군 — 찾기 탭이 그려졌고 우리 주문은 있다
    for key in ("out", "out_draw"):
        assert f'/sheet/{ids[key]}"' not in html
    assert f'/sheet/{ids["out_run"]}"' in html and f'/sheet/{ids["partner"]}"' in html
    for k, v in PC.items():  # '전체 N건'은 PC 머리에만 있다(태블릿은 공장 표만 — 사장님 2026-11-26)
        client.set_cookie(k, v, domain="localhost")
    pc = client.get(HOME).get_data(as_text=True)
    assert re.search(r"전체 (\d+)건</span>", pc).group(1) == "7"  # 생산 · 시공 · 도면 단계 9건 − 시작 전 외주 2건(실측 단계는 원래 밖)


# ── 깔때기 밖 곳: 취소 묶음 · 현장 알람 · 도면 마감 알림 ─────────────────────────────────────

def test_cancelled_outsource_order_leaves_cancel_group_only_if_not_started(app, client) -> None:
    _settings()
    gone = _order("가짜외주취소", workers=["가짜행거외주"])
    made = _order("가짜외주취소시작", workers=["가짜행거외주"], run=True)
    plain = _order("가짜우리취소", workers=["가짜우리A"])
    stamp = (now_utc_naive() - datetime.timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    for oid in (gone, made, plain):
        order = db_session.get(Order, oid)
        order.original_status, order.status, order.deleted_at = "PRODUCTION", "DELETED", stamp
    db_session.commit()
    _login(client)
    pane = _pane(client, _d(3))
    assert f'data-foms-home-cancel="{gone}"' not in pane  # 안 만든 주문 — "만들던 것은 멈춰 주세요"가 안 뜬다
    assert f'data-foms-home-cancel="{made}"' in pane and f'data-foms-home-cancel="{plain}"' in pane


def test_due_today_floor_alarm_skips_unstarted_outsource(app) -> None:
    """현장 알람 '오늘 나가는 주문이 아직 안 끝났어요' — 시작 전 외주 시공 주문은 안 센다(늘 울린다). 시작한 주문 · 협력사는 센다."""
    _settings()
    today = get_today_kst()
    _order("가짜외주오늘", workers=["가짜행거외주"], cons=today.isoformat())
    _order("가짜외주오늘시작", workers=["가짜행거외주"], cons=today.isoformat(), run=True)
    _order("가짜협력사오늘", workers=["가짜부산지사"], cons=today.isoformat())
    _order("가짜우리오늘", workers=["가짜우리A"], cons=today.isoformat(), run=True)
    names = sorted(n for group in floor_alarm_timed.due_by_factory(db_session, today).values() for n in group)
    assert names == ["가짜외주오늘시작", "가짜우리오늘", "가짜협력사오늘"]


def test_due_today_floor_alarm_reads_settings_only_for_unstarted_named_orders(app) -> None:
    """워커 쿼리: 시작한 주문뿐이면 지금처럼 1, 시작 전 주문에 시공자 이름이 있으면 출고 설정 읽기 1 더(쓰기 없음)."""
    _settings()
    today = get_today_kst()
    _order("가짜시작만", workers=["가짜우리A"], cons=today.isoformat(), run=True)
    seen: list[str] = []

    def _before(conn, cursor, statement, params, context, executemany):
        seen.append(statement.lstrip().upper()[:6])

    event.listen(engine, "before_cursor_execute", _before)
    try:
        floor_alarm_timed.due_by_factory(db_session, today)
        first = list(seen)
        _order("가짜외주시작전", workers=["가짜행거외주"], cons=today.isoformat())
        seen.clear()
        floor_alarm_timed.due_by_factory(db_session, today)
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    assert first == ["SELECT"] and seen == ["SELECT", "SELECT"]


def test_date_changed_floor_alarm_skips_unstarted_outsource(app, monkeypatch) -> None:
    """현장 알람 '시공일이 당겨졌어요' — 시작 전 외주 시공 주문은 생산 탭에 없으니 안 울린다. 시작한 외주 주문은 그대로 울린다(§12-10)."""
    from foms.services.notifications import production_change
    from tests.support.production_floor_alarm_seed import alarm_order, alarms, capture, switch_on
    from tests.support.production_part_claim_seed import make_user

    switch_on(monkeypatch)
    capture(monkeypatch)
    _settings()
    lead, admin = make_user("가짜반장", lead=True), make_user("가짜관리", team="CS", role="ADMIN")
    hanger = {"shipment": {"construction_workers": ["가짜행거외주"]}}
    unstarted = alarm_order(1, customer="가짜외주당김", run=False, extra=hanger)
    started = alarm_order(1, customer="가짜외주시작당김", extra=hanger)
    plain = alarm_order(1, customer="가짜우리당김", run=False)
    for seed in (unstarted, started, plain):
        production_change.apply_production_change_alert(db_session, db_session.get(Order, seed.id), "construction_date",
                                                        "12/2 → 11/30", actor_user_id=admin.id, actor_name=admin.name)
        db_session.commit()
        production_change.finalize_production_change_alert(db_session, [], created_new=False)
    assert alarms(lead.id, order_id=unstarted.id) == []
    assert len(alarms(lead.id, order_id=started.id)) == 1 and len(alarms(lead.id, order_id=plain.id)) == 1


def test_drawing_deadline_alert_is_not_sent_for_outsource_orders(app) -> None:
    """§12-11 "보내지 않기" — 보낼 차례인 알림에서 외주 시공 주문만 뺀다(우리 · 협력사 주문은 그대로)."""
    from foms.services.notifications import drawing_deadline_plan as plan

    _settings()
    out = _order("가짜외주도면알림", workers=["가짜행거외주"], stage="DRAWING", cons=_d(5))
    partner = _order("가짜협력사도면알림", workers=["가짜부산지사"], stage="DRAWING", cons=_d(5))
    ours = _order("가짜우리도면알림", workers=[], stage="DRAWING", cons=_d(5))
    dues = [plan.DueAlert(order_id=oid, key=f"{oid}:k", kind="am", day=get_today_kst(), deadline=get_today_kst(),
                          sd=db_session.get(Order, oid).structured_data, customer="가짜", product="가짜장", sales_label="",
                          partner=False, today=get_today_kst(), word="시공")
            for oid in (out, partner, ours)]
    assert [d.order_id for d in plan.drop_outsource(db_session, dues)] == [partner, ours]
    assert plan.drop_outsource(db_session, dues[2:]) == dues[2:]  # 시공자 이름이 없으면 설정도 안 읽는다(그대로)


def test_regional_loading_order_with_outsource_names_is_still_made(app) -> None:
    """지방 상차일에 놓인 주문은 공장에서 만들어 싣는다 — 이름이 외주여도 외주 시공 주문이 아니다(자동 판정이 이름보다 앞선다, 답 §12-2)."""
    _settings()
    oid = _order("가짜지방외주", workers=["가짜행거외주"], regional=True, loading=_d(1))
    order = db_session.get(Order, oid)
    sep_map = stored_sep_map(db_session)
    assert sep_map == {"가짜부산지사": "partner", "가짜행거외주": "outsource"}
    assert is_outsource_order(order, sep_map) is False
    order.is_regional = False
    assert is_outsource_order(order, sep_map) is True  # 대조군: 지방이 아니면 외주 시공 주문


def test_home_query_count_does_not_grow_with_separate_orders(app, client) -> None:
    """판정 쿼리 0 — 별도 시공 주문(외주 · 협력사 · 지방)을 더해도 첫 화면 쿼리 수 그대로(설정은 요청 캐시)."""
    _settings()
    _order("가짜쿼리우리", workers=["가짜우리A"])
    _login(client)
    assert client.get(HOME).status_code == 200  # 처음 한 번뿐인 쿼리 빼기
    counted = {"n": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        counted["n"] += 1

    def _count() -> int:
        counted["n"] = 0
        event.listen(engine, "before_cursor_execute", _before)
        try:
            assert client.get(HOME + f"?day={_d(3)}").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", _before)
        return counted["n"]

    before = _count()
    for i in range(3):
        _order(f"가짜쿼리외주{i}", workers=["가짜행거외주"])
        _order(f"가짜쿼리협력{i}", workers=["가짜부산지사"])
    _order("가짜쿼리지방", workers=[], regional=True, loading=_d(1))
    assert _count() == before
