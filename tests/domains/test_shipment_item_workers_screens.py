"""제품별 시공자 ② 화면(설계서 docs/specs/2026-12-04-per-item-installer_SPEC.md §8 · §9 ② · §11 screens).

- PC 표: 그날 품목이 둘 이상인 줄만 시공자 칸이 품목 줄마다 단추(위 품목과 같으면 이어진 칸 · 빈 품목 '＋ 시공자' · 외주 종류 배지),
  이름판 자료 data-items 는 그날 품목만(§2.3-6). 품목 하나인 줄 · AS 줄은 지금 단추 그대로.
- 태블릿 표: 사람이 갈린 주문만 펼친다(is-items), 접힌 줄은 data-items 만 싣는다. 그날 안 보이는 품목이 있는 주문은 칸에 품목 참조.
- '시공자 없음' 위 줄 · 틈 줄 · 태블릿 묶음 글 = 이름 없는 주문 + 빈 품목이 있는 주문, "1건은 ○○ 묶음에"(§2.3-4 · §8.7).
- 묶음 머리 = 그 사람 몫(이름판 숫자) · "1건은 ○○ 묶음에"(답 5).
- 세부 창: [별도 시공] 켜기 없음 · 품목마다 시공자(종류 배지 · '미정') · '품목마다 달라요(위 품목 칸)'.
- 주문서 · 실측 태블릿 · 폰 [출고 정보 수정] 시공자 칸 잠금 글(§2.3-10 답 글 그대로).
- 저장 API: separate_items 는 버린다 · uid 를 새로 단 옛 품목 참조 바뀜(item_refs).
- 이름판 고르기 규칙(node): 미리 체크 · 바꾸기/더하기 · 외주와 우리 시공자 한쪽만 · 체크 더하기.
견본 이름 · 주소는 지어낸 것.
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
from foms.services.shipment.writer import ALLOWED_SETTINGS_KEYS
from models import Order, OrderScheduleDate, SystemSetting, User

ROOT = Path(__file__).resolve().parents[2]
ITEMS_JS = ROOT / "static/js/shipment/ship-item-workers.js"
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
LOCK = "품목마다 다르게 정한 주문이에요. 출고표에서 고쳐 주세요"
_seq = itertools.count(1)
SETTINGS = {
    "construction_workers": [{"name": "가짜우리A", "capacity": 30, "off_dates": []},
                             {"name": "가짜우리B", "capacity": 30, "off_dates": []}],
    "separate_installers": [{"name": "가짜행거외주", "kind": "outsource"}],
}


def U(n: int) -> str:
    return f"00000000-0000-4000-8000-{n:012d}"


@pytest.fixture(autouse=True)
def _reset_cache(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    dc.reset_dashboard_cache_runtime_for_tests()
    yield
    dc.reset_dashboard_cache_runtime_for_tests()


def _d(n: int = 0) -> str:
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _item(width: str, uid: int | None = None, name: str = "가짜장", **extra) -> dict:
    it = {"product_name": f"{name}{width}", "spec_width": width, "quantity": 1, **extra}
    if uid is not None:
        it["uid"] = U(uid)
    return it


def _order(customer: str, workers: list[str], items: list[dict], split: dict | None = None,
           as_visit: bool = False) -> int:
    if not db_session.query(SystemSetting).filter_by(setting_key=ERP_SHIPMENT_SETTINGS_KEY).count():
        db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    shipment: dict = {"construction_workers": workers}
    if split is not None:
        shipment["item_workers"] = {U(k): v for k, v in split.items()}
    schedule = {"as_visit": {"date": _d(1), "type": "AS"}} if as_visit else {"construction": {"date": _d(1), "time": "오전"}}
    sd = {"parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer}, "orderer": {"name": "가짜대리점"}},
          "workflow": {"stage": "COMPLETED" if as_visit else "CONSTRUCTION"}, "items": items,
          "site": {"address_full": "가짜시 가짜구 품목로 1"}, "schedule": schedule, "shipment": shipment}
    order = Order(received_date=_d(), customer_name=customer, phone="02-0000-0000", address="가짜시 가짜구 품목로 1",
                  product="가짜장", status="AS_RECEIVED" if as_visit else "CONSTRUCTION", manager_name="가짜영업",
                  is_erp_order=True, structured_data=sd, erp_stage_code=sd["workflow"]["stage"])
    db_session.add(order)
    db_session.flush()
    kind = "as_visit" if as_visit else "construction"
    db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=_d(1), source="beta_schedule"))
    db_session.commit()
    return order.id


def _login(client, monkeypatch=None, *, team: str = "SHIPMENT", tablet: bool = False) -> User:
    n = next(_seq)
    user = User(username=f"iwscreen_{n}", password=generate_password_hash("x"), role="STAFF", team=team,
                name=f"가짜직원{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    if tablet:
        monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
        monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _day(client) -> str:
    dc.reset_dashboard_cache_runtime_for_tests()
    return client.get(f"/erp/shipment?date={_d(1)}").get_data(as_text=True)


def _pc_row(html: str, oid: int) -> str:
    row = html[html.index(f'id="shipment-row-{oid}"'):]
    return row[:row.index("</tr>")]


def _tab_row(html: str, oid: int) -> str:
    row = html[html.index(f'id="shipment-tgrid-row-{oid}"'):]
    return row[:row.index("</tr>")]


def _seed_day() -> dict[str, int]:
    """하루 견본 — 나눈 주문 · 같은 사람 품목 둘 · 빈 품목 · 품목 하나 · 다른 날 품목 · 이름 없는 주문 · 둘째 품목만 A."""
    return {
        "split": _order("가짜나눔", ["가짜우리A", "가짜행거외주"], [_item("2700", 1), _item("2100", 2), _item("1500", 3)],
                        split={1: ["가짜우리A"], 2: ["가짜우리A"], 3: ["가짜행거외주"]}),
        "same": _order("가짜같은", ["가짜우리B"], [_item("1800", 4), _item("600", 5, name="가짜화장대")]),
        "empty": _order("가짜빈품목", ["가짜우리A"], [_item("1200", 6), _item("900", 7)], split={6: ["가짜우리A"], 7: []}),
        "single": _order("가짜하나", ["가짜우리B"], [_item("2400", 8)]),
        "otherday": _order("가짜다른날", ["가짜우리B"], [_item("3000", 9), _item("1200", 10, construction_date=_d(5))]),
        "none": _order("가짜미정", [], [_item("1500", 11)]),
        "second": _order("가짜둘째", ["가짜우리B", "가짜우리A"], [_item("3000", 12), _item("1500", 13)],
                         split={12: ["가짜우리B"], 13: ["가짜우리A"]}),
    }


# ── PC 표 ──────────────────────────────────────────────────────────────────────

def test_pc_table_splits_worker_cell_per_item_only_for_multi_item_rows(app, client, monkeypatch) -> None:
    ids = _seed_day()
    _login(client, monkeypatch, tablet=True)
    html = _day(client)
    row = _pc_row(html, ids["split"])
    assert 'data-item-lines="3"' in html[html.index(f'id="shipment-row-{ids["split"]}"') - 600:][:1200]
    items = json.loads(re.search(r"data-items='([^']*)'", row).group(1))
    assert items == [[U(1), "가짜장2700", 9.0, ["가짜우리A"]], [U(2), "가짜장2100", 7.0, ["가짜우리A"]],
                     [U(3), "가짜장1500", 5.0, ["가짜행거외주"]]]
    btns = re.findall(r'<button type="button" class="ship-iw__btn([^"]*)" data-ship-worker-cell data-item-index="(\d)"', row)
    assert btns == [(" is-run", "0"), (" is-cont", "1"), ("", "2")]  # 둘째는 위 품목과 같아 이어진 칸
    assert '<span class="ship-iw__same">이 품목만 바꾸기</span>' in row
    assert '<span class="ship-sep-kb" data-sep-kind="outsource">외주 시공</span>' in row  # 외주 이름 옆 종류 배지
    assert 'title="가짜장2700"><span class="ship-iw-pn">가짜장2700</span>' in row  # 두 줄 말줄임 · 전체 이름은 title
    assert json.loads(re.search(r"data-ship-img-items='([^']*)'", row).group(1)) == ["가짜우리A", "가짜우리A", "가짜행거외주(외주 시공)"]
    # 품목 하나인 줄 · 같은 사람 품목 둘(그림은 지금 한 칸) — 품목 하나 줄은 지금 단추 그대로
    single = _pc_row(html, ids["single"])
    assert "data-items" not in single and "ship-iw" not in single and "data-item-ref" not in single
    assert 'class="shipment-wk-btn foms-tablet-shipgrid__wbtn' in single
    same = _pc_row(html, ids["same"])
    assert "data-ship-img-items" not in same and same.count("data-item-index") == 2


def test_pc_empty_item_shows_add_and_only_day_items_are_listed(app, client, monkeypatch) -> None:
    ids = _seed_day()
    _login(client, monkeypatch, tablet=True)
    html = _day(client)
    empty = _pc_row(html, ids["empty"])
    assert empty.count('<span class="foms-tablet-shipgrid__add">＋ 시공자</span>') == 1
    # 그날 품목이 하나뿐인 주문(다른 품목은 다른 날) — 칸 하나, 저장은 그 품목만(§2.3-6)
    other = _pc_row(html, ids["otherday"])
    assert "data-items" not in other and f'data-item-ref="{U(9)}"' in other


def test_sales_team_cannot_press_item_cells(app, client, monkeypatch) -> None:
    ids = _seed_day()
    _login(client, monkeypatch, team="SALES", tablet=True)
    html = _day(client)
    row = _pc_row(html, ids["split"])
    assert "data-ship-worker-cell" not in row and "data-items" not in row and "ship-iw__same" not in row
    assert row.count('class="ship-iw__btn') == 3 and row.count(" disabled>") >= 3


# ── 태블릿 표 ─────────────────────────────────────────────────────────────────

def test_tablet_expands_only_split_orders(app, client, monkeypatch) -> None:
    ids = _seed_day()
    _login(client, monkeypatch, tablet=True)
    html = _day(client)
    split = _tab_row(html, ids["split"])
    assert 'class="erp-main-row foms-tablet-shipgrid__row is-items"' in split
    assert split.count('<div class="ship-iw-line">') == 6  # 제품 셋 + 규격 셋
    assert '<span class="ship-iw__same">위와 같음 · 이 품목만 바꾸기</span>' in split
    same = _tab_row(html, ids["same"])
    assert "is-items" not in same and "가짜장1800 외 1" in same and "data-item-index" not in same
    assert json.loads(re.search(r"data-items='([^']*)'", same).group(1))[1][1] == "가짜화장대600"  # 누르면 그 자리에서 펼침
    assert f'data-item-ref="{U(9)}"' in _tab_row(html, ids["otherday"])


# ── '시공자 없음' · 묶음 머리 ─────────────────────────────────────────────────

def test_unassigned_counts_orders_with_empty_items_and_points_to_their_group(app, client, monkeypatch) -> None:
    _seed_day()
    _login(client, monkeypatch, tablet=True)
    html = _day(client)
    assert '<span class="foms-ship-pcbar__miss">시공자 없음 2</span>' in html  # 이름 없는 주문 1 + 빈 품목 주문 1
    assert "시공자 없음 2건 · 1건은 가짜우리A 묶음에</span>" in html  # PC 틈 줄
    assert '<div class="foms-tablet-shipgrid__lbl">시공자 없음 2건 · 1건은 가짜우리A 묶음에</div>' in html  # 태블릿 묶음 글


def test_group_head_uses_person_share_and_elsewhere(app, client, monkeypatch) -> None:
    _seed_day()
    _login(client, monkeypatch, tablet=True)
    html = _day(client)
    heads = re.findall(r'<span class="shipment-grp-team">시공 가짜우리A</span>\s*<span class="shipment-grp-sum">합계 ([\d.]+)자</span>'
                       r'\s*<span class="shipment-grp-count">(\d+)건</span>(\s*<span class="shipment-grp-other">([^<]*)</span>)?', html)
    # 가짜우리A = 나눈 주문 9 + 7 · 빈 품목 주문 4 · 둘째 품목 5(가짜우리B 묶음) = 25.0자, 3건
    assert heads and heads[0][:2] == ("25.0", "3") and heads[0][3] == "1건은 가짜우리B 묶음에"
    export = (ROOT / "static/js/shipment/image-export.js").read_text(encoding="utf-8")
    assert "'.shipment-grp-count', '.shipment-grp-other', '.shipment-grp-remain'" in export
    assert "data-ship-img-items" in export and "td.rowSpan = lines" in export


# ── 세부 창 ────────────────────────────────────────────────────────────────────

def test_sheet_has_no_separate_toggle_and_lists_item_workers(app, client) -> None:
    ids = _seed_day()
    _login(client)
    html = client.get(f"/erp/shipment/tablet-sheet/{ids['split']}?date={_d(1)}").get_data(as_text=True)
    assert "data-ship-sep-item" not in html and "ship-sep-tg" not in html
    assert "품목 3개 · 자수 21.0 (우리 16.0 · 별도 5.0)" in html
    assert "남은 자수에서 빼는 자수: 16.0자 (우리 품목만)" in html
    assert '<span class="ship-iw-sheet__who">가짜행거외주</span><span class="ship-sep-kb" data-sep-kind="outsource">외주 시공</span>' in html
    assert "품목마다 달라요(위 품목 칸)" in html
    empty = client.get(f"/erp/shipment/tablet-sheet/{ids['empty']}?date={_d(1)}").get_data(as_text=True)
    assert '<span class="ship-iw-sheet__miss">미정</span>' in empty and "남은 자수에서 빼는 자수" not in empty
    same = client.get(f"/erp/shipment/tablet-sheet/{ids['same']}?date={_d(1)}").get_data(as_text=True)
    assert "ship-iw-sheet" not in same and "품목마다 달라요" not in same and "가짜우리B" in same


# ── 주문서 · 폰 [출고 정보 수정] 잠금 ────────────────────────────────────────────

def test_order_form_and_phone_edit_lock_worker_field_with_answer_text() -> None:
    shared = (ROOT / "static/js/orders/erp-order-shared.js").read_text(encoding="utf-8")
    assert "function erpLockSplitWorkers(sd)" in shared and LOCK in shared and "el.readOnly = locked" in shared
    tmf = (ROOT / "static/js/foms/tablet-measure-form.js").read_text(encoding="utf-8")
    assert "readonly: constructionWorkersSplit()" in tmf and LOCK in tmf
    edit = (ROOT / "templates/shipment/partials/shipment_mobile_edit_sheet.html").read_text(encoding="utf-8")
    assert f"data-shipment-mobile-workers-lock hidden>{LOCK}</div>" in edit
    assert "trigger.dataset.itemSplit === '1'" in edit and "delete payload.construction_workers" in edit


def test_phone_sheet_edit_button_marks_split_orders(app, client, monkeypatch) -> None:
    from foms.web.shipment import dashboard as ship_dash

    ids = _seed_day()
    _login(client)
    monkeypatch.setattr(ship_dash, "is_ship_phone_v2_enabled", lambda _uid: True)
    split = client.get(f"/erp/shipment/tablet-sheet/{ids['split']}?date={_d(1)}&face=phone").get_data(as_text=True)
    single = client.get(f"/erp/shipment/tablet-sheet/{ids['single']}?date={_d(1)}&face=phone").get_data(as_text=True)
    assert 'data-item-split="1">출고 정보 수정</button>' in split
    assert "data-item-split" not in single and ">출고 정보 수정</button>" in single


# ── 저장 API ───────────────────────────────────────────────────────────────────

def _save(client, oid: int, body: dict):
    return client.post(f"/api/erp/shipment/update/{oid}", json=body, headers={"X-Requested-With": "XMLHttpRequest"})


def test_save_api_drops_separate_items_and_reports_new_refs(app, client) -> None:
    assert "separate_items" not in ALLOWED_SETTINGS_KEYS
    oid = _order("가짜옛품목", ["가짜우리A", "가짜행거외주"], [_item("2700"), _item("2100")])
    _login(client)
    res = _save(client, oid, {"separate_items": ["idx:1"]})  # 캐시에 남은 옛 세부 창이 보내도 버린다
    assert res.status_code == 200
    db_session.expire_all()
    assert "separate_items" not in db_session.get(Order, oid).structured_data["shipment"]
    res = _save(client, oid, {"item_workers": {"idx:1": ["가짜행거외주"]}})
    body = res.get_json()
    assert res.status_code == 200 and body["success"] is True
    db_session.expire_all()
    items = db_session.get(Order, oid).structured_data["items"]
    refs = body["data"]["item_refs"]
    assert refs == {"idx:0": items[0]["uid"], "idx:1": items[1]["uid"]}  # 화면이 같은 주문 칸의 참조를 고친다
    assert body["data"]["item_workers"] == {items[0]["uid"]: ["가짜우리A", "가짜행거외주"], items[1]["uid"]: ["가짜행거외주"]}
    # 대조군: 새 참조로 다시 저장하면 참조 바뀜이 없다
    res = _save(client, oid, {"item_workers": {items[0]["uid"]: ["가짜우리A"]}})
    assert res.status_code == 200 and "item_refs" not in res.get_json()["data"]


# ── 자산 · 핀 ──────────────────────────────────────────────────────────────────

def test_assets_pins_and_js_rules() -> None:
    entry = (ROOT / "static/js/shipment/shipment-entry.js").read_text(encoding="utf-8")
    pins = dict(re.findall(r"'/static/js/shipment/([a-z-]+\.js)\?v=(\d{8}[a-z])'", entry))
    assert pins["ship-item-workers.js"] == pins["tablet-ship-assign.js"] == "20261204a"
    assert entry.index("ship-item-workers.js") < entry.index("tablet-ship-assign.js?")
    assert "'/static/js/shipment/ship-sep-items.js" not in entry and not (ROOT / "static/js/shipment/ship-sep-items.js").exists()
    assert "SHIP_JS_V = '20261204a'" in entry
    scripts = (ROOT / "templates/shipment/partials/dashboard_scripts.html").read_text(encoding="utf-8")
    assert "shipment-entry.js') }}?v=20261203z" in scripts
    main = (ROOT / "templates/shipment/partials/dashboard_main.html").read_text(encoding="utf-8")
    for css, pin in (("tablet-day-sheet.css", "20261204b"), ("pc-card-table.css", "20261204b"), ("separate-install.css", "20261204a")):
        assert f"{css}') }}}}?v={pin}" in main, css
    for path in (ITEMS_JS, ROOT / "static/js/shipment/tablet-ship-assign.js"):
        src = path.read_text(encoding="utf-8")
        assert len(src.splitlines()) < 300 and "jQuery" not in src and not re.search(r"\$\(", src), path.name
    sep = (ROOT / "static/css/contexts/shipment/separate-install.css").read_text(encoding="utf-8")
    assert "max-height: calc(var(--iw-row) * 5 + 4px * 4 + 12px)" in sep  # 다섯 줄 넘으면 목록 안에서만 굴린다(§2.3-5)
    assert "overflow-y: auto" in sep[sep.index(".foms-ship-names .ship-iw-chks {"):][:400]
    assert "고르면 그 품목 자수가 빠져요" in (ROOT / "static/js/shipment/tablet-ship-assign-sep.js").read_text(encoding="utf-8")


def _rules(expr: str) -> object:
    script = ("const vm = require('vm'); const fs = require('fs'); const ctx = {window: {}, document: {}};"
              f"vm.runInNewContext(fs.readFileSync({json.dumps(str(ITEMS_JS))}, 'utf8'), ctx);"
              "const r = ctx.window.FomsShipItems.rules;"
              "const P = [{name: '가짜우리A'}, {name: '가짜우리B'}, {name: '가짜행거외주', sep: 'outsource'}, {name: '가짜부산', sep: 'partner'}];"
              "const it = (w) => w.map((who) => ({who: who, units: 1}));"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(out.stdout)


@NODE
def test_name_picker_rules_follow_owner_answers() -> None:
    # 미리 체크: 첫 칸 = 첫 품목 + 빈 품목 + 첫 칸과 같던 품목(답 6), 둘째부터 = 누른 품목만(§2.3-1)
    assert _rules("r.prechecked(it([['가짜우리A'], [], ['가짜우리A'], ['가짜우리B']]), 0)") == [0, 1, 2]
    assert _rules("r.prechecked(it([['가짜우리A'], [], ['가짜우리A']]), 2)") == [2]
    # 합쳐 보이던 칸 = 바로 위 품목과 같은 칸(첫 품목과 같은 칸이 아니다 — §2.3-2 목업과 다른 곳)
    assert _rules("[1, 2].map((i) => r.merged(it([['가짜우리A'], ['가짜우리B'], ['가짜우리B']]), i))") == [False, True]
    # 바꾸기 → 한 명 더 → 같이
    assert _rules("r.nextList(['가짜우리A'], '가짜우리B', true, P)") == ["가짜우리B"]
    assert _rules("r.nextList(['가짜우리B'], '가짜우리A', false, P)") == ["가짜우리B", "가짜우리A"]
    # 외주를 고르면 우리 시공자 빠짐 · 우리 시공자를 고르면 외주 빠짐(§2.3-8 · 승인 때 답) · 외주끼리는 같이
    assert _rules("r.nextList(['가짜우리A', '가짜우리B'], '가짜행거외주', false, P)") == ["가짜행거외주"]
    assert _rules("r.nextList(['가짜행거외주'], '가짜우리A', false, P)") == ["가짜우리A"]
    assert _rules("r.nextList(['가짜행거외주'], '가짜부산', false, P)") == ["가짜행거외주", "가짜부산"]
    assert _rules("r.nextList(['가짜우리A'], null, false, P)") == []
    # 체크를 더하면 누른 칸 이름이 바로 들어간다(§2.3-3) — 바꾸기 전 · 누른 칸을 뺀 때 · 이름이 없을 때는 안 넣는다
    st = "{items: it([['가짜우리A'], [], ['가짜우리B']]), i: 0, checked: [0, 1], replace: false}"
    assert _rules(f"r.onAdd({st}, 2)") == ["가짜우리A"]
    assert _rules(f"r.onAdd(Object.assign({st}, {{checked: [1]}}), 2)") is None
    assert _rules(f"r.onAdd(Object.assign({st}, {{replace: true}}), 2)") is None
