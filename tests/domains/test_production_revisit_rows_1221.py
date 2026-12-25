"""생산 첫 화면 날짜 탭 — 재시공 · AS 묶음(사장님 2026-12-21 "다 넣는데, 사유를 다 넣어 줘야지 재시공, As 는 별도 섹션으로 나눠 줘").

운영 실측 12/22 장: 출고 탭 17 · 생산 장 머리 '출고 15 · 별도 1'. 차이 둘 = 재시공 재방문일(#6507) · 생산 단계 밖 AS 시공일(#6187).
장 머리 '출고' · 띠 '전체'에는 더하고, 만들 것 · 막대 · 도면 x/n · 기다림에는 넣지 않는다. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest

from foms.areas.production_floor.service import revisit_rows as new_rr
from foms.core.area import one_job
from foms.services.production import revisit_rows as rr
from foms.services.production.lang import EN
from foms.services.production.lang_date import localize_date
from foms.services.production_home_days import production_home_days
from foms.services.production.revisit_rows import build_revisit_rows
from models import Order, OrderScheduleDate

from tests.support.production_roles import FIRST_WORK, label as part_label

TODAY = datetime.date(2026, 12, 21)
DAY = datetime.date(2026, 12, 22)
KEY = DAY.isoformat()


def _prod_row(rid: int, *, sep: bool = False) -> dict:
    """12/22 만들 것 줄(생산 단계) 하나 — 장이 읽는 칸만."""
    row = {"id": rid, "home_view": "make", "home_stage": part_label(FIRST_WORK), "ship_days": [DAY], "ship_due": DAY, "build_day": DAY,
           "ship_kind": "시공", "structured_data": {}, "home_steps": [], "customer_name": f"손님{rid}", "v3_product_label": "장롱"}
    if sep:
        row["sep"] = {"badges": [{"k": "partner", "w": "협력사 시공"}]}
    return row


def _plain_rows() -> list[dict]:
    return [_prod_row(100 + i) for i in range(15)] + [_prod_row(200, sep=True)]


def _order(oid: int, *, status: str, stage: str, construction=(), visits=(), remake=None, installers=True, as_visits=()) -> Order:
    order = Order(id=oid, customer_name=f"손님{oid}", product="소파", status=status, erp_stage_code=stage)
    order.structured_data = {"remake": remake} if remake else {}
    if installers:  # 본 시공자 칸이 적힌 AS 주문은 날짜로 가른다 — 출고 탭이 시공으로 세는 운영 #6187 꼴
        order.structured_data["shipment"] = {"main_installers": ["고동일"]}
    order.schedule_dates = ([OrderScheduleDate(kind="construction", date=d) for d in construction]
                            + [OrderScheduleDate(kind="remake_visit", date=d) for d in visits]
                            + [OrderScheduleDate(kind="as_visit", date=d) for d in as_visits])
    return order


def _remake_sd(reason="make", note="식탁 다리가 흔들려요", status="MAKING") -> dict:
    return {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "status": status, "reason": reason, "note": note,
                                                  "items": [{"name": "식탁"}]}]}


@pytest.fixture
def revisit_env(monkeypatch):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "1")
    monkeypatch.setattr(rr, "as_factory_text", lambda sd: "  소파 다리   파손\n접수 ")
    return monkeypatch


def _rows(orders, **kw):
    return build_revisit_rows(orders, TODAY, sep_map={}, **kw)


def _orders():
    remake = _order(6507, status="ORDER_RECEIVED", stage="COMPLETED", visits=[KEY], remake=_remake_sd())
    asv = _order(6187, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY])
    return remake, asv


def _days(rows, revisit):
    return production_home_days(rows, TODAY, KEY, revisit_rows=revisit)


def _pane(days):
    return next(b for b in days["strip"] if b["key"] == KEY)


def test_pane_head_adds_remake_and_as(revisit_env):
    """12/22 꼴: 생산 15 + 별도 1 → 재시공 1 + AS 1 을 더해 '출고 17 · 별도 1'. 만들 것은 그대로."""
    base = _pane(_days(_plain_rows(), None))
    assert base["ship_head"].startswith("출고 15") and "별도 1" in base["ship_head"]
    remake, asv = _orders()
    revisit = _rows([remake, asv])
    pane = _pane(_days(_plain_rows(), revisit))
    assert "출고 17" in pane["ship_head"] and "별도 1" in pane["ship_head"], pane["ship_head"]
    assert pane["ship"] == base["ship"] + 2 and pane["sep"] == base["sep"]
    assert pane["whole"] == base["whole"] + 2 and pane["total"] == base["total"] + 2
    assert pane["make"] == base["make"] and pane["segs"] == base["segs"] and pane["bar_rows"] == base["bar_rows"]
    assert pane["arrival"] == base["arrival"] and len(pane["wait_rows"]) == len(base["wait_rows"])
    assert [r["id"] for r in pane["remake_rows"]] == [6507] and [r["id"] for r in pane["as_rows"]] == [6187]


def test_lines_carry_reasons(revisit_env):
    """줄마다 사유 — 재시공은 까닭 · 적은 글 · 지금 상태, AS 는 AS 내용 글."""
    remake, asv = _orders()
    rows = {r["home_view"]: r for r in _rows([remake, asv])}
    assert [w["t"] for w in rows["remake"]["why"]] == ["제작 잘못", "식탁 다리가 흔들려요", "만드는 중"]
    assert [w["raw"] for w in rows["remake"]["why"]] == [False, True, False]
    assert rows["remake"]["v3_product_label"] == "식탁" and rows["remake"]["customer_name"] == "손님6507"
    assert [w["t"] for w in rows["asvisit"]["why"]] == ["소파 다리 파손", "접수"]  # 적은 줄마다 조각 하나(2026-12-22)
    assert rows["asvisit"]["id"] == 6187 and rows["asvisit"]["day_label"]


def test_remake_visit_on_construction_day_counts_once(revisit_env):
    """재방문 날 = 그 주문의 생산 줄이 이미 그 장에 있으면(시공일과 같은 날) 새 묶음에 또 넣지 않는다."""
    remake, asv = _orders()
    rows = _plain_rows() + [_prod_row(6507)]
    base = _pane(_days(rows, None))
    pane = _pane(_days(rows, _rows([remake, asv])))
    assert pane["remake_rows"] == [] and [r["id"] for r in pane["as_rows"]] == [6187]
    assert pane["ship"] == base["ship"] + 1


def test_same_day_as_and_remake_counted_once(revisit_env):
    """같은 날 AS 줄로 센 주문은 재시공 줄로 또 세지 않는다."""
    both = _order(7001, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY], visits=[KEY], remake=_remake_sd())
    rows = _rows([both])
    assert [r["home_view"] for r in rows] == ["asvisit"]


def test_switch_off_means_no_remake(monkeypatch):
    """재시공 스위치(FOMS_REMAKE_ENABLED)가 꺼져 있으면 재시공 줄 0 — AS 줄은 그대로."""
    monkeypatch.delenv("FOMS_REMAKE_ENABLED", raising=False)
    monkeypatch.setattr(rr, "as_factory_text", lambda sd: "내용")
    remake, asv = _orders()
    rows = _rows([remake, asv])
    assert [r["home_view"] for r in rows] == ["asvisit"]


def test_separate_as_counts_as_sep_not_ship(revisit_env):
    """별도 시공으로 판정된 AS 줄(sep_count)은 출고가 아니라 '별도'로 센다."""
    base = _pane(_days(_plain_rows(), None))
    remake, asv = _orders()
    revisit = _rows([remake, asv])
    for r in revisit:
        r["sep_count"] = r["home_view"] == "asvisit"
    pane = _pane(_days(_plain_rows(), revisit))
    assert pane["ship"] == base["ship"] + 1 and pane["sep"] == base["sep"] + 1
    assert pane["whole"] == base["whole"] + 2


def test_as_rows_reach_recent_and_later_panes(revisit_env):
    """사장님 2026-12-22 시안 ②: AS 줄은 지난 7일 장 · 그 뒤 장에도 선다. 지난 출고일(7일 넘음)에는 안 선다. 재시공도 같다(12-21 "다 넣는데").
    지난 7일 장에는 AS 방문 줄만 — 이미 시공한 날은 뺀다(사장님 2026-12-23 "지난 7일 장에서 빼기")."""
    recent = _order(7100, status="AS_RECEIVED", stage="COMPLETED", as_visits=[TODAY.isoformat()])
    built = _order(7101, status="AS_RECEIVED", stage="COMPLETED", construction=[TODAY.isoformat()])
    far = _order(7102, status="AS_RECEIVED", stage="COMPLETED", construction=["2027-03-01"])
    old = _order(7103, status="AS_RECEIVED", stage="COMPLETED", construction=["2026-12-01"])
    late_remake = _order(7104, status="ORDER_RECEIVED", stage="COMPLETED", visits=["2027-03-01"], remake=_remake_sd())
    days = production_home_days([], TODAY, KEY, revisit_rows=_rows([recent, built, far, old, late_remake]))
    panes = {b["key"]: b for b in days["panes"]}
    assert [r["id"] for r in panes["recent"]["as_rows"]] == [7100]
    assert [r["id"] for r in panes["later"]["as_rows"]] == [7102]
    assert [r["id"] for r in panes["later"]["remake_rows"]] == [7104] and panes["past"]["as_rows"] == []


def test_remake_stays_through_past_week(revisit_env):
    """재방문 당일에도 재시공 줄이 남는다(오늘은 '지난 7일' 장). 그제 재방문도 아직 안 끝났으면 서고, 7일이 넘으면 안 선다."""
    today_o = _order(7201, status="ORDER_RECEIVED", stage="COMPLETED", visits=[TODAY.isoformat()], remake=_remake_sd())
    gone = _order(7202, status="ORDER_RECEIVED", stage="COMPLETED", visits=["2026-12-20"], remake=_remake_sd())
    old = _order(7203, status="ORDER_RECEIVED", stage="COMPLETED", visits=["2026-12-01"], remake=_remake_sd())
    panes = {b["key"]: b for b in production_home_days([], TODAY, KEY, revisit_rows=_rows([today_o, gone, old]))["panes"]}
    assert [r["id"] for r in panes["recent"]["remake_rows"]] == [7202, 7201]
    assert panes["past"]["remake_rows"] == []


def test_as_reason_falls_back_to_memo_without_money():
    """접수 칸이 비면 메모를 새것부터 — 입금 · 금액 글은 빼고(사장님 12-22 시안 ①), 남는 글이 없으면 'AS 내용 없음'."""
    def why(memos, reception="") -> list[str]:
        order = _order(6582, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY])
        log = [{"type": "memo", "text": text, "ts": f"2026-12-1{i}T10:00:00"} for i, text in enumerate(memos)]
        order.structured_data = {**order.structured_data, "shipment": {"as_content": reception, "as_log": log}}
        return [w["t"] for w in _rows([order])[0]["why"]]

    assert why(["슬라이딩 도어 개폐 불량"]) == ["슬라이딩 도어 개폐 불량"]
    assert why(["문짝 처짐", "유상 AS비용 50,000원 입금 완료"]) == ["문짝 처짐"]
    assert why(["레일 교체, 유상 5만원 입금"]) == ["레일 교체"]
    assert why(["유상 AS비용 50,000원 입금 완료"]) == ["AS 내용 없음"] == why([])
    assert why(["선반 2 원판으로 교체"]) == ["선반 2 원판으로 교체"]
    assert why(["레일 교체"], reception="소파 파손") == ["소파 파손"]


def test_as_reason_keeps_written_lines_apart():
    """적은 줄마다 조각 하나(사장님 2026-12-22 "as내역글이 다 붙어서 가독성이 떨어져") — 다 합쳐 100자까지."""
    def why(text: str) -> list[str]:
        order = _order(6094, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY])
        order.structured_data = {**order.structured_data, "shipment": {"as_content": text, "as_log": []}}
        return [w["t"] for w in _rows([order])[0]["why"]]

    assert why("플랩도어 푸쉬 3개 추가 설치\n\n상부 라운드EP  교체\n보링 위치 오류") == [
        "플랩도어 푸쉬 3개 추가 설치", "상부 라운드EP 교체", "보링 위치 오류"]
    assert why("가" * 60 + "\n" + "나" * 60) == ["가" * 60, "나" * 40 + "…"]
    assert why("가" * 100 + "\n나") == ["가" * 100 + "…"]


def test_as_visit_rows_counted_as_as_not_ship(revisit_env):
    """사장님 2026-12-22 시안 ③: 출고 탭 'AS n' 줄(AS 방문일 · 본 흐름이 닫힌 옛 AS 시공일)도 AS 묶음에 — '출고'가 아니라 'AS n'."""
    visit = _order(7200, status="AS_RECEIVED", stage="CS", as_visits=[KEY])
    closed = _order(7201, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY], installers=False)
    pane = _pane(_days(_plain_rows(), _rows([visit, closed])))
    assert sorted(r["id"] for r in pane["as_rows"]) == [7200, 7201] and all(r["as_visit"] for r in pane["as_rows"])
    assert pane["ship_head"] == "출고 15 · AS 2 · 별도 1"
    assert {"w": "AS", "n": 2, "k": "as"} in pane["tags"] and pane["whole"] == 16


def test_empty_day_with_only_revisit_not_empty(revisit_env):
    """재시공 줄만 있는 날도 '이 날은 출고가 없어요'로 비지 않는다(total 에 든다)."""
    remake, _asv = _orders()
    pane = _pane(production_home_days([], TODAY, KEY, revisit_rows=_rows([remake])))
    assert pane["total"] == 1 and pane["make"] == 0 and "출고 1" in pane["ship_head"]


def test_english_view_keeps_numbers_and_rows(revisit_env):
    """영어 보기: 장 머리 숫자가 한글과 같고 새 줄도 깨지지 않는다(낱말 · 이름은 그대로)."""
    remake, asv = _orders()
    days = _days(_plain_rows(), _rows([remake, asv], lang=EN))
    pane = _pane(days)
    localize_date(days, pane, None, TODAY)
    assert pane["ship_head"] == "Shipping 17 · Separate 1", pane["ship_head"]
    remake_row = pane["remake_rows"][0]
    assert [w["t"] for w in remake_row["why"]] == ["Factory error", "식탁 다리가 흔들려요", "Making"]  # 적은 글은 그대로


# --------------------------------------------------------------------------- #
# 도면 칸(사장님 2026-12-21 "재시공 및 as는 각 각 재시공, as 도면이 따로 들어가야 돼
# 재시공은 도면이 도면을 수정 해야 되는게 있고, 수정 필요 없는게 있어")
# --------------------------------------------------------------------------- #
_FINAL = {"drawing_current_files": [{"key": "dw/a.png"}, {"key": "dw/b.png"}]}


@pytest.mark.parametrize("route,status,state,label,n", [
    (None, "RECEIVED", "wait", "도면팀 확인 전", 0),
    ("fix", "DRAWING_FIX", "fix", "도면 수정 필요", 0),  # 고치는 중 — 옛 도면을 걸지 않는다
    ("fix", "TO_FACTORY", "fixed", "고친 도면", 2),
    ("factory", "MAKING", "keep", "도면 수정 없음", 2),
])
def test_remake_drawing_four_ways(route, status, state, label, n):
    dw = rr.remake_drawing(dict(_FINAL), {"route": route, "status": status})
    assert (dw["state"], dw["label"], len(dw["files"])) == (state, label, n)
    assert all(f["url"].startswith("/api/files/view/dw/") for f in dw["files"])


def test_as_drawing_rounds_and_none():
    sd = {"as_drawing": {"rounds": [{"no": 1, "status": "DONE", "files": [{"key": "as/1.png"}]},
                                    {"no": 2, "status": "CANCELLED", "files": [{"key": "as/x.png"}]}]}}
    dw = rr.as_drawing(sd, None)
    assert dw["state"] == "has" and [f["url"] for f in dw["files"]] == ["/api/files/view/as/1.png"]
    office = [SimpleNamespace(storage_key="as/office.png", thumbnail_key=None)]
    assert rr.as_drawing({}, office)["files"][0]["url"] == "/api/files/view/as/office.png"
    assert rr.as_drawing({}, None) == {"state": "none", "label": "AS 도면 없음", "files": []}


def test_rows_carry_their_own_drawing(revisit_env):
    remake = _remake_sd(status="TO_FACTORY")
    remake["cycles"][0]["route"] = "factory"
    o1 = _order(1, status="CONSTRUCTION", stage="시공", visits=[KEY], remake=remake, installers=False)
    o1.structured_data.update(_FINAL)
    o2 = _order(2, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY])
    rows = {r["home_view"]: r for r in _rows([o1, o2])}
    assert rows["remake"]["dw"]["label"] == "도면 수정 없음" and len(rows["remake"]["dw"]["files"]) == 2
    assert rows["asvisit"]["dw"]["label"] == "AS 도면 없음"


def test_same_day_twice_in_schedule_is_one_row(revisit_env):
    """같은 날 재방문 일정 줄이 둘이어도(화면 확인에서 줄이 두 번 나왔다) 한 줄 · 한 건."""
    o = _order(1, status="CONSTRUCTION", stage="시공", visits=[KEY, KEY], remake=_remake_sd(), installers=False)
    assert len(_rows([o])) == 1


def test_as_reason_skips_money_memo():
    """AS 사유 칸은 접수 내용만 — 입금 · 금액 메모가 생산 화면에 새지 않는다(운영 #6033, 2026-12-21)."""
    from foms.services.orders.as_content_text import as_reception_text, current_as_content_text

    sd = {"shipment": {"as_content": "상부장 도어 처짐", "as_log": [
        {"type": "memo", "text": "12/18 유상 AS비용 300,000원 입금 완료", "at": "2026-12-18T10:00:00"}]}}
    assert "300,000" in current_as_content_text(sd)  # 출고 화면은 그대로 최신 메모
    assert as_reception_text(sd) == "상부장 도어 처짐"


def test_blank_stage_as_order_is_candidate(app):
    """단계 칸이 빈 AS 접수 주문도 AS 줄 후보다 — 출고 탭은 상태만 본다(운영 12-22 실측: #6621 · #6640 · #6642 가 빠졌다).
    단계 밖 · AS 아닌 주문은 그대로 빠진다(음성 대조군)."""
    from db import db_session
    from foms.services.erp_display import get_today_kst
    from foms.services.production.revisit_rows import revisit_candidates

    today = get_today_kst()
    visit = today + datetime.timedelta(days=2)

    def _make(stage: str, status: str) -> Order:
        order = Order(received_date=today.isoformat(), customer_name="가상 손님", phone="010-0000-0000", address="Seoul",
                      product="붙박이장", status=status, is_erp_order=True, structured_data={"workflow": {"stage": stage}},
                      erp_stage_code=stage)
        db_session.add(order)
        db_session.commit()  # 저장 때 일정 줄을 다시 짓는다 — 방문일 줄은 그 뒤에 넣는다
        db_session.add(OrderScheduleDate(order_id=order.id, kind="as_visit", date=visit.isoformat(), source="beta_schedule"))
        db_session.commit()
        return order

    with app.app_context():
        blank_as = _make("", "AS_RECEIVED")
        plain = _make("", "RECEIVED")  # AS 아님 + 단계 밖 → 안 든다
        ids = {o.id for o in revisit_candidates(db_session, None, today)}
        assert blank_as.id in ids
        assert plain.id not in ids


def _again(oid: int, *, construction, as_visits=(), workers=()) -> Order:
    """시공을 못 마치고 AS 를 접수한 뒤 다시 가는 주문(운영 #6033 꼴) — 접수일은 12-16."""
    order = _order(oid, status="AS_RECEIVED", stage="COMPLETED", construction=construction, as_visits=as_visits)
    order.structured_data["as_lifecycle"] = {"current_cycle_id": "a1", "cycles": [
        {"cycle_id": "a1", "received_date": "2026-12-16", "transitions": [{"to": "RECEIVED"}]}]}
    order.structured_data["shipment"]["construction_workers"] = list(workers)
    return order


def test_as_again_day_is_one_as_row_with_worker(revisit_env):
    """AS 로 다시 나가는 날은 'AS 1' 한 줄이고, 배정된 기사를 적는다(사장님 2026-12-23 "as 섹션에는 배정 된 기사도 표기 해 줘")."""
    rows = _rows([_again(6033, construction=["2026-12-15", KEY], as_visits=[KEY], workers=["가짜기사"])])
    assert [(r["build_day"], r["as_visit"], r["as_workers"]) for r in rows] == [(DAY, True, ["가짜기사"])]
    pane = _pane(_days(_plain_rows(), rows))
    assert pane["ship_head"] == "출고 15 · AS 1 · 별도 1" and len(pane["as_rows"]) == 1


def test_as_worker_line_shows_name_or_unset(app, revisit_env):
    from flask import render_template_string

    tpl = ("{% from 'production/partials/home_date_macros.html' import fph_rvby %}{{ fph_rvby(r) }}")
    with app.test_request_context():
        def html(**row):
            return render_template_string(tpl, r=row)
        assert "AS 기사" in html(home_view="asvisit", as_workers=["가짜기사"]) and "가짜기사" in html(home_view="asvisit", as_workers=["가짜기사"])
        assert "AS 기사 미정" in html(home_view="asvisit", as_workers=[])
        assert html(home_view="remake") == ""


def test_day_counts_equal_shipment_tab(revisit_env):
    """날마다 출고 탭 집계(날짜 단추 숫자)와 생산 재시공 · AS 줄 수가 같다 — "생산 출고 탭 건수가 차이가 나"."""
    from foms.services.shipment_read_model import compute_shipment_panel_aggregates

    d = [(TODAY + datetime.timedelta(days=i)).isoformat() for i in range(6)]
    orders = [
        _order(1, status="ORDER_RECEIVED", stage="COMPLETED", visits=[d[1], d[3]], remake=_remake_sd()),
        _order(2, status="AS_RECEIVED", stage="COMPLETED", construction=[d[1], d[4]]),
        _order(3, status="AS_RECEIVED", stage="COMPLETED", visits=[d[2]], as_visits=[d[2], d[5]], installers=False, remake=_remake_sd()),
        _order(4, status="AS_RECEIVED", stage="COMPLETED", as_visits=[d[0]]),
        _order(5, status="AS_RECEIVED", stage="COMPLETED", construction=[d[3]], installers=False),
        _again(6, construction=[d[1]], as_visits=[d[1]]),
        _again(7, construction=[d[2]]),  # 방문일 없이 시공일로만 잡은 날
    ]
    agg = compute_shipment_panel_aggregates(orders, TODAY, TODAY + datetime.timedelta(days=5), {}, separate_map={})
    ship: dict[str, int] = {}
    visit: dict[str, int] = {}
    for row in _rows(orders):
        side = visit if row.get("as_visit") else ship
        key = row["build_day"].isoformat()
        side[key] = side.get(key, 0) + 1
    assert ship == agg["construction_counts"] and visit == agg["as_visit_counts"]
    assert sum(ship.values()) >= 4 and sum(visit.values()) >= 3, "견줄 줄이 있어야 시험이다"


# --------------------------------------------------------------------------- #
# 새 구역 코드 — 같은 주문이면 옛 코드와 같은 줄을 같은 차례로 낸다
# --------------------------------------------------------------------------- #
def _nodate_as(oid: int, construction=()) -> Order:
    """방문일 없이 AS 도면만 보낸 열린 AS('날짜 미정' 줄)."""
    order = _order(oid, status="AS_RECEIVED", stage="COMPLETED", construction=construction)
    order.structured_data.update({
        "as_drawing": {"rounds": [{"round_id": "r1", "no": 1, "status": "TRANSFERRED", "cycle_id": "c1", "history": [],
                                   "files": [{"key": f"orders/x/{oid}.png", "filename": "0.png"}]}], "current_round_id": "r1"},
        "as_drawing_status": "TRANSFERRED",
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": [{"from": "NONE", "to": "RECEIVED"}]}]}})
    return order


def _every_kind() -> list[Order]:
    """줄이 갈리는 꼴을 모두 담은 주문. 번호 · 날을 일부러 뒤섞었다."""
    past, later, far = "2026-12-17", "2026-12-23", "2027-03-02"
    many = {"visits": [far, KEY, KEY, past, "2026-10-01"], "remake": _remake_sd()}
    return [
        _order(30, status="ORDER_RECEIVED", stage="COMPLETED", **many),
        _order(12, status="ORDER_RECEIVED", stage="COMPLETED", visits=[KEY], remake=_remake_sd("drawing", "줄 하나\n입금 10만원\n줄 둘", "DRAWING_FIX")),
        _order(25, status="AS_RECEIVED", stage="COMPLETED", construction=[later, KEY, past, far, "2026-10-01"]),
        _order(14, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY], as_visits=[KEY, later, past], **many),
        _order(16, status="AS_RECEIVED", stage="COMPLETED", construction=[KEY], installers=False, visits=[later], remake=_remake_sd()),
        _order(18, status="AS_COMPLETED", stage="AS_COMPLETED", construction=[KEY], as_visits=[later], installers=False),
        _order(20, status="AS_RECEIVED", stage="PRODUCTION", construction=[KEY], visits=[KEY, later], remake=_remake_sd()),
        _nodate_as(40), _nodate_as(44), _nodate_as(46, [KEY])]  # 46 은 시공일 줄로 서서 '날짜 미정'이 아니다


@pytest.mark.parametrize("remake_on", ["1", "0"])
@pytest.mark.parametrize("lang", ["ko", "en"])
@pytest.mark.parametrize("sep_map", [None, {}, {"고동일": "partner"}])
def test_new_code_makes_the_same_rows(monkeypatch, remake_on, lang, sep_map):
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", remake_on)
    reads = {rr: [], new_rr: []}
    for module, seen in reads.items():
        monkeypatch.setattr(module, "current_sep_map", lambda seen=seen: seen.append(1) or {"고동일": "outsource"})
    orders = _every_kind()
    old = rr.build_revisit_rows(iter(orders), TODAY, sep_map=sep_map, lang=lang)
    with one_job():
        assert new_rr.build_revisit_rows(iter(orders), TODAY, sep_map=sep_map, lang=lang) == old
        assert new_rr.build_revisit_rows([orders[0]], TODAY, lang=lang) == rr.build_revisit_rows([orders[0]], TODAY, lang=lang)
    assert len(reads[rr]) == len(reads[new_rr]) == (sep_map is None)  # 설정은 필요할 때 한 번만 읽는다
    assert {r["home_view"] for r in old} == ({"remake", "asvisit"} if remake_on == "1" else {"asvisit"})
    assert [r["id"] for r in old if r.get("as_nodate")] == [44, 40]
    assert any(r.get("as_visit") for r in old) and any("sep_count" in r for r in old)
    assert any(r.get("sep_count") for r in old) is (sep_map != {})


@pytest.mark.parametrize("status", ["RECEIVED", "DRAWING_FIX", "TO_FACTORY", "MAKING", "MADE", "CLOSED"])
def test_new_code_makes_the_same_remake_row(revisit_env, status):
    for route in ("", "factory", "fix"):
        order = _order(9, status="ORDER_RECEIVED", stage="COMPLETED", visits=[KEY], remake=_remake_sd(note="첫 줄\n둘째 줄", status=status))
        order.structured_data["remake"]["cycles"][0]["route"] = route
        for lang in ("ko", "en"):
            with one_job():
                new = new_rr._remake_row(order, DAY, TODAY, lang)
            assert new == rr._remake_row(order, DAY, TODAY, lang)
            assert bool(new["why"]) is (status != "CLOSED")  # 닫힌 건은 사유를 안 적는다
