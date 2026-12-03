"""별도 시공 ③ 단계 화면(설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §8.1 '이름판' · '세부 창' · §11).

- 이름판 자료(data-ship-people): 별도 상자 이름에 ``sep``(종류 열쇠) · 맨 끝 · 그날 줄 없는 이름도 0건. 시공 탭 · 협력사 출고 탭이
  부르는 모양(separate 끔)은 지금 그대로. AS 줄 이름판엔 별도 묶음이 없다(tablet-ship-assign-sep.js — node 로 돌려 본다).
- 세부 창(/erp/shipment/tablet-sheet/<id>): 같이 든 주문일 때만 품목마다 [별도 시공] 켜기, 출고 편집 권한이 없으면 켠 품목에 배지만,
  제목 "품목 2개 · 자수 16.0 (우리 9.0 · 별도 7.0)" · 아래 "남은 자수에서 빼는 자수: 9.0자 (우리 품목만)".
- [이미지 저장] 그림: 안내 글('품목 표시 필요' · '설정에 없는 이름')에 빼는 표식(data-ship-img-skip), 종류 배지는 그대로.
- 새 JS 300줄 아래 · 출고 CHAIN 에 핀을 붙여 싣는다.
"""
from __future__ import annotations

import datetime
import itertools
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from foms.services.shipment.tablet_day_sheet import build_tablet_day_sheet
from models import Order, OrderScheduleDate, SystemSetting, User

ROOT = Path(__file__).resolve().parents[2]
SEP_JS = ROOT / "static/js/shipment/tablet-ship-assign-sep.js"
ITEMS_JS = ROOT / "static/js/shipment/ship-sep-items.js"
ASSIGN_JS = ROOT / "static/js/shipment/tablet-ship-assign.js"
PC_SHEET_JS = ROOT / "static/js/shipment/pc-ship-sheet.js"
ENTRY_JS = ROOT / "static/js/shipment/shipment-entry.js"
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
_seq = itertools.count(1)
UID_OUR = "00000000-0000-4000-8000-0000000000a1"
UID_SEP = "00000000-0000-4000-8000-0000000000b2"
UID_LATER = "00000000-0000-4000-8000-0000000000d4"
SETTINGS = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 20, "off_dates": []},
                             {"name": "가짜우리B", "capacity": 20, "off_dates": []}],
    "as_technicians": ["가짜AS기사"],
    "separate_installers": [{"name": "가짜부산지사", "kind": "partner"}, {"name": "가짜행거외주", "kind": "outsource"},
                            {"name": "가짜빈외주", "kind": "outsource"}],
}


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _item(width: str, uid: str | None = None, **extra) -> dict:
    it = {"product_name": "가짜장", "spec_width": width, "quantity": 1, **extra}
    if uid:
        it["uid"] = uid
    return it


def _order(customer: str, *, workers: list[str], items: list[dict] | None = None, marks: list[str] | None = None,
           as_visit: str | None = None, status: str = "CONSTRUCTION") -> int:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    cons = None if as_visit else _d(1)
    schedule = {"construction": {"date": cons, "time": "오전"}} if cons else {"as_visit": {"date": as_visit, "type": "AS"}}
    shipment: dict = {"construction_workers": workers}
    if marks is not None:
        shipment["separate_items"] = marks
    sd = {"parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer}, "orderer": {"name": "가짜대리점"}},
          "workflow": {"stage": "COMPLETED" if as_visit else "CONSTRUCTION"},
          "items": items if items is not None else [_item("2700")],
          "site": {"address_full": "가짜시 가짜구 별도로 9"}, "schedule": schedule, "shipment": shipment}
    order = Order(received_date=_d(), customer_name=customer, phone="010-0000-0000", address="가짜시 가짜구 별도로 9",
                  product="가짜장", status=status, manager_name="가짜영업", is_erp_order=True, structured_data=sd,
                  erp_stage_code=sd["workflow"]["stage"])
    db_session.add(order)
    db_session.flush()
    kind, day = ("as_visit", as_visit) if as_visit else ("construction", cons)
    if not db_session.query(OrderScheduleDate).filter_by(order_id=order.id, kind=kind).count():
        db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _mixed(**kw) -> int:
    kw.setdefault("items", [_item("2700", UID_OUR), _item("2100", UID_SEP)])
    return _order("가짜같이", workers=["가짜우리A", "가짜행거외주"], **kw)


def _login(client, monkeypatch=None, *, team: str = "SHIPMENT", role: str = "STAFF", tablet: bool = False) -> None:
    n = next(_seq)
    user = User(username=f"sepscreen_{n}", password=generate_password_hash("x"), role=role, team=team,
                name=f"가짜직원{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    if tablet:
        monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role


def _sheet(client, oid: int) -> str:
    res = client.get(f"/erp/shipment/tablet-sheet/{oid}?date={_d(1)}")
    assert res.status_code == 200
    return res.get_data(as_text=True)


# ── 이름판 자료 ─────────────────────────────────────────────────────────────────

def test_name_picker_data_marks_separate_names_last_with_zero_count(app, client, monkeypatch) -> None:
    _order("가짜우리줄", workers=["가짜우리A"])
    _order("가짜협력사줄", workers=["가짜부산지사"])
    _mixed()
    _login(client, monkeypatch, tablet=True)  # 한 응답에 PC 표 감싸개 · 태블릿 하루치 출고표 둘 다
    html = client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)
    blobs = re.findall(r"data-ship-people='([^']*)'", html)
    assert len(blobs) == 2 and blobs[0] == blobs[1]
    people = json.loads(blobs[0])
    sep = [p for p in people if "sep" in p]
    assert [(p["name"], p["sep"], p["count"]) for p in sep] == [
        ("가짜부산지사", "partner", 1), ("가짜행거외주", "outsource", 1), ("가짜빈외주", "outsource", 0)]
    assert people[-3:] == sep  # 설정 차례로 맨 끝
    assert all(p["units"] == 0 for p in sep) and all(isinstance(p["color_index"], int) for p in sep)
    ours = {p["name"]: p for p in people if "sep" not in p}
    assert {"가짜우리A", "가짜우리B", "가짜AS기사"} <= set(ours) and ours["가짜AS기사"].get("as_tech") is True
    # 9 + 같이 든 주문 16(표시가 없으면 전부 우리 자수 — 답 §2.1-3, 별도 이름과 나누지 않는다)
    assert ours["가짜우리A"]["count"] == 2 and ours["가짜우리A"]["units"] == 25.0


def test_construction_and_partner_tabs_day_sheet_shape_is_unchanged(app) -> None:
    """시공 탭 · 협력사 출고 탭은 separate 를 안 켠다 — 별도 상자를 넘겨도 sep 표식 · 0건 이름이 안 생긴다."""
    oid = _order("가짜협력사줄", workers=["가짜부산지사"])
    orders = [db_session.get(Order, oid)]
    plain = build_tablet_day_sheet(orders, SETTINGS["construction_workers"], _d(1))
    same = build_tablet_day_sheet(orders, SETTINGS["construction_workers"], _d(1),
                                  separate_installers=SETTINGS["separate_installers"])
    assert plain["people"] == same["people"] and all("sep" not in p for p in plain["people"])
    assert [p["name"] for p in plain["people"]] == ["가짜우리A", "가짜우리B", "가짜부산지사"]


def _run_sep_js(expr: str, data: object) -> object:
    script = ("const vm = require('vm'); const fs = require('fs');"
              "const ctx = {window: {}, document: {getElementById: () => null}};"
              f"vm.runInNewContext(fs.readFileSync({json.dumps(str(SEP_JS))}, 'utf8'), ctx);"
              f"const s = ctx.window.FomsShipAssignSep; const data = {json.dumps(data, ensure_ascii=False)};"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(out.stdout)


@NODE
def test_name_picker_separate_group_hidden_on_as_rows_and_orders_ours_first() -> None:
    people = [{"name": "가짜우리A", "count": 2, "color_index": 1}, {"name": "가짜부산지사", "count": 1, "sep": "partner", "color_index": 4},
              {"name": "가짜빈외주", "count": 0, "sep": "outsource", "color_index": 5}]
    shipping, as_row, empty = _run_sep_js("[s.groupHtml(data, ['가짜부산지사'], false), s.groupHtml(data, [], true),"
                                          " s.groupHtml(data.slice(0, 1), [], false)]", people)
    assert "별도 시공 <small>고르면 출고 건수에서 빠져요</small>" in shipping
    assert '<span class="ship-sep-kb" data-sep-kind="partner">협력사 시공</span><small>1건</small>' in shipping
    assert '<span class="ship-sep-kb" data-sep-kind="outsource">외주 시공</span><small>0건</small>' in shipping
    assert 'class="foms-ship-names__nb foms-ship-names__nb--sep is-on" data-ship-name="가짜부산지사"' in shipping
    assert "가짜우리A" not in shipping and as_row == "" and empty == ""
    main = _run_sep_js("[data.map(p => s.inMain(p, [], false)), data.map(p => s.inMain(p, ['가짜부산지사'], true))]", people)
    assert main == [[True, False, False], [True, True, False]]  # AS 줄은 이미 든 별도 이름만 우리 판에 남긴다
    ordered = _run_sep_js("s.order(['가짜부산지사', '가짜우리A', '직접쓴이름', '가짜빈외주'], data)", people)
    assert ordered == ["가짜우리A", "직접쓴이름", "가짜부산지사", "가짜빈외주"]


# ── 세부 창 ────────────────────────────────────────────────────────────────────

def test_sheet_mixed_order_editor_sees_toggles_title_and_sum(app, client) -> None:
    oid = _mixed(marks=[UID_SEP])
    _login(client)
    html = _sheet(client, oid)
    assert '<span data-ship-sep-split> (우리 9.0 · 별도 7.0)</span>' in html and "품목 2개 · 자수 16.0<span" in html
    assert "남은 자수에서 빼는 자수: 9.0자 (우리 품목만)" in html
    boxes = re.findall(r'<input type="checkbox" data-ship-sep-item value="([^"]+)" data-units="([^"]+)"( checked)?>별도 시공', html)
    assert boxes == [(UID_OUR, "9.0", ""), (UID_SEP, "7.0", " checked")]
    kinds = re.findall(r'<span class="ship-sep-item__kinds" data-ship-sep-kinds( hidden)?>(.*?)</span></span>', html)
    assert kinds == [(" hidden", '<span class="ship-sep-kb" data-sep-kind="outsource">외주 시공'),
                     ("", '<span class="ship-sep-kb" data-sep-kind="outsource">외주 시공')]
    assert "data-ship-sep-items data-units=\"16.0\" data-ship-sep-keep='[]'" in html
    assert ">load<" not in html and ">outsource<" not in html


def test_sheet_without_marks_old_item_and_other_day_mark(app, client) -> None:
    """표시 없음 = 제목 꼬리 없음 · "16.0자" · uid 없는 옛 품목은 idx 참조, 다른 날 품목의 표시는 keep 으로 싣는다."""
    later = _item("1500", UID_LATER, construction_date=_d(5))
    oid = _mixed(items=[_item("2700", UID_OUR), _item("2100"), later], marks=[UID_LATER])
    _login(client)
    html = _sheet(client, oid)
    assert "품목 2개 · 자수 16.0<span data-ship-sep-split></span>" in html
    assert "남은 자수에서 빼는 자수: 16.0자</p>" in html
    assert re.findall(r'data-ship-sep-item value="([^"]+)"', html) == [UID_OUR, "idx:1"]
    assert f"data-ship-sep-keep='[\"{UID_LATER}\"]'" in html


def test_sheet_without_edit_right_shows_badge_only_on_marked_items(app, client) -> None:
    oid = _mixed(marks=[UID_SEP])
    _login(client, team="SALES")
    html = _sheet(client, oid)
    assert "data-ship-sep-item" not in html and "data-ship-sep-items" not in html and "<input" not in html
    assert html.count('<span class="ship-sep-item__kinds" data-ship-sep-kinds>') == 1 and "data-ship-sep-kinds hidden" not in html
    assert "(우리 9.0 · 별도 7.0)" in html and "남은 자수에서 빼는 자수: 9.0자 (우리 품목만)" in html


@pytest.mark.parametrize("kind", ["ours_only", "separate_only", "as_row"])
def test_sheet_has_no_toggles_unless_order_is_mixed(app, client, kind) -> None:
    if kind == "ours_only":
        oid = _order("가짜우리만", workers=["가짜우리A", "가짜우리B"], items=[_item("2700", UID_OUR), _item("2100", UID_SEP)])
    elif kind == "separate_only":
        oid = _order("가짜외주만", workers=["가짜행거외주"], items=[_item("2700", UID_OUR)])
    else:
        oid = _order("가짜AS같이", workers=["가짜우리A", "가짜행거외주"], as_visit=_d(1), status="AS_RECEIVED")
    _login(client)
    html = _sheet(client, oid)
    assert "ship-sep-item" not in html and "data-ship-sep-sum" not in html and "남은 자수에서 빼는 자수" not in html


# ── 이미지 저장 표식 ────────────────────────────────────────────────────────────

def test_image_export_skips_internal_notes_but_keeps_kind_badges(app, client) -> None:
    oid = _mixed()  # 표시 없음 → '품목 표시 필요'
    unknown = _order("가짜모름", workers=["처음보는가짜"])
    _login(client)
    html = client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)
    marks = html[html.index(f'id="shipment-row-{oid}"'):]
    marks = marks[marks.index("data-ship-sep-marks>"):marks.index("</div>", marks.index("data-ship-sep-marks>"))]
    assert '<span class="ship-sep-note ship-sep-note--marks" data-ship-img-skip>품목 표시 필요</span>' in marks
    assert '<span class="ship-sep-kb" data-sep-kind="outsource">외주 시공</span>' in marks  # 종류 글은 그림에 남는다
    row = html[html.index(f'id="shipment-row-{unknown}"'):]
    assert 'title="처음보는가짜" data-ship-img-skip>설정에 없는 이름</span>' in row[:row.index("</tr>")]
    export = (ROOT / "static/js/shipment/image-export.js").read_text(encoding="utf-8")
    skip = re.search(r"var SKIP_SELECTOR = (.*?);", export, flags=re.S).group(1)
    assert "[data-ship-img-skip]" in skip and "ship-sep-kb" not in skip and "ship-sep-load" not in skip


# ── 자산 · 핀 ──────────────────────────────────────────────────────────────────

def test_new_js_files_stay_small_and_follow_js_rules() -> None:
    for path in (SEP_JS, ITEMS_JS, ASSIGN_JS, PC_SHEET_JS):
        src = path.read_text(encoding="utf-8")
        assert len(src.splitlines()) <= 300, path.name
        assert "jQuery" not in src and not re.search(r"\$\(", src), path.name
    items = ITEMS_JS.read_text(encoding="utf-8")
    assert "별도 시공 품목을 저장하지 못했어요. 화면을 새로 고친 뒤 다시 해 주세요." in items
    assert ".catch(" in items and "result.data.success" in items and "separate_items" in items
    assert "FomsShipSepItems.collect(body())" in PC_SHEET_JS.read_text(encoding="utf-8")
    assert "FomsShipAssignSep.order(names, people)" in ASSIGN_JS.read_text(encoding="utf-8")


def test_entry_chain_loads_new_files_with_pins_in_order() -> None:
    entry = ENTRY_JS.read_text(encoding="utf-8")
    pins = dict(re.findall(r"'/static/js/shipment/([a-z-]+\.js)\?v=(\d{8}[a-z])'", entry))
    assert pins["tablet-ship-assign-sep.js"] == pins["tablet-ship-assign.js"] == "20261203b"
    assert pins["ship-sep-items.js"] == "20261203b"
    assert pins["pc-ship-sheet.js"] == "20261203x"  # 12-03 x: PC 세부 창 face=pc(출고 준비 칸 — test_shipment_pc_ready_column)
    assert entry.index("tablet-ship-assign-sep.js") < entry.index("tablet-ship-assign.js?")
    assert entry.index("ship-sep-items.js") < entry.index("pc-ship-sheet.js")
    scripts = (ROOT / "templates/shipment/partials/dashboard_scripts.html").read_text(encoding="utf-8")
    assert "shipment-entry.js') }}?v=20261203y" in scripts and "SHIP_JS_V = '20261203x'" in entry
