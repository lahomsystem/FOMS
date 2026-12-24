"""재시공 출고 PC · 정산 화면 계약 — 설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §출고 · §정산.

사장님 결정: 정산은 "확인 필요 없이 > 기사들 정산 내역 리스트에 다 띄워 놓고 그 리스트에서 한번에 보는게" ·
"목록에서 그때마다 정하기". 고정하는 것: 정하기 전 재방문 줄은 합계 · 실지급액에서 빠진다 · 정한 뒤에는 정산 합계 ·
기사님 명세서 · 엑셀 합계에 든다 · 처음 시공비 · 처음 시공자는 그대로 · 스위치가 꺼지면 재시공 줄이 아예 없다.
출고는 "맨 위 재시공 묶음" — 그날 표에 재시공 방문 줄이 뜬다. 이름 · 주소 · 단가는 모두 꾸민 것.
"""
from __future__ import annotations

import io
import zipfile
from pathlib import Path
from types import SimpleNamespace
from xml.etree import ElementTree as ET

import pytest

from foms.services.installer_pay import month_view as mv
from foms.services.installer_pay.export import build_export
from foms.services.installer_pay.order_input import order_from_structured
from foms.services.orders import remake_state as rs
from foms.web import installer_pay as web
from tests.domains._installer_pay_support import D, M, calc, person

RV_DAY = "2026-12-20"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def switch_on(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "true")


def _sd(amount=None):
    pay = {} if amount is None else {"amount": amount}
    return {"items": [{"uid": "a", "product_name": "붙박이장", "construction_date": D, "u": 4}],
            "shipment": {"construction_date": D, "construction_workers": ["이이"], "main_installers": ["김일"]},
            "remake": {"current_cycle_id": "c1", "cycles": [
                {"cycle_id": "c1", "no": 1, "status": rs.MADE, "items": [{"name": "붙박이장 2번"}],
                 "visit": {"date": RV_DAY, "workers": ["이이"]}, "pay": pay}]}}


def _people(amount=None):
    order = order_from_structured(1, _sd(amount), status="CONSTRUCTION", units_of=lambda item: item.get("u", 4),
                                  workers_of=lambda item: (["김일"], False))
    c = calc([order])
    return c, mv._people_rows(c.lines, c.days, c.people)


def _who(people, name):
    return next(p for p in people if p["worker"] == name)


def _sheet(people, name):
    zf = zipfile.ZipFile(io.BytesIO(build_export({"month": M, "closed": False, "people": people})))
    wb = ET.fromstring(zf.read("xl/workbook.xml"))
    names = [s.get("name") for s in wb.find("m:sheets", NS)]
    root = ET.fromstring(zf.read(f"xl/worksheets/sheet{names.index(name) + 1}.xml"))
    rows = []
    for row in root.find("m:sheetData", NS):
        cells: list = []
        for c in row:
            col = ord(c.get("r").rstrip("0123456789")) - 65
            cells += [None] * (col + 1 - len(cells))
            if c.get("t") == "inlineStr":
                cells[col] = "".join(t.text or "" for t in c.iter(f"{{{NS['m']}}}t"))
            elif c.find("m:v", NS) is not None:
                cells[col] = float(c.find("m:v", NS).text)
        rows.append(cells)
    return rows


def _statement(p):
    gross = int(p["total"])
    row = SimpleNamespace(lines=p, gross=gross, net=gross, tax_type="NONE", tax_income=0, tax_local=0, vat=0,
                          status="CLOSED", closed_at=None, paid_at=None)
    return web._statement_view(row)


# ── 정산 ─────────────────────────────────────────────────
def test_undecided_line_is_listed_but_left_out_of_totals(switch_on):
    _c, people = _people()
    lee = _who(people, "이이")
    rv = [r for d in lee["days"] for r in d.get("remake_lines") or []]
    assert [(r["day"], r["decided"], r["amount"], r["items"]) for r in rv] == [(RV_DAY, False, 0, ["붙박이장 2번"])]
    assert lee["construction"] == 0
    rows = _sheet(people, "이이")
    line = next(r for r in rows if r and r[0] == "재시공")
    assert line[6] is None and "금액 정하기 전(합계 제외)" in line[7] and "확인 필요" not in line[7]
    assert next(r for r in rows if r and r[0] == "시공비 합")[6] in (None, 0.0)
    assert all(x["name"] != "재시공" for d in lee["days"] for x in (web._day_view(d) or {}).get("rows", []))


def test_decided_amount_reaches_web_statement_and_excel_totals(switch_on):
    c0, before = _people()
    c, people = _people(amount=70_000)
    lee = _who(people, "이이")
    assert lee["construction"] == _who(before, "이이")["construction"] + 70_000
    assert lee["total"] == _who(before, "이이")["total"] + 70_000
    rows = _sheet(people, "이이")
    line = next(r for r in rows if r and r[0] == "재시공")
    assert line[6] == 70_000.0 and line[3] == "붙박이장 2번"
    assert next(r for r in rows if r and r[0] == "합계")[6] == float(lee["total"])
    view = _statement(lee)
    assert {"name": "재시공", "won": "70,000원"} in view["summary"]
    assert next(s for s in view["summary"] if s["name"] == "시공비")["won"] in ("0원", "-", "0")
    day = next(web._day_view(d) for d in lee["days"] if d["day"] == RV_DAY)
    assert any(x["name"] == "재시공" and "70,000" in x["won"] for x in day["rows"])


def test_first_installer_pay_untouched(switch_on):
    c0, before = _people()
    c, after = _people(amount=70_000)
    assert person(c, "김일").construction == person(c0, "김일").construction > 0
    assert _who(after, "김일")["total"] == _who(before, "김일")["total"]
    assert [(ln.worker, ln.day) for ln in c.lines.product_lines] == [("김일", D)]


def test_switch_off_means_no_remake_line(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "false")
    c, people = _people(amount=70_000)
    assert c.lines.remake_lines == []
    assert all(not d.get("remake_lines") for p in people for d in p["days"])


def _sd_first(first_day=None, opened="2026-12-18T01:00:00", visit=True):
    sd = _sd(70_000)
    c = sd["remake"]["cycles"][0]
    c["opened_at"] = opened
    c["reason"] = "make"
    c["note"] = "문짝 폭을 잘못 재서 다시 만듦"
    c["first_installers"] = {"workers": ["김일"], **({"day": first_day} if first_day else {})}
    if not visit:
        c["visit"] = {}
    return sd


def _rv(sd):
    from foms.services.installer_pay.remake_lines import remake_visits_from
    return remake_visits_from(sd, ())


def test_first_day_is_first_work_day_not_register_day(switch_on):
    assert _rv(_sd_first("2026-12-10"))[0].first_day == "2026-12-10"
    # 회차에 날이 없으면 주문 시공일(출고 칸 시공 날짜)
    assert _rv(_sd_first())[0].first_day == D
    assert _rv(_sd_first())[0].first_day != "2026-12-18"
    assert remake_visits_from_dates(_sd_first(), ["2026-12-03"]) == "2026-12-03"


def remake_visits_from_dates(sd, dates):
    from foms.services.installer_pay.remake_lines import remake_visits_from
    return remake_visits_from(sd, dates)[0].first_day


def test_register_writes_first_work_day_on_cycle():
    src = (ROOT / "foms/services/orders/remake_service.py").read_text(encoding="utf-8")
    assert '"day": min(order_construction_dates(sd)' in src


def test_reason_reaches_remake_line_and_screen_shows_it(switch_on):
    assert _rv(_sd_first("2026-12-10"))[0].reason == "문짝 폭을 잘못 재서 다시 만듦"
    js = (ROOT / "static/js/settlement/installer-pay-detail-remake.js").read_text(encoding="utf-8")
    assert "'까닭 ' + l.reason" in js and "s-ipp-small s-ipp-rmk-why" in js


def test_open_cycle_without_visit_day_is_listed_for_first_line_chip(switch_on):
    from foms.services.installer_pay.remake_lines import remake_open_info
    assert remake_open_info(_sd_first(visit=False))["remake_open"][0]["items"] == ["붙박이장 2번"]
    assert remake_open_info(_sd_first("2026-12-10")) == {}
    js = (ROOT / "static/js/settlement/installer-pay-detail-remake.js").read_text(encoding="utf-8")
    assert "'재시공 접수 · '" in js and "' 재시공 · '" in js and "s-ipp-chg" in js


def test_pay_head_chip_scrolls_to_first_open_line():
    js = (ROOT / "static/js/settlement/installer-pay-detail-remake.js").read_text(encoding="utf-8")
    assert "'재시공 금액 정하기 ' + open + '건'" in js and "scrollIntoView" in js and "data-remake-open" in js


# ── 화면 자산 ───────────────────────────────────────────────
def test_pay_screen_loads_remake_script_and_css():
    body = (ROOT / "templates/cs/partials/settlement_dashboard_body.html").read_text(encoding="utf-8")
    assert "js/settlement/installer-pay-detail-remake.js" in body
    assert "css/settlement/settlement-installer-pay-remake.css" in body
    js = (ROOT / "static/js/settlement/installer-pay-detail-remake.js").read_text(encoding="utf-8")
    assert "/api/installer-pay/remake-line" in js and "정하기" in js


# ── 출고 PC: 맨 위 재시공 묶음 ──────────────────────────────
from foms.services.shipment import remake_board as rb  # noqa: E402


def _ship_order(visit=None, status=rs.MAKING, dates=()):
    cycle = {"cycle_id": "c1", "no": 1, "status": status,
             "items": [{"uid": "u2", "name": "붙박이장 2번"}],
             "first_installers": {"workers": ["김일"]}, "visit": visit or {}}
    sd = {"remake": {"current_cycle_id": "c1", "cycles": [cycle]}}
    sched = [SimpleNamespace(kind=rb.KIND, date=d) for d in dates]
    return SimpleNamespace(id=7, customer_name="OOO", structured_data=sd, schedule_dates=sched)


def test_board_row_shows_factory_state_and_first_installer(switch_on):
    row = rb._row(_ship_order(), ["이이", "김일"])
    assert row["status_text"] == "만드는 중" and row["items_text"] == "붙박이장 2번"
    assert row["date_text"] == "" and row["chosen"] == ["김일"]
    assert row["pills"] == ["김일", "이이"]
    row = rb._row(_ship_order({"date": RV_DAY, "time": "오전", "workers": ["이이"]}), ["김일"])
    assert row["when"] == "2026-12-20 (일) 오전" and row["date_text"] == "12/20"
    assert row["workers_text"] == "이이" and row["pills"] == ["김일", "이이"]
    assert row["date"] == RV_DAY and row["time"] == "오전" and row["times"] == ("오전", "오후")


def test_board_row_shows_reason_and_note(switch_on):
    """시안 A(2026-12-19): 줄마다 재시공 이유 딱지와 기사님 메모 — 공장이 다시 정한 이유가 먼저."""
    order = _ship_order({"date": RV_DAY, "time": "오후 2시"})
    cycle = order.structured_data["remake"]["cycles"][0]
    cycle.update(reason="measure", note="천장 높이 모자람")
    row = rb._row(order, [])
    assert (row["reason"], row["reason_text"], row["note"]) == ("measure", "실측 잘못", "천장 높이 모자람")
    assert row["times"] == ("오전", "오후", "오후 2시")
    cycle["decided_reason"] = "make"
    assert rb._row(order, [])["reason_text"] == "제작 잘못"
    cycle.update(reason="", decided_reason=None)
    assert rb._row(order, [])["reason"] == "unknown"


def test_day_table_row_gets_remake_visit_text(switch_on):
    order = _ship_order(dates=(RV_DAY,))
    rb.attach_remake_visit_text([order], target_date=RV_DAY)
    assert order.schedule_as_visit_text == "재시공 방문"
    order = _ship_order(dates=(RV_DAY,))
    rb.attach_remake_visit_text([order], date_from="2026-12-14", date_to="2026-12-21")
    assert order.schedule_as_visit_text == "재시공 방문 12/20"
    other = _ship_order(dates=(RV_DAY,))
    rb.attach_remake_visit_text([other], target_date="2026-12-19")
    assert not hasattr(other, "schedule_as_visit_text")


def test_board_and_day_table_silent_when_switch_off(monkeypatch):
    monkeypatch.setenv(rs.FLAG, "false")
    assert rb.build_remake_board(None, ["김일"]) is None
    assert rb.remake_visit_dates(_ship_order(dates=(RV_DAY,))) == set()
    assert str(rb.kind_condition(None)) == "false"


def test_shipment_screen_includes_board_once():
    main = (ROOT / "templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    assert main.count("shipment/partials/remake_board.html") == 1
    board = (ROOT / "templates/shipment/partials/remake_board.html").read_text(encoding="utf-8")
    assert "{% if rb %}" in board and "재방문 잡기" in board and "data-foms-run-once" in board
    js = (ROOT / "static/js/shipment/shipment-remake.js").read_text(encoding="utf-8")
    assert "/remake/visit" in js and "data.success" in js and "catch" in js
    assert 'type="date"' in board and "data-rmk-time" in board and "ship-rmk__rsn--{{ r.reason }}" in board
    assert "data-rmk-panel" not in board  # 오른쪽 판은 없앴다(화면 절반을 가림)
