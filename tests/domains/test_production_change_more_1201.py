"""날짜 줄 [그 외 n건] 펼치기(사장님 2026-12-01 "누르면 바뀐 것이 펼쳐지게" — 물음 글: ""그 외 1건"을 누르면 그 자리에서 나머지 바뀐
것이 한 줄씩 펼쳐집니다.").

* 줄을 그릴 때 이미 읽은 알림 목록(행 ``home_alerts``)에서 나머지 글을 숨긴 채 싣는다 — 새 요청 없음 · 쿼리 수는 주문 · 바뀐 것 수와
  상관없다(foms/services/production/change_more.py). 글은 맨 앞 글과 같은 꼴 = '바뀐 것' 탭 줄의 이름 · 바뀐 날 · 메모 낱말.
* [그 외 n건] = ``<button aria-expanded>`` — 누르면 그 줄 안에서 펼침 · 다시 누르면 접힘. 태블릿 · 폰 줄(작업 시트 링크)은 이동을 막는다
  (foms-production-home.js 화면 위임 — 날 단추로 새로 받은 날 장도 같다). 펼쳐 봐도 확인 처리 아님(요청 0 · '바뀐 것' 숫자 그대로).
* 대조군: 바뀐 것 하나인 주문은 단추 · 숨은 줄 없이 지금 글 그대로. 찾기 탭(태블릿) 줄은 지금 한 줄 글 그대로.

되돌리면 실패: 숨은 줄이 없음 · 단추가 아니라 글 · 눌러도 안 펼쳐짐 · 누르면 작업 시트로 감 · 받은 날 장에서 안 됨 · 바뀐 것이 많을수록
쿼리가 늚. 이름 · 번호는 모두 지어낸 값이다.
"""
from __future__ import annotations

import copy
import datetime
import json
import re
import shutil
import subprocess
from pathlib import Path

from sqlalchemy import event

from db import db_session, engine
from foms.areas.production_base.service import production_change_alerts as new_alerts
from foms.areas.production_base.service import production_home_read_model as new_home
from foms.services import production_change_alerts as old_alerts
from foms.services import production_home_read_model as old_home
from foms.services.datetime_kst import get_today_kst, now_utc_naive
from foms.services.production.change_more import alert_text, change_head, change_line, change_more
from models import Order, OrderEvent, ProductionRun
from tests.support.production_home_step_panel_seed import get_html, login, set_cookies
from tests.support.production_open_home import HOME
from tests.support.production_orders import lead, plain_order, user_of

ROOT = Path(__file__).resolve().parents[2]
TABLET = {"foms_ptr": "coarse", "foms_vw": "wide", "foms_scr": "1280"}
PHONE = {"foms_ptr": "coarse", "foms_vw": "narrow", "foms_scr": "844"}
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
BTN = '<button type="button" class="fph-more" data-foms-home-more aria-expanded="false">그 외 {n}건</button>'
THREE_HEAD = "도면 재전달 문짝"
THREE_MORE = ["도면 수정 요청 거실장만", "시공일 변경 12/4 → 12/2"]
ONE = "시공일 변경 12/4 → 12/2"


def _day(off: int) -> str:
    return (get_today_kst() + datetime.timedelta(days=off)).isoformat()


def _order(name: str, off: int, *, transfer: tuple[str, int] | None = None, revision: tuple[str, int] | None = None,
           dates: tuple[tuple[str, str, int], ...] = ()) -> int:
    """생산 중(회차 있음) 주문 + 생산 들어온 뒤 바뀐 것. transfer · revision = (메모, 몇 분 전), dates = (옛 날, 새 날, 몇 분 전)."""
    now = now_utc_naive()

    def at(minutes: int) -> str:
        return (now - datetime.timedelta(minutes=minutes)).strftime("%Y-%m-%d %H:%M:%S")

    hist = []
    if transfer:
        hist.append({"action": "TRANSFER", "note": transfer[0], "files": [], "files_count": 0, "by_user_id": None,
                     "by_user_name": "가도면", "transferred_at": at(transfer[1])})
    if revision:
        hist.append({"action": "REQUEST_REVISION", "note": revision[0], "files": [], "by_user_id": None,
                     "by_user_name": "나영업", "at": at(revision[1])})
    day = _day(off)
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": name, "phone": "010-0000-0000"}},
          "site": {"address_full": "가짜시"}, "schedule": {"construction": {"date": day}},
          "items": [{"product_name": "거실장", "spec_width": "3100"}], "drawing_transfer_history": hist}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="거실장", manager_name="관리", status="PRODUCTION", is_erp_order=True, structured_data=sd,
                  erp_stage_code="PRODUCTION", erp_construction_date=day, erp_stage_updated_at=now - datetime.timedelta(days=20))
    db_session.add(order)
    db_session.commit()
    oid = order.id
    db_session.query(OrderEvent).filter(OrderEvent.order_id == oid,
                                        OrderEvent.event_type == "CONSTRUCTION_DATE_CHANGED").delete()  # 저장 훅 기록은 빼고 아래 것만
    db_session.add(OrderEvent(order_id=oid, event_type="CUSTOMER_CONFIRMED", payload={"from": "CONFIRM", "to": "PRODUCTION"},
                              created_at=now - datetime.timedelta(days=15)))  # 생산 진입(D22 바닥선) — 이 뒤 변경만 센다
    db_session.add(ProductionRun(order_id=oid, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    for frm, to, minutes in dates:
        db_session.add(OrderEvent(order_id=oid, event_type="CONSTRUCTION_DATE_CHANGED", payload={"from": frm, "to": to},
                                  created_at=now - datetime.timedelta(minutes=minutes)))
    db_session.commit()
    return oid


def _three(name: str = "셋바뀜", off: int = 2) -> int:
    return _order(name, off, transfer=("문짝", 3), revision=("거실장만", 20), dates=(("2026-12-04", "2026-12-02", 30),))


def _one(name: str = "하나바뀜", off: int = 2) -> int:
    return _order(name, off, dates=(("2026-12-04", "2026-12-02", 30),))


def _row(html: str, oid: int) -> str:
    """``data-foms-home-dayrow="<id>"`` 줄 하나(다음 줄 · 묶음 머리 · 장 끝까지)."""
    part = html.split(f'data-foms-home-dayrow="{oid}"', 1)[1]
    return re.split(r"data-foms-home-dayrow=|<h3 |</section>", part, maxsplit=1)[0]


# --------------------------------------------------------------------------- #
# 글 — 맨 앞 글과 같은 꼴(순수)
# --------------------------------------------------------------------------- #
def test_나머지_글은_맨_앞_글과_같은_꼴이고_한_줄_글은_그대로() -> None:
    alerts = [{"kind": "drawing", "label": "도면 재전달", "detail": "문짝"},
              {"kind": "drawing", "label": "도면 수정 요청", "detail": "거실장만"},
              {"kind": "construction_date", "label": "시공일 변경", "detail": "x", "from_md": "", "to_md": "12/2"}]
    assert [alert_text(a) for a in alerts] == ["도면 재전달 문짝", "도면 수정 요청 거실장만", "시공일 변경 미정 → 12/2"]
    assert change_head(alerts) == "도면 재전달 문짝" and change_more(alerts) == ["도면 수정 요청 거실장만", "시공일 변경 미정 → 12/2"]
    assert change_line(alerts) == "도면 재전달 문짝 · 그 외 2건"  # 찾기 · '내 공정' 줄 글 그대로
    assert change_line(alerts, by="가도면 · 3분 전") == "도면 재전달 문짝 · 가도면 · 3분 전 · 그 외 2건"
    assert change_more(alerts[:1]) == [] and change_line(alerts[:1]) == "도면 재전달 문짝"  # 대조군: 하나면 숨은 줄 없음
    assert change_head([]) == "" and change_line([]) == "" and change_more([]) == []


# --------------------------------------------------------------------------- #
# 서버가 그린 줄 — 태블릿 · 폰 · PC
# --------------------------------------------------------------------------- #
def test_바뀐_것_셋이면_줄에_나머지_둘이_숨은_채_실리고_하나면_단추가_없다(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    three, one = _three(), _one()
    login(client, "가반장")
    hidden = "".join(f"<em>{t}</em>" for t in THREE_MORE)
    for label, cookies in (("태블릿", TABLET), ("휴대폰", PHONE)):
        set_cookies(client, cookies)
        html = get_html(client, f"{HOME}?day={_day(2)}")
        row = _row(html, three)
        assert f"<em>{THREE_HEAD} · {BTN.format(n=2)}</em> · 거실장" in row, label
        assert f'<span class="fph-dr__more" data-foms-home-more-list hidden>{hidden}</span>' in row, label
        ctl = _row(html, one)
        assert f"<em>{ONE}</em> · 거실장" in ctl and "data-foms-home-more" not in ctl, label  # 대조군: 지금 글 그대로
        assert "style=" not in row
    set_cookies(client, PC)
    html = get_html(client, f"{HOME}?day={_day(2)}")
    pc_hidden = "".join(f'<span class="fpc-cl">{t}</span>' for t in THREE_MORE)
    assert (f'<span class="fpc-cl">{THREE_HEAD} · {BTN.format(n=2)}</span>'
            f'<span class="fpc-more" data-foms-home-more-list hidden>{pc_hidden}</span>') in _row(html, three)
    ctl = _row(html, one)
    assert f'<span class="fpc-cl">{ONE}</span>' in ctl and "data-foms-home-more" not in ctl
    # 같은 낱말 — '바뀐 것' 탭 줄(이름 · 바뀐 날 · 메모). 숫자 · [확인했어요]는 그대로
    set_cookies(client, TABLET)
    changes = get_html(client, f"{HOME}?tab=changes")
    card = changes.split(f'data-foms-home-inbox="{three}"', 1)[1].split('data-foms-home-inbox="', 1)[0]
    assert "<b>도면 재전달</b>" in card and "<b>도면 수정 요청</b>" in card and "거실장만" in card and "문짝" in card
    assert '<b>시공일 변경</b> <span class="fph-al__d">12/4 → <strong>12/2</strong></span>' in card
    assert '<h2 class="fph-inbox__h">바뀐 것 <b>2</b></h2>' in changes and changes.count('data-kanban-action="change-ack"') == 2
    # 찾기 탭(태블릿) 줄은 지금 한 줄 글 그대로(누가 · 언제 + 그 외 n건)
    found = get_html(client, f"{HOME}?tab=all")
    assert f'<span class="foms-prod-home__chg">{THREE_HEAD} · 가도면 · 3분 전 · 그 외 2건</span>' in found
    assert "data-foms-home-more" not in found
    # PC 찾기 줄은 날짜 줄과 같은 매크로(_who) — 앞 글에 누가 · 언제가 붙은 채 같은 단추
    set_cookies(client, PC)
    pc_found = get_html(client, f"{HOME}?tab=all")
    assert f'<span class="fpc-cl">{THREE_HEAD} · 가도면 · 3분 전 · {BTN.format(n=2)}</span>' in pc_found


# --------------------------------------------------------------------------- #
# 누름(Node, 진짜 첫 화면 위) — 펼침 · 접힘 · 이동 막음 · 요청 0 · 받은 날 장
# --------------------------------------------------------------------------- #
def _node(page: Path, want: dict) -> str:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(ROOT / "tests/support/production_change_more_node_checks.js"), str(page),
                           json.dumps(want, ensure_ascii=False)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0 and proc.stdout.strip().endswith("OK"), proc.stdout + proc.stderr
    return proc.stdout


def test_누르면_그_줄_안에서_펼치고_다시_누르면_접힌다_받은_날_장도_Node(client, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    three, one = _three(), _one()
    two = _order("둘바뀜", 3, transfer=("옆판", 5), dates=(("2026-12-09", "2026-12-05", 40),))
    login(client, "가반장")
    set_cookies(client, TABLET)
    page = tmp_path / "tablet.html"
    page.write_text(get_html(client, f"{HOME}?day={_day(2)}"), encoding="utf-8")
    resp = client.get(f"{HOME}?day={_day(3)}&view=day", headers={"X-Requested-With": "XMLHttpRequest"})
    assert resp.status_code == 200 and resp.headers.get("X-FOMS-HOME-DAY") == _day(3)
    pane = tmp_path / "pane.html"
    pane.write_text(resp.get_data(as_text=True), encoding="utf-8")
    out = _node(page, {"id": three, "lines": THREE_MORE, "more": "그 외 2건", "control": one,
                       "fetch": {"key": _day(3), "path": str(pane), "id": two, "lines": ["시공일 변경 12/9 → 12/5"], "more": "그 외 1건"}})
    assert '"fetched"' in out
    set_cookies(client, PC)  # PC 줄 — 이름 링크 밖 단추(같은 위임)
    pc = tmp_path / "pc.html"
    pc.write_text(get_html(client, f"{HOME}?day={_day(2)}"), encoding="utf-8")
    _node(pc, {"id": three, "lines": THREE_MORE, "more": "그 외 2건", "control": one})


# --------------------------------------------------------------------------- #
# 쿼리 — 펼칠 글은 이미 읽은 목록에서(주문 · 바뀐 것이 늘어도 같다)
# --------------------------------------------------------------------------- #
def _count(fn) -> int:
    box = {"n": 0}

    def _before(conn, cursor, statement, params, context, executemany):
        box["n"] += 1

    event.listen(engine, "before_cursor_execute", _before)
    try:
        fn()
    finally:
        event.remove(engine, "before_cursor_execute", _before)
    return box["n"]


def test_펼칠_글을_실어도_날짜_탭_쿼리는_주문_수와_상관없다(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _three("셋가")
    login(client, "가반장")
    url = f"{HOME}?day={_day(2)}"
    seen = {}
    for label, cookies in (("태블릿", TABLET), ("PC", PC)):
        set_cookies(client, cookies)
        get_html(client, url)  # warmup
        seen[label] = [_count(lambda: get_html(client, url))]
    for i in range(3):
        _three(f"셋{i}")
    for label, cookies in (("태블릿", TABLET), ("PC", PC)):
        set_cookies(client, cookies)
        html = get_html(client, url)
        assert html.count('data-foms-home-more aria-expanded="false">그 외 2건</button>') == 4, label
        seen[label].append(_count(lambda: get_html(client, url)))
    print("date-tab queries (1 order -> 4 orders):", seen)
    assert all(a == b for a, b in seen.values()), seen


# --------------------------------------------------------------------------- #
# 계약 — 같은 매크로 · 꼴 · 핀 · 래칫
# --------------------------------------------------------------------------- #
def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_같은_매크로_글_꼴_핀_래칫() -> None:
    date = _read("templates/production/partials/home_date_macros.html")
    pc = _read("templates/production/partials/home_pc_macros.html")
    assert "{{ r.change_head }}{{ fph_more_btn(r) }}" in date and "{{ r.change_head }}{{ fph_more_btn(r) }}" in pc
    assert "import fph_more_btn," in pc
    css = _read("static/css/contexts/production/home.css")
    assert ".fph-dr__more { font-size: calc(14px * var(--foms-fs, 1)); }" in css
    assert ".fph-dr__more em { font-style: normal; font-weight: 800; color: var(--fph-danger); }" in css  # 바뀐 글(.fph-dr__pr em)과 같은 꼴
    assert ".fph-dr__pr em { font-style: normal; font-weight: 800; color: var(--fph-danger); }" in css
    rule = css.split(".fph-more {", 1)[1].split("}", 1)[0]
    assert "font: inherit;" in rule and "background: none;" in rule and "border: 0;" in rule  # 상자 · 칩 없음
    assert "margin: 0; padding: 0;" in rule  # 단추 상자 = 글 크기(여백이 있으면 누를 때 두 줄 칸이 굴러 첫 줄 위가 잘렸다)
    assert '.fph-more::after { content: ""; position: absolute; inset: -8px -6px; }' in css  # 누름 칸만 넓힘(보이지 않음)
    js = _read("static/js/production/foms-production-home.js")
    assert "if (more) { e.preventDefault(); toggleMore(more); return; }" in js
    assert "list.hidden = !open;" in js and "fetch(" not in js.split("function toggleMore", 1)[1].split("// ── 클릭 위임", 1)[0]
    assert len(js.splitlines()) < 300
    assert "foms-production-home.js') }}" in _read("templates/production/partials/home_scripts.html")
    assert "home.css') }}" in _read("templates/production/partials/home_styles.html")
    read_model = _read("foms/services/production_home_read_model.py")
    assert len(read_model.splitlines()) < 500 and "attach_change_lines(row, alerts)" in read_model


# --------------------------------------------------------------------------- #
# 새 코드(production_base)의 답이 옛 코드와 같다. 첫 화면 줄 · 바뀐 것 · 취소한 주문을 통째로 견준다
# --------------------------------------------------------------------------- #
def _event(oid: int, kind: str, payload: dict, minutes: int, user_id: int | None = None) -> None:
    db_session.add(OrderEvent(order_id=oid, event_type=kind, payload=payload, created_by_user_id=user_id,
                              created_at=now_utc_naive() - datetime.timedelta(minutes=minutes)))
    db_session.commit()


def _seed_changes(me: int, other: int) -> None:
    """바뀐 것이 있는 주문들. 안 본 것, 내가 본 것, 다른 사람만 본 것, 본 뒤에 또 바뀐 것과 이벤트 종류마다 하나씩."""
    _three()
    _one()
    for name, who, minutes in (("내가본", me, 1), ("남이본", other, 1), ("본뒤에또", me, 10)):
        _event(_three(name, 3), "PRODUCTION_CHANGE_ACK", {}, minutes, who)
    many = _three("종류마다", 4)
    order = db_session.get(Order, many)
    sd = copy.deepcopy(order.structured_data)
    sd["items"].append({"product_name": "화장대", "uid": "fake-u2", "cancel": {"at": _day(-1), "reason": "가짜 까닭"}})
    sd["drawing_transfer_history"] += [
        {"action": "TRANSFER", "hotfix": True, "note": " 급함 ", "changed": {"numbers": [2]}, "by_user_id": me, "by_user_name": " 가도면 ",
         "transferred_at": (now_utc_naive() - datetime.timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")},
        {"action": "TRANSFER", "note": 3}, {"action": "OTHER", "at": f"{_day(-1)} 01:02:03"}, "글자"]
    order.structured_data = sd
    db_session.commit()
    _event(many, old_alerts.SHEET_FACTORY_CHANGE_EVENT, {"changes": [{"index": 1, "total": 2, "from": 1, "to": 2, "key": "k1"}],
                                                       "by_name": "가도면"}, 6, me)
    _event(many, old_alerts.SHEET_FACTORY_CHANGE_EVENT, {"changes": []}, 6)
    _event(many, old_alerts.ITEM_CANCEL_EVENT, {"cancels": [{"uid": "fake-u2", "reason": "가짜 까닭"}, {"uid": "모름"}]}, 7, me)
    for minutes, kind in enumerate(old_alerts.DRAWING_FIX_LINE_LABELS, start=8):
        _event(many, kind, {"numbers": [2], "keys": ["k2"], "note": "가짜 사유", "by_name": "가도면"}, minutes, me)


def _seed_stages() -> None:
    """바뀐 것이 없는 주문들. 단계 · 출고일 · 보류 · 수정 제작 · 지방 상차가 저마다 다르다."""
    hold = {"active": True, "reason": "가짜 까닭", "at": f"{_day(-3)}T01:00:00+00:00"}
    for extra in ({"production": {"hold": hold, "hold_history": [{}]}}, {"production": {"rework": {"active": True, "count": 2}}}):
        plain_order(2, day=1, extra=extra)
    for day in (0, 1, -3, -30, -31, "none"):
        plain_order(1, day=day, done=("cut",) if day == 1 else ())
    for stage in ("DRAWING", "CONFIRM", "CONSTRUCTION", "AS_RECEIVED"):
        for day in (5, -20, "none"):
            plain_order(0 if stage == "DRAWING" else 1, day=day, stage=stage)
    plain_order(2, day=6, started=False)
    regional = db_session.get(Order, plain_order(1, day=9).id)
    regional.is_regional, regional.shipping_scheduled_date = True, _day(7)
    db_session.commit()


def _seed_cancelled(me: int, other: int) -> None:
    for stage, who, same in (("PRODUCTION", None, True), ("CONFIRM", me, True), ("CONSTRUCTION", me, False), ("PRODUCTION", other, True)):
        order = db_session.get(Order, plain_order(1, day=2, stage=stage, cancelled=True).id)
        if who is not None:
            _event(order.id, "PRODUCTION_CHANGE_ACK", {"deleted_at": str(order.deleted_at) if same else "2026-01-01 00:00:00"}, 0, who)
    old = db_session.get(Order, plain_order(1, day=2, cancelled=True).id)
    old.deleted_at = f"{_day(-40)} 00:00:00"
    db_session.commit()


def _seed_home():
    me, other = lead(), lead()
    _seed_changes(me.id, other.id)
    _seed_stages()
    _seed_cancelled(me.id, other.id)
    return user_of(me)


def test_new_alerts_and_cancelled_orders_are_the_same(client) -> None:
    user = _seed_home()
    orders = db_session.query(Order).order_by(Order.id).all()
    assert new_alerts.PRODUCTION_CHANGE_EVENT_TYPES == old_alerts.PRODUCTION_CHANGE_EVENT_TYPES
    kinds, quiet = set(), 0
    with client.application.test_request_context("/"):
        for user_id in (user.id, None):
            before = old_alerts.collect_production_change_alerts(db_session, orders, user_id, with_ack_time=True)
            after = new_alerts.collect_production_change_alerts(db_session, orders, user_id, with_ack_time=True)
            assert repr(after) == repr(before)
            kinds |= {line["label"] for found in before.values() for line in found["alerts"]}
            quiet += sum(len(found["history"]) > len(found["alerts"]) for found in before.values())
        assert quiet and {"시공일 변경", "공장 바뀜", "품목 취소", "도면 재전달", "도면 바뀜(바로 반영)"} <= kinds
        assert set(old_alerts.DRAWING_FIX_LINE_LABELS.values()) <= kinds
        for who, count in ((user, 3), (None, 4)):
            before = old_alerts.collect_production_tombstones(db_session, who, False)
            assert len(before) == count
            assert new_alerts.collect_production_tombstones(db_session, who, False) == before
            assert new_alerts.collect_production_tombstones(db_session, who, False, "", []) == []


def test_new_home_rows_groups_and_inbox_are_the_same(client) -> None:
    user = _seed_home()
    today = get_today_kst()
    with client.application.test_request_context("/"):
        rows, stats = old_home.build_production_home(db_session, user)
        new_rows, new_stats = new_home.build_production_home(db_session, user)
        assert (repr(new_rows), new_stats) == (repr(rows), stats)
        assert {row["home_view"] for row in rows} == {"wait", "prod", "done"}
        assert any(row["home_done"] for row in rows) and any(row["hold_active"] for row in rows)
        for lang in ("ko", "en"):
            for past_hidden in (0, 4):
                for some in (rows, [], rows[:1]):
                    before = old_home.production_home_groups(copy.deepcopy(some), today, past_hidden=past_hidden, lang=lang)
                    after = new_home.production_home_groups(copy.deepcopy(some), today, past_hidden=past_hidden, lang=lang)
                    assert repr(after) == repr(before), (lang, past_hidden, len(some))
        gone = [*old_alerts.collect_production_tombstones(db_session, user, False), {}]
        inbox = old_home.production_home_inbox(rows, gone)
        assert new_home.production_home_inbox(rows, gone) == inbox and new_home.production_home_inbox(rows) == inbox[:-len(gone)]
        assert {item["kind"] for item in inbox} == {"change", "cancelled"}
