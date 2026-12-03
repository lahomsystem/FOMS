"""사장님 2026-11-29 밤 — 지방 주문 날 규칙: 생산은 상차일 장, 시공일 장에는 눌리지 않는 '시공만' 알림 줄.

"지방상차의 경우 상차 26일, 시공 30일 경우, 생산 26일에 띄우고, 생산 30일엔> 클릭 안되게(시공만 30일 임을 알려주고, 26일 상차
했음을 알려주게)" — 같은 날 낮 답 60("지난 상차일은 시공일 장")을 뒤집는다.

- 지방 주문(``is_regional`` + 상차 예정일)은 **상차일이 지났어도** 상차일 장(지난 7일 · 그 밖 묶음 — 지금 장 규칙 그대로)에 정상 줄.
- 그 주문의 다른 시공일 장(그날 장만)에는 '시공만' 묶음 아래 알림 줄(링크 · 공정 · 담당 · 늦음 없음, '상차 11/26 함').
- 건수: 출고 화면(``foms/web/shipment/dashboard.py`` — 일정 표 시공일)이 그 주문을 시공일에 센다 → 알림 줄은 '출고'에서 빼 따로
  '시공 N'(장 머리 '출고 1 · 시공 1' · 띠 숫자 아래 — 사장님 2026-12-01 "'시공' 이라고 별도 카운트 해(상차 와 같이)", 출고 + 시공 = 출고
  화면 건수. 그 전 11-29 판은 '출고 N건'에 셌다), 만들 것 · 띠 막대 · 도면 x/n · 카드에는 안 센다.
- 상차일 = 시공일이면 알림 줄 없음. 시공일이 여럿이면 날마다. 지방 아님(대조군)은 그대로.
- 2026-12-03 별도 시공 ④(설계서 2026-12-03-separate-install-count §9 — 사장님 답 "별도로 합치기"): '시공 N'은 '별도 N'(청록 조각)으로
  합쳐졌다. 알림 줄 이름 뒤에 '지방 상차' 배지(§9.2).
"""
from __future__ import annotations

import datetime
import re
from itertools import count

from sqlalchemy import event
from werkzeug.security import generate_password_hash

from db import db_session, engine
from foms.services.datetime_kst import get_today_kst
from foms.services.production import ship_dates as ship_dates_mod
from foms.services.production.floor_alarm_timed import due_by_factory
from foms.services.production.pc_view import attach_late_rows
from foms.services.production.ship_dates import build_only_days
from foms.services.production_home_days import production_home_days
from foms.services.production_home_read_model import build_production_home
from models import Order, User

HOME = "/erp/production/home"
PC = {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}
_seq = count(1)


def _login(client, *, part: str | None = None) -> User:
    user = User(username=f"regday_{next(_seq)}", password=generate_password_hash("x"), role="STAFF", team="PRODUCTION",
                name="생산가짜", is_active=True, production_part=part)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _day(off: int) -> datetime.date:
    return get_today_kst() + datetime.timedelta(days=off)


def _iso(off: int) -> str:
    return _day(off).isoformat()


def _md(off: int) -> str:
    return f"{_day(off).month}/{_day(off).day}"


def _order(name: str, build: str | None, *, stage: str = "PRODUCTION", regional: bool = False, loading: str | None = None,
           files: int = 1) -> int:
    sd = {"schedule": {"construction": {"date": build}} if build else {},
          "items": [{"product_name": "붙박이장", "spec_width": "1800"}],
          "workflow": {"stage": stage},
          "parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": "영업가짜"}},
          "drawing_current_files": [{"key": f"rd1129/{name}/{j}.png", "filename": f"{j}.png"} for j in range(files)]}
    order = Order(received_date=get_today_kst().isoformat(), customer_name=name, phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status=stage, manager_name="영업가짜", is_erp_order=True, erp_stage_code=stage,
                  erp_construction_date=(build.split(",")[0].strip() if build else None), is_regional=regional,
                  shipping_scheduled_date=loading, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _pane(client, key: str) -> str:
    html = client.get(HOME + f"?day={key}&view=day").get_data(as_text=True)
    return html.split(f'data-foms-home-daypane="{key}"')[1].split("data-foms-home-daypane=")[0]


SEP_HEAD = '<span class="fph-sep-n">별도 1</span>'  # 장 머리 '별도 1'(청록 — 옛 '시공 1', 별도 시공 ④)


def _head(pane: str) -> str:
    return re.search(r'<h2 class="fph-pane__h">.*?<small>(.*?)</small>', pane, re.S).group(1)


def _strip_n(html: str, key: str) -> str:
    cell = html.split(f'data-foms-home-daybtn="{key}"', 1)[1]
    return re.search(r'<span class="fph-sd__n">(.*?)</span>\s*</a>', cell, re.S).group(1)  # 안쪽 조각(<span>) 뒤까지


def _notice(pane: str, oid: int) -> str:
    return re.search(rf'<span class="fph-wi has-ship is-notice" data-foms-home-notice="{oid}">(.*?)</span></span>', pane,
                     re.S).group(1)


def _days(user, today=None):
    rows, stats = build_production_home(db_session, user)
    return {p["key"]: p for p in production_home_days(rows, get_today_kst(), past_hidden=stats["past_hidden"])["panes"]}


# --------------------------------------------------------------------------- #
# 날 고르기 — 술어 한 곳
# --------------------------------------------------------------------------- #
def test_시공만_하는_날은_상차일에_놓인_지방_주문의_다른_시공일() -> None:
    sd = {"schedule": {"construction": {"date": "2026-11-30, 2026-12-02"}}}
    assert build_only_days(sd, regional=True, loading_date="2026-11-26") == [datetime.date(2026, 11, 30),
                                                                           datetime.date(2026, 12, 2)]
    assert build_only_days(sd, regional=True, loading_date="2026-11-30") == [datetime.date(2026, 12, 2)]  # 같은 날은 뺀다
    assert build_only_days(sd, regional=True, loading_date="2026-12-01") == []  # 상차가 시공보다 뒤 = 시공일에 놓임
    assert build_only_days(sd, regional=False, loading_date="2026-11-26") == []  # 지방 아님
    assert build_only_days(sd, regional=True, loading_date=None) == []
    assert build_only_days({}, regional=True, loading_date="2026-11-26") == []  # 시공일 없음


# --------------------------------------------------------------------------- #
# 화면 — 지난 상차일(상차 D-3 · 시공 D+1, 생산 단계)
# --------------------------------------------------------------------------- #
def test_지난_상차일_생산_주문_상차일_장_정상_줄_시공일_장_알림_줄과_건수(client) -> None:
    user = _login(client)
    plain = _order("내일생산가짜", _iso(1))
    reg = _order("지방상차가짜", _iso(1), regional=True, loading=_iso(-3))
    recent = _pane(client, "recent")
    row = recent.split(f'data-foms-home-dayrow="{reg}"', 1)[1].split("</a>", 1)[0]  # 상차일 장 = 지난 7일, 정상 줄(링크)
    assert f'/sheet/{reg}"' in recent and "fph-dr__steps" in row
    assert f'<i>상차</i><b>{_md(-3)}</b><small>3일 지남</small>' in row
    assert '<small class="is-late">늦음' in row  # 상차일이 지났는데 아직 생산 = 늦음(빨강) 그대로
    pane = _pane(client, _iso(1))
    assert f'data-foms-home-dayrow="{reg}"' not in pane and f'/sheet/{reg}"' not in pane  # 시공일 장에 일거리 줄 · 링크 없음
    assert '<h3 class="fph-pane__g is-notice">시공만 1</h3>' in pane
    line = _notice(pane, reg)
    assert '<b class="fph-wi__nm">지방상차가짜</b>' in line and f"<small>#{reg} · 붙박이장</small>" in line
    assert '<b class="fph-wi__nm">지방상차가짜</b><span class="fph-kb" data-sep-kind="load">지방 상차</span><small>' in line  # 12-03 배지
    # 상차일은 지났지만 아직 만드는 중 = '지남'(사장님 2026-11-29 답 "만드는 중이면 '지남'" — 상차일 장 '늦음 … 3일 지남'과 같은 말)
    assert f'<span class="fph-due"><i>상차</i><b>{_md(-3)}</b><small>지남</small>' in line and "<small>함</small>" not in line
    assert "href" not in line and "fph-dr__st" not in line and "늦음" not in line and "영업" not in line
    assert _head(pane).startswith(f"출고 1 · {SEP_HEAD} · 만들 것 1")  # 출고 + 별도 = 출고 화면 건수(12-01 '시공' → 12-03 '별도') — 만들 것은 일거리만
    html = client.get(HOME).get_data(as_text=True)
    assert _strip_n(html, _iso(1)) == '<b>1</b><small> / 1</small><small class="fph-sd__ld"><span class="is-sep">별도&nbsp;1</span></small>'
    by = _days(user)
    assert by[_iso(1)]["segs"] == [{"k": "w", "x": 0.0, "w": 100.0}]  # 막대 = 내일생산가짜 한 줄(알림 줄은 안 든다)
    assert [r["id"] for r in by[_iso(1)]["make_rows"]] == [plain] and by[_iso(1)]["arrival"]["strip"] == "도면 1/1 다 내려옴"
    assert [r["id"] for r in by["recent"]["make_rows"]] == [reg]


def test_알림_줄은_출고가_아니라_시공으로_센다(client) -> None:
    """11-29 판 스위치(``NOTICE_IN_TOTAL`` — 알림 줄을 '출고'에 셀지)는 12-01 사장님 답("뒤 숫자에서 빼고 '시공 1' 따로")으로 뺐다.
    12-03 '시공 1'은 '별도 1'로 합쳐졌다(별도 시공 ④ — 답 "별도로 합치기")."""
    user = _login(client)
    _order("내일생산가짜", _iso(1))
    reg = _order("지방상차가짜", _iso(1), regional=True, loading=_iso(-3))
    by = _days(user)
    day = by[_iso(1)]
    assert (day["ship"], day["sep"], day["make"], day["total"]) == (1, 1, 1, 2)
    assert [r["id"] for r in day["notice_rows"]] == [reg] and day["tags"] == [{"w": "별도", "n": 1, "k": "sep"}]


def test_상차일_앞날이면_알림_줄_글은_날만_상차일_장은_정상_줄(client) -> None:
    _login(client)
    reg = _order("앞날상차가짜", _iso(5), regional=True, loading=_iso(2))
    load = _pane(client, _iso(2))
    assert f'data-foms-home-dayrow="{reg}"' in load and f'<i>상차</i><b>{_md(2)}</b><small>D-2</small>' in load
    assert "is-notice" not in load
    pane = _pane(client, _iso(5))
    line = _notice(pane, reg)
    assert line.endswith(f'<span class="fph-due"><i>상차</i><b>{_md(2)}</b>') and "함" not in line  # '함' 없음
    assert "지남" not in line  # 앞날 상차일은 꼬리 없음('지남'도 아님)
    assert _head(pane).startswith(f"출고 0 · {SEP_HEAD} · 만들 것 0")  # 시공만 있는 날 — 출고 0 + 별도 1(12-01 '시공' → 12-03 '별도')
    assert "이 날은 출고가 없어요" not in pane


def test_상차_시공_같은_날이면_알림_줄_없음_시공일_여럿이면_날마다(client) -> None:
    user = _login(client)
    same = _order("같은날가짜", _iso(2), regional=True, loading=_iso(2))
    multi = _order("여러날가짜", f"{_iso(3)}, {_iso(4)}, {_iso(30)}", regional=True, loading=_iso(1))
    by = _days(user)
    assert [r["id"] for r in by[_iso(2)]["make_rows"]] == [same] and by[_iso(2)]["notice_rows"] == []
    assert by[_iso(2)]["total"] == 1
    assert [r["id"] for r in by[_iso(1)]["make_rows"]] == [multi] and by[_iso(1)]["notice_rows"] == []
    for off in (3, 4):
        assert [r["id"] for r in by[_iso(off)]["notice_rows"]] == [multi] and by[_iso(off)]["make"] == 0
    assert by["later"]["notice_rows"] == [] and by["later"]["total"] == 0  # 여러 날 장(그 뒤)에는 알림 줄을 안 둔다
    assert _notice(_pane(client, _iso(4)), multi)


def test_제작_완료_지방_주문도_같은_자리(client) -> None:
    """단계와 관계없이 같은 자리 — 제작 완료(시공 단계)는 상차일 장 '제작 완료' 칸 + 시공일 장 알림 줄(답 60 처럼 장이 안 바뀐다)."""
    user = _login(client)
    made = _order("완료지방가짜", _iso(3), stage="CONSTRUCTION", regional=True, loading=_iso(1))
    by = _days(user)
    assert [r["id"] for r in by[_iso(1)]["done_rows"]] == [made]
    assert [r["id"] for r in by[_iso(3)]["notice_rows"]] == [made] and by[_iso(3)]["total"] == 1


def test_대조군_지방_아님은_그대로(client) -> None:
    """지방 아닌 주문 · 상차일 없는 지방 주문은 알림 줄이 없고, 장 HTML 은 지방 주문이 다른 날에 더해져도 한 글자도 같다."""
    user = _login(client)
    a = _order("보통가짜", _iso(2))
    b = _order("상차없는지방가짜", _iso(2), regional=True)
    before = _pane(client, _iso(2))
    _order("다른날지방가짜", _iso(6), regional=True, loading=_iso(3))
    assert _pane(client, _iso(2)) == before
    assert "is-notice" not in before and "시공만" not in before and _head(before).startswith("출고 2건 · 만들 것 2")
    by = _days(user)
    assert {r["id"] for r in by[_iso(2)]["make_rows"]} == {a, b}
    assert all(p["notice_rows"] == [] for k, p in by.items() if k not in (_iso(6),))


def test_PC_시공일_장_알림_줄은_링크가_아니고_상태_칸에_상차_날(client) -> None:
    _login(client)
    reg = _order("PC지방가짜", _iso(2), regional=True, loading=_iso(-1))
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    pane = _pane(client, _iso(2))
    row = pane.split(f'data-foms-home-notice="{reg}"', 1)[1].split("</div>", 1)[0]
    assert f'<span class="fpc-st"><b>상차 {_md(-1)}</b><small>지남</small></span>' in row  # 생산 단계 = 아직 만드는 중
    assert (f'<span class="fpc-nm"><b>PC지방가짜</b><small>#{reg}</small><span class="fph-kb" data-sep-kind="load">지방 상차</span></span>'
            in row) and "href" not in row  # 12-03 이름 뒤 '지방 상차' 배지
    assert '<h3 class="fph-pane__g is-notice">시공만 1</h3>' in pane and f"<small>출고 0 · {SEP_HEAD} · 만들 것 0" in pane  # 12-03 '별도 N'
    assert f'data-foms-home-dayrow="{reg}"' in _pane(client, "recent")


def test_도면_카드는_상차일_판에만(client, monkeypatch) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", "all")
    _login(client, part="cut")
    client.set_cookie("foms_ptr", "coarse", domain="localhost")
    reg = _order("카드지방가짜", _iso(3), regional=True, loading=_iso(1), files=2)
    load = client.get(HOME + f"?tab=parts&part=cut&day={_iso(1)}").get_data(as_text=True)  # 파트 계정 판 = [도면으로 보기](11-29 — 첫 화면은 줄 목록)
    assert load.count("data-pp-card ") == 2
    build = client.get(HOME + f"?tab=parts&part=cut&day={_iso(3)}").get_data(as_text=True)
    assert build.count("data-pp-card ") == 0 and f'data-order-id="{reg}"' not in build
    assert f'data-foms-home-notice="{reg}"' in build


def test_현장_알람_오늘_나갈_주문은_상차일에만(client) -> None:
    load_today = _order("오늘상차가짜", _iso(3), regional=True, loading=_iso(0))
    build_today = _order("오늘시공만가짜", _iso(0), regional=True, loading=_iso(-3))
    plain = _order("오늘보통가짜", _iso(0))
    names = {n for names in due_by_factory(db_session, get_today_kst()).values() for n in names}
    got = {oid for oid, name in ((load_today, "오늘상차가짜"), (build_today, "오늘시공만가짜"), (plain, "오늘보통가짜"))
           if name in names}
    assert got == {load_today, plain}


def test_답_60_의_지남_표와_술어는_지워졌다() -> None:
    assert not hasattr(ship_dates_mod, "loading_passed") and not hasattr(ship_dates_mod, "MAKING_STAGES")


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


def test_알림_줄을_그려도_쿼리_수는_그대로(client) -> None:
    _login(client)
    _order("쿼리생산가짜", _iso(1))
    assert client.get(HOME).status_code == 200
    _resp, before = _count(lambda: client.get(HOME))
    for i in range(4):
        _order(f"쿼리지방가짜{i}", _iso(1), regional=True, loading=_iso(-2 - i))
    resp, after = _count(lambda: client.get(HOME))
    assert resp.get_data(as_text=True).count("data-foms-home-notice=") == 4  # 내일 장(처음 여는 장)에 넷
    assert after == before, (before, after)


def test_늦음_글은_상차일_기준_알림_줄에는_없음(client) -> None:
    user = _login(client)
    reg = _order("늦음지방가짜", _iso(1), regional=True, loading=_iso(-3))
    rows, _stats = build_production_home(db_session, user)
    attach_late_rows(rows, get_today_kst())
    row = next(r for r in rows if r["id"] == reg)
    assert row["ship_due"] == _day(-3) and row["pc_late"]["level"] == "late"
    days = production_home_days(rows, get_today_kst())
    notice = next(p for p in days["panes"] if p["key"] == _iso(1))["notice_rows"][0]
    assert "pc_late" not in notice and notice["notice"] == {"k": "상차", "md": _md(-3), "sub": "지남"}


# --------------------------------------------------------------------------- #
# 꼬리 글 — 지난 상차일: 만드는 중 '지남' · 제작 완료 '함' (사장님 2026-11-29 답 "만드는 중이면 '지남' (Recommended)")
# --------------------------------------------------------------------------- #
def test_지난_상차일_제작_완료_주문은_함_태블릿과_PC_같은_글(client) -> None:
    """제작 완료(시공 단계 — ``home_view`` 'done') + 지난 상차일 = '상차 11/26 함'. 같은 날의 생산 단계 주문은 '지남'(대조군)."""
    user = _login(client)
    made = _order("완료지남가짜", _iso(2), stage="CONSTRUCTION", regional=True, loading=_iso(-2))
    making = _order("생산지남가짜", _iso(2), regional=True, loading=_iso(-2))
    pane = _pane(client, _iso(2))
    assert f'<span class="fph-due"><i>상차</i><b>{_md(-2)}</b><small>함</small>' in _notice(pane, made)
    assert f'<span class="fph-due"><i>상차</i><b>{_md(-2)}</b><small>지남</small>' in _notice(pane, making)
    by = _days(user)
    subs = {r["id"]: r["notice"]["sub"] for r in by[_iso(2)]["notice_rows"]}
    assert subs == {made: "함", making: "지남"}
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    pc = _pane(client, _iso(2))
    row = lambda oid: pc.split(f'data-foms-home-notice="{oid}"', 1)[1].split("</div>", 1)[0]  # noqa: E731
    assert f'<span class="fpc-st"><b>상차 {_md(-2)}</b><small>함</small></span>' in row(made)
    assert f'<span class="fpc-st"><b>상차 {_md(-2)}</b><small>지남</small></span>' in row(making)


def test_지난_상차일_도면_기다림_주문도_지남() -> None:
    """도면 · 컨펌 기다림 · 실측 전(기다림 줄)에서 온 알림 줄도 '만드는 중' 쪽 = '지남'. 앞날 상차일은 꼬리 없음."""
    from foms.services.production_home_days import _notice_sub
    today = get_today_kst()
    past, ahead = today - datetime.timedelta(days=3), today + datetime.timedelta(days=1)
    for view in ("wait", "prod"):
        assert _notice_sub({"home_view": view}, past, today) == "지남"
    assert _notice_sub({"home_view": "done"}, past, today) == "함"
    assert _notice_sub({"home_view": "done"}, today, today) == "" and _notice_sub({"home_view": "prod"}, ahead, today) == ""
