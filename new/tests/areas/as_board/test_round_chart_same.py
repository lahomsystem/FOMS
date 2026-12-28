"""기록 창 셈을 나눈 새 함수가 옛 함수와 같은 답을 내는지 본다."""

from __future__ import annotations

import copy
import datetime
import random

import pytest
from flask import render_template_string

from foms.areas.as_board.service import round_chart as new
from foms.services.orders import as_round_chart as old

TODAY = datetime.date(2026, 12, 15)
WAITING = [{"to": "RECEIVED"}]
FINISHED = [{"to": "RECEIVED"}, {"to": "COMPLETED"}]
TEMPLATE = (
    "{% from 'cs/partials/as_round_chart.html' import render_as_round_chart %}"
    "{{ render_as_round_chart(77, view, true, '유상 확정', 'paid', false, '비고', true) }}"
)


def _entry(name: str, kind: str = "memo", **more) -> dict:
    values = {"id": name, "type": kind, "ts": "2026-12-03T09:00:00", "text": f"글 {name}", "by": "홍길동"}
    return {**values, **more}


def _cycle(name: str, transitions: list, **more) -> dict:
    return {"cycle_id": name, "transitions": transitions, "received_date": "2026-12-01", **more}


def _order(log: list | None, cycles: list | None = None, current: str = "", **more) -> dict:
    shipment = {"as_content": more.pop("content", "문 처짐"), **more.pop("shipment", {})}
    if log is not None:
        shipment["as_log"] = log
    sd = {"shipment": shipment, **more}
    if cycles is not None:
        sd["as_lifecycle"] = {"current_cycle_id": current, "cycles": cycles}
    return sd


ONE = [_cycle("c1", WAITING)]
TWO = [_cycle("c1", FINISHED, completed_date="2026-12-02", initial_content="첫 접수"), _cycle("c2", WAITING)]
VISIT_PAST = {"as_visit": {"date": "2026-12-10", "time": "10:00", "availability": {"days": "주말", "note": " 전화 먼저 "}}}
VERDICT = {"verdict": "unresolved"}

ORDERS = {
    "빈 주문": {},
    "사전이 아님": None,
    "기록 목록이 없음": _order(None),
    "기록 목록이 사전": _order(None, shipment={"as_log": {"a": 1}}),
    "건도 회차 번호도 없는 옛 기록": _order([_entry("a", "reception"), _entry("b", "plan"), _entry("c", "reception")]),
    "건이 하나이고 표식이 없음": _order([_entry("a", "reception"), _entry("b", "call")], ONE, "c1"),
    "건이 하나인데 지금 건이 아님": _order([_entry("a", "plan")], ONE, "c9"),
    "재접수한 두 건": _order([
        _entry("a", "reception", cycle_id="c1"), _entry("b", "plan", cycle_id="c1"),
        _entry("v", "verdict", cycle_id="c1", verdict="resolved"),
        _entry("d", "reception", cycle_id="c2"), _entry("e", "material", cycle_id="c2")], TWO, "c2"),
    "재접수했는데 새 접수 글이 없음": _order([
        _entry("a", "reception"), _entry("b", "reception", cycle_id="c1"), _entry("c", "plan")], TWO, "c2"),
    "모르는 건의 접수": _order([_entry("a", "reception", cycle_id="c7", round=2)], TWO, "c2"),
    "지난 건에 기록이 없음": _order([_entry("a", "plan", cycle_id="c2")], TWO, "c2"),
    "지난 건에 시스템 줄만": _order([_entry("a", "system", cycle_id="c1", text="AS 접수됨")], TWO, "c2"),
    "건이 생기기 전 옛 글": _order([_entry("a", legacy=True, text="지난 처리"), _entry("b", cycle_id="c2")], TWO, "c2"),
    "옛 글이 첫 접수와 같음": _order([_entry("a", legacy=True, text=" 첫 접수 ")], TWO, "c2"),
    "지운 옛 글": _order([_entry("a", legacy=True, deleted=True)], TWO, "c2"),
    "이력을 모르는 건": _order(
        [_entry("a", legacy=True)], [_cycle("c1", FINISHED, origin="LEGACY_BRIDGE"), _cycle("c2", WAITING)], "c2"),
    "지운 접수와 낡은 증상": _order(
        [_entry("a", "reception", cycle_id="c1", deleted=True, text="문 처짐")], ONE, "c1"),
    "지운 접수와 다른 증상": _order(
        [_entry("a", "reception", cycle_id="c1", deleted=True, text="다른 글")], ONE, "c1"),
    "증상 글이 비고 옛 접수만": _order([_entry("a", "reception")], TWO, "c2", content=""),
    "다시 판정": _order([
        _entry("a", "verdict", **VERDICT), _entry("b", "verdict", verdict="resolved"),
        _entry("c", "verdict", round=2, **VERDICT)]),
    "미결 뒤 다음 회차": _order([
        _entry("s", "system", text="방문일 확정: 2026-12-05"), _entry("a", "plan", text="가" * 40),
        _entry("v", "verdict", **VERDICT), _entry("b", "plan", round=2)], ONE, "c1", schedule=VISIT_PAST),
    "기사님이 끝낸 건": _order(
        [_entry("a", "reception", cycle_id="c1"), _entry("z", "completion", cycle_id="c1")],
        [_cycle("c1", FINISHED, installer_done_log_id="z")], "c1"),
    "기사님이 끝낸 지난 건": _order(
        [_entry("z", "completion", cycle_id="c1"), _entry("b", cycle_id="c2")],
        [_cycle("c1", FINISHED, installer_done_log_id="z"), _cycle("c2", WAITING)], "c2"),
    "판정 없이 완결": _order([_entry("a", "plan", cycle_id="c1")], [_cycle("c1", FINISHED)], "c1"),
    "방문일이 확정된 회차": _order(
        [_entry("s", "system", text="방문일 확정: 2026-12-10"), _entry("t", "system", text="방문일 취소")], ONE, "c1"),
    "방문일이 오늘": _order([], ONE, "c1", schedule={"as_visit": {"date": "2026-12-15"}}),
    "방문일이 앞날": _order([], ONE, "c1", schedule={"as_visit": {"date": "2026-12-20"}}),
    "방문일이 지남": _order([], ONE, "c1", schedule=VISIT_PAST),
    "방문일이 출고 칸에": _order([], shipment={"as_visit_date": " 2026-12-15 "}),
    "시스템 줄 네 갈래": _order([
        _entry("a", "system", text="가능시간: 주말"), _entry("b", "system", text="유상 확정: 부품비"),
        _entry("c", "system", text="방문일 취소"), _entry("d", "system", text=None)]),
    "비용": _order([], shipment={"as_billing": {"type": "paid", "confirmed": True, "note": "부품비"}}),
    "꼭 예순 줄": _order([_entry(f"n{n}", ts=f"2026-12-03T09:{n:02d}:00") for n in range(60)]),
    "예순한 줄": _order([_entry(f"n{n}") for n in range(61)]),
    "사전이 아닌 줄": _order(["글", None, _entry("a"), _entry("b", ts=None)]),
}


def _files(sd: dict | None) -> dict:
    """기록 둘 가운데 하나에 사진이 붙은 묶음."""
    log = ((sd or {}).get("shipment") or {}).get("as_log")
    entries = [e for e in log if isinstance(e, dict)] if isinstance(log, list) else []
    return {str(e["id"]): [{"id": n, "filename": f"사진{n}.jpg"}] for n, e in enumerate(entries) if n % 2 == 0}


def _same(sd: dict | None) -> dict:
    """옛것과 새것의 답이 같고, 받은 값을 바꾸지 않는다."""
    before = copy.deepcopy(sd)
    files = _files(sd)
    expected = old.build_as_round_chart_view(copy.deepcopy(sd), today=TODAY, attachments_by_log_id=files)
    actual = new.build_as_round_chart_view(sd, today=TODAY, attachments_by_log_id=files)
    assert actual == expected
    assert list(actual) == list(expected)
    assert sd == before
    return actual


@pytest.mark.parametrize("name", ORDERS)
def test_view_is_the_same(name):
    _same(copy.deepcopy(ORDERS[name]))


@pytest.mark.parametrize("files", [None, [], {}])
def test_files_may_be_missing(files):
    sd = ORDERS["재접수한 두 건"]
    assert (new.build_as_round_chart_view(sd, today=TODAY, attachments_by_log_id=files)
            == old.build_as_round_chart_view(sd, today=TODAY, attachments_by_log_id=files))


def test_today_defaults_to_the_korean_date(monkeypatch):
    sd = ORDERS["방문일이 지남"]
    for place in ("foms.services.erp_display", new.__name__):
        monkeypatch.setattr(f"{place}.get_today_kst", lambda: TODAY)
    assert new.build_as_round_chart_view(sd) == old.build_as_round_chart_view(sd)
    assert new.build_as_round_chart_view(sd)["state_card"]["visit"]["dday_label"] == "5일 지남"


def test_current_rounds_are_one_object():
    view = _same(copy.deepcopy(ORDERS["재접수한 두 건"]))
    assert view["rounds"] is view["cycle_groups"][0]["rounds"]


def test_template_draws_the_same(app):
    """화면 글까지 같다. 건 번호 · 접수 · 완료 줄이 저마다 제자리에 그려진다."""
    with app.test_request_context():
        for name, sd in ORDERS.items():
            drawn = [
                render_template_string(TEMPLATE, view=module.build_as_round_chart_view(sd, today=TODAY))
                for module in (old, new)]
            assert drawn[0] == drawn[1], name


def _mixed_entry(pick: random.Random, number: int) -> dict:
    """여러 갈래가 섞인 기록 한 줄."""
    kind = pick.choice(["reception", "plan", "call", "material", "memo", "verdict", "system", "completion"])
    more: dict = {"ts": f"2026-12-{pick.randint(1, 14):02d}T09:00:00"}
    if pick.random() < 0.7:
        more["cycle_id"] = pick.choice(["c1", "c2", "c3", ""])
    if pick.random() < 0.6:
        more["round"] = pick.choice([0, 1, 2, 3, "2", None])
    if kind == "verdict":
        more["verdict"] = pick.choice(["unresolved", "resolved"])
    if kind == "system":
        more["text"] = pick.choice(["방문일 확정: 2026-12-09", "가능시간 초기화", "무상 확정", "AS 접수됨"])
    for flag in ("deleted", "legacy"):
        if pick.random() < 0.12:
            more[flag] = True
    return _entry(f"n{number}", kind, **more)


def _mixed_order(pick: random.Random) -> dict:
    """기록 · 건 · 방문일을 섞은 주문."""
    log = [_mixed_entry(pick, n) for n in range(pick.randint(0, 12))]
    names = ["c1", "c2", "c3"][:pick.randint(0, 3)]
    cycles = [
        _cycle(name, pick.choice([WAITING, FINISHED]), initial_content=pick.choice(["", "글 n0"]),
               installer_done_log_id=pick.choice([None, "n1", "n2"]), origin=pick.choice([None, None, "LEGACY_BRIDGE"]))
        for name in names]
    date = pick.choice(["", "2026-12-09", "2026-12-15", "2026-12-21"])
    return _order(log, cycles, pick.choice([*names, "c9"]), schedule={"as_visit": {"date": date}},
                  content=pick.choice(["", "문 처짐", "글 n0"]))


@pytest.mark.parametrize("seed", range(8))
def test_mixed_orders_are_the_same(seed):
    pick = random.Random(seed)
    for _ in range(60):
        _same(_mixed_order(pick))
