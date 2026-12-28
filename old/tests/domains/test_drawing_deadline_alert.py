"""도면 마감 알림 — 때 · 하루 한 번 · 늦음 다시 알림 · 글 · 스위치 · 기록(설계서 2026-11-22-production-drawing-arrival-upgrade §9 · §10).

사람마다 모은 알림은 ``test_drawing_deadline_alert_bundle.py``, 받는 사람 · 링크 · 폰은 ``test_drawing_deadline_alert_recipients.py``, 두 WORKER 잠금은 PG 레인
(``tests/postgres/test_drawing_deadline_alert_lock_pg.py``). 이름은 모두 지어낸 값이다.

날(2026-11): 시공 11/25 (수) → 마감 11/23 (월). 시공 11/30 (월) → 마감 11/26 (목) — 금 11/27 · 월 11/30 아침이 늦음 알림.
"""
from __future__ import annotations

import datetime
import logging

import pytest

from db import db_session
from foms.services.notifications import drawing_deadline_alert as alert
from foms.services.notifications import drawing_deadline_plan as plan
from foms.services.production_home_read_model import production_home_stage
from tests.support.drawing_deadline_seed import (
    at,
    change_order,
    enable,
    make_order,
    make_user,
    rows,
    run,
    state,
    statements,
    texts,
    to_ids,
)


@pytest.fixture
def people(app):
    """도면 담당 장가짜 · 영업 이가짜(이름이 주문 담당 칸과 맞는다)."""
    return {"draw": make_user("장가짜", "DRAWING"), "sales": make_user("이가짜", "SALES")}


def _order(people, construction="2026-11-25", **kw):
    kw.setdefault("assignees", ((people["draw"], "장가짜"),))
    return make_order("김가짜", construction, **kw)


# --------------------------------------------------------------------------- #
# 때 — 칸 경계 · 마감 날만 · 영업일만
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("hh,mm,inside", [
    (7, 59, False), (8, 0, True), (10, 59, True), (11, 0, False), (18, 0, False), (20, 59, False),
])
def test_아침_칸_경계(hh, mm, inside):
    assert plan.in_morning(at("2026-11-23", hh, mm)) is inside


def test_시간대가_다른_now_도_KST_로_본다():
    utc = datetime.datetime(2026, 11, 22, 23, 30, tzinfo=datetime.timezone.utc)  # = KST 11/23 08:30
    assert plan.in_morning(plan.to_kst(utc)) and plan.to_kst(utc).date() == datetime.date(2026, 11, 23)


def test_대상_단계는_첫_화면_기다림과_같다():
    for code in plan.TARGET_STAGE_CODES:
        assert production_home_stage(code, False, [], False)[2] == "wait", code
    for code in ("PRODUCTION", "생산", "CONSTRUCTION", "시공"):
        assert production_home_stage(code, False, [], False)[2] != "wait", code


def test_마감_날_아침_첫_바퀴에만_한_번_저녁에는_안_간다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people)
    assert run(at("2026-11-23", 7, 59))["notifications"] == 0 and rows() == []
    first = run(at("2026-11-23", 8, 0))
    assert first["slot"] == "am" and first["sent"] == 1 and first["notifications"] == 2
    assert to_ids(oid) == sorted(people.values())
    for hh, mm in ((8, 1), (9, 30), (10, 59), (11, 0), (17, 59), (18, 0), (20, 59), (21, 0)):
        assert run(at("2026-11-23", hh, mm))["notifications"] == 0
    assert len(rows(oid)) == 2 and set(state()) == {f"{oid}:2026-11-23:am"}


def test_아침을_놓쳤어도_저녁에_대신_보내지_않는다(people, monkeypatch):
    enable(monkeypatch)
    _order(people)
    for hh in (11, 18, 20):
        assert run(at("2026-11-23", hh, 5))["notifications"] == 0
    assert rows() == [] and state() == {}


def test_마감_날이_아니면_안_간다(people, monkeypatch):
    enable(monkeypatch)
    _order(people, "2026-11-26")  # 마감 11/24 (화)
    assert run(at("2026-11-23", 8, 5))["notifications"] == 0  # 마감 전날
    assert run(at("2026-11-23", 18, 5))["notifications"] == 0
    assert run(at("2026-11-24", 8, 5))["notifications"] == 2  # 대조군: 마감 날


def test_주말_공휴일은_쿼리_0_으로_안_간다(people, monkeypatch):
    enable(monkeypatch)
    _order(people, "2026-12-28")  # 마감 12/23 (수), 12/25 (금) 성탄절
    for day in ("2026-11-28", "2026-11-29", "2026-12-25"):
        with statements() as seen:
            got = run(at(day, 8, 30))
        assert got["notifications"] == 0 and seen == [], day


def test_아침_뒤_내려오면_다음_날_늦음_알림도_없다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people)
    assert run(at("2026-11-23", 8, 2))["notifications"] == 2
    change_order(oid, stage="PRODUCTION")
    assert run(at("2026-11-24", 8, 1))["notifications"] == 0


def test_보내기_직전_다시_보기는_내려온_주문과_시공일이_바뀐_주문을_뺀다(people, monkeypatch):
    enable(monkeypatch)
    keep, gone, moved = _order(people), _order(people), _order(people)
    _c, dues = plan.due_alerts(db_session, datetime.date(2026, 11, 23))
    change_order(gone, stage="CONFIRM")  # 아직 기다림 단계 — 남는다
    change_order(moved, construction="2026-11-26")
    change_order(keep, stage="PRODUCTION")
    assert sorted(d.order_id for d in plan.still_waiting(db_session, dues)) == [gone]


# --------------------------------------------------------------------------- #
# 늦음 — 마감 뒤 일하는 날 아침마다(§9-7, 사장님 답 3)
# --------------------------------------------------------------------------- #
def test_마감_지나면_일하는_날_아침마다_시공일까지_금요일_다음은_월요일(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people, "2026-11-30")  # 마감 11/26 (목)
    sent = {}
    for day in ("2026-11-26", "2026-11-27", "2026-11-28", "2026-11-29", "2026-11-30", "2026-12-01"):
        sent[day] = (run(at(day, 8, 3))["sent"], run(at(day, 18, 3))["sent"])
    assert sent == {"2026-11-26": (1, 0), "2026-11-27": (1, 0), "2026-11-28": (0, 0), "2026-11-29": (0, 0),
                    "2026-11-30": (1, 0), "2026-12-01": (0, 0)}
    assert set(state()) == {f"{oid}:2026-11-26:am", f"{oid}:2026-11-27:late", f"{oid}:2026-11-30:late"}
    assert {n.title for n in rows(oid)} == {"오늘 도면 마감이에요", "도면 마감이 지났어요"}


def test_늦음_알림은_내려오면_멈춘다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people, "2026-11-30")
    assert run(at("2026-11-27", 8, 3))["sent"] == 1
    change_order(oid, stage="PRODUCTION")
    assert run(at("2026-11-30", 8, 3))["sent"] == 0


def test_해를_넘기는_늦음_알림은_신정을_건너뛴다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people, "2027-01-04")  # 마감 2026-12-30 (수)
    got = {day: run(at(day, 9, 0))["sent"] for day in ("2026-12-30", "2026-12-31", "2027-01-01", "2027-01-04")}
    assert got == {"2026-12-30": 1, "2026-12-31": 1, "2027-01-01": 0, "2027-01-04": 1}
    assert f"{oid}:2027-01-04:late" in state()


def test_시공일이_바뀌면_새_마감_날_아침에_다시_간다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people)  # 마감 11/23
    run(at("2026-11-23", 8, 2))
    change_order(oid, construction="2026-11-26")  # 새 마감 11/24
    assert run(at("2026-11-24", 8, 2))["sent"] == 1
    assert {f"{oid}:2026-11-23:am", f"{oid}:2026-11-24:am"} <= set(state())


def test_바뀐_시공일의_마감이_이미_지났으면_늦음_알림만_간다(people, monkeypatch):
    """시공일까지(당일 포함) 일하는 날 아침마다 간다 — 마감 날 열쇠는 안 생긴다(§9-7)."""
    enable(monkeypatch)
    oid = _order(people, "2026-11-30")
    change_order(oid, construction="2026-11-25")  # 11/24 (화) 에 바꿈 → 새 마감 11/23 이미 지남
    assert run(at("2026-11-24", 8, 4))["sent"] == 1
    assert run(at("2026-11-25", 8, 4))["sent"] == 1 and run(at("2026-11-26", 8, 4))["sent"] == 0
    assert set(state()) == {f"{oid}:2026-11-24:late", f"{oid}:2026-11-25:late"}


# --------------------------------------------------------------------------- #
# 글(§9-4) — 해요체 · 금액 · 전화 · 주소 없음, 까닭 · 이름은 drawing_arrival 그대로
# --------------------------------------------------------------------------- #
def test_글_마감_날_늦음(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people)
    run(at("2026-11-23", 8, 2))
    run(at("2026-11-24", 8, 1))
    got = texts(people["sales"])
    now = "도면 수정 중 · 도면 장가짜 · 영업 이가짜"
    assert got == [
        ("오늘 도면 마감이에요", f"#{oid} 김가짜 · 붙박이장 — 11/25 (수) 시공이라 오늘(11/23 월)까지 도면이 생산으로 내려와야 해요. 지금: {now}"),
        ("도면 마감이 지났어요", f"#{oid} 김가짜 도면이 마감(11/23 월)을 1일 넘겼어요. 11/25 (수) 시공이에요. 지금: {now}"),
    ]
    for _t, body in got:
        assert "010" not in body and "가짜시" not in body  # 전화 · 주소 없음(금액 칸은 읽지도 않는다)


def test_날_글은_화면_마감_글과_같은_꼴():
    from foms.services.production.drawing_arrival import LATE, day_md, deadline_head

    day = datetime.date(2026, 11, 23)
    assert day_md(day) == "11/23 (월)" and deadline_head(day, datetime.date(2026, 11, 24), LATE) == f"마감 {day_md(day)} 지났어요"


@pytest.mark.parametrize("status,assigned,want", [
    ("PENDING", False, "지금: 도면 담당 없음 · 영업 이가짜"),
    ("TRANSFERRED", True, "지금: 영업 확인 기다림 · 도면 장가짜 · 영업 이가짜"),
])
def test_글의_까닭은_화면과_같은_함수(people, monkeypatch, status, assigned, want):
    enable(monkeypatch)
    oid = _order(people, status=status, **({} if assigned else {"assignees": ()}))
    run(at("2026-11-23", 8, 2))
    assert want in rows(oid)[0].message


# --------------------------------------------------------------------------- #
# 스위치 · 쿼리 수 · 주문 쓰기 없음 · 기록 정리 · 놓침
# --------------------------------------------------------------------------- #
def test_스위치_끔이면_쿼리_0_안_보냄(people, monkeypatch):
    monkeypatch.delenv(alert.ENABLED_ENV, raising=False)
    _order(people)
    with statements() as seen:
        got = run(at("2026-11-23", 8, 2))
    assert got["enabled"] is False and got["notifications"] == 0 and seen == [] and rows() == []
    monkeypatch.setenv(alert.ENABLED_ENV, "0")
    with statements() as seen:
        assert run(at("2026-11-23", 8, 2))["enabled"] is False
    assert seen == []


def test_보낸_뒤_바퀴는_쿼리_0_다른_워커는_기록을_한_번_읽고_0(people, monkeypatch):
    enable(monkeypatch)
    _order(people)
    run(at("2026-11-23", 8, 2))
    with statements() as seen:
        assert run(at("2026-11-23", 8, 3))["notifications"] == 0
        run(at("2026-11-23", 11, 5))  # 보낸 날은 놓침 확인도 읽지 않는다
    assert seen == []
    alert.reset_process_memory()  # 다른 WORKER(또는 다시 켠 WORKER) — 기억이 없다
    with statements() as seen:
        assert run(at("2026-11-23", 8, 4))["notifications"] == 0
    assert len(seen) == 2  # 후보 + 기록 읽기
    with statements() as seen:
        run(at("2026-11-23", 8, 5))
    assert seen == []


def test_커밋이_실패하면_보냈다고_기억하지_않고_다음_바퀴에_보낸다(people, monkeypatch):
    enable(monkeypatch)
    oid = _order(people)
    assert alert.run_drawing_deadline_alerts(db_session, now=at("2026-11-23", 8, 2))["notifications"] == 2
    db_session.rollback()  # 커밋 실패 — 루프는 remember_committed 를 부르지 못한다
    assert rows() == [] and state() == {}
    assert run(at("2026-11-23", 8, 3))["notifications"] == 2
    assert len(rows(oid)) == 2


def test_쿼리_수_아침_칸_밖_0_보내기_전_대상_0이면_1(people, monkeypatch):
    enable(monkeypatch)
    with statements() as seen:
        run(at("2026-11-23", 7, 30))
    assert seen == []
    with statements() as seen:
        assert run(at("2026-11-23", 8, 30))["checked"] == 0
    assert len(seen) == 1 and seen[0].startswith("SELECT")
    with statements() as seen:
        run(at("2026-11-23", 11, 30))  # 놓침 확인 — 기록 1 + 후보 1
    assert len(seen) == 2
    with statements() as seen:
        run(at("2026-11-23", 11, 31))  # 하루 한 번만 — 그 뒤는 0
        run(at("2026-11-23", 18, 30))
    assert seen == []


def test_백그라운드는_주문_행을_쓰지_않는다(people, monkeypatch):
    """§9-6: 알림 · 기록 줄만 쓴다 — 주문 JSONB 를 쓰면 화면 쓰기와 부딪히고 지문 · 변경 감지를 건드린다."""
    from models import Order

    enable(monkeypatch)
    oid = _order(people)
    before = dict(db_session.get(Order, oid).structured_data)
    with statements() as seen:
        assert run(at("2026-11-23", 8, 2))["notifications"] == 2
    writes = [s for s in seen if s.startswith(("UPDATE", "INSERT", "DELETE"))]
    assert writes and not [s for s in writes if s.startswith(("UPDATE ORDERS", "INSERT INTO ORDERS", "DELETE FROM ORDERS"))]
    db_session.expire_all()
    assert db_session.get(Order, oid).structured_data == before


def test_14일_지난_열쇠는_지운다(people, monkeypatch):
    from models import SystemSetting

    enable(monkeypatch)
    db_session.add(SystemSetting(setting_key=alert.STATE_KEY, version=1, setting_value={"sent": {
        "1:2026-11-02:am": {"at": "2026-11-02T08:01+09:00", "to": ["옛가짜"], "skipped": 0},
        "2:2026-11-10:pm": {"at": "2026-11-10T18:01+09:00", "to": ["새가짜"], "skipped": 0},
    }}))
    db_session.commit()
    oid = _order(people)
    run(at("2026-11-23", 8, 2))
    assert set(state()) == {"2:2026-11-10:pm", f"{oid}:2026-11-23:am"}
    assert state()[f"{oid}:2026-11-23:am"] == {"at": "2026-11-23T08:02+09:00", "to": ["장가짜", "이가짜"], "skipped": 0}  # 받은 사람 번호 순


def test_아침_칸이_끝났는데_못_보냈으면_missed_slot_한_줄(people, monkeypatch, caplog):
    enable(monkeypatch)
    _order(people)
    with caplog.at_level(logging.WARNING, logger="drawing_deadline_alert"):
        got = run(at("2026-11-23", 12, 0))  # 아침 칸 동안 루프가 안 돌았다
    assert got["missed_slot"] == 1 and "missed_slot day=2026-11-23 slot=am orders=1" in caplog.text
    caplog.clear()
    with caplog.at_level(logging.WARNING, logger="drawing_deadline_alert"):
        assert run(at("2026-11-23", 12, 1))["missed_slot"] == 0  # 하루 한 번만
    assert "missed_slot" not in caplog.text
    assert run(at("2026-11-24", 8, 5))["notifications"] == 2  # 다음 일하는 날 아침은 그대로 간다


def test_보낸_날_나중에_걸린_주문은_놓침이_아니라_다음_날_아침에_간다(people, monkeypatch):
    enable(monkeypatch)
    _order(people)
    run(at("2026-11-23", 8, 2))
    late = _order(people)
    alert.reset_process_memory()  # 다시 켠 WORKER — 기록만 보고 가른다
    assert run(at("2026-11-23", 9, 0))["notifications"] == 0
    alert.reset_process_memory()
    assert run(at("2026-11-23", 11, 30))["missed_slot"] == 0
    assert run(at("2026-11-24", 8, 2))["notifications"] == 2
    assert f"{late}:2026-11-24:late" in state()
