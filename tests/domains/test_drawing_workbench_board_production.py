"""도면 작업실 새 판(B4) — 사장님 결정(2026-12-16 질문 창 답 "준비됨 칸 빼고 '생산 넘어감' 칸 (추천)").

1. '생산 넘김 준비됨'(READY) 칸 · 칩을 없애고, READY 주문은 '최종 도면 기다림' 칸 맨 위에 '넘길 준비 됨' 표시로 선다.
   최종 도면 기다림 칩 숫자 = 그 칸 카드 수(READY 포함).
2. 마지막 칸 = '생산 넘어감'(st PRODUCTION) — '생산 중' 칸과 같은 모집단 가운데 시공일이 창 안인 주문. 생산 중 칩이 켜고 끈다.
3. 날짜 칸 숫자 = 아래 칸 합계, 시공일 지남 칸 · 내 일 셈에는 생산 넘어감을 넣지 않는다.
4. 서버는 생산 단계 주문을 시공일 창으로만 싣는다(필요한 칸만, SQL 한 번).

JS 셈은 node 로 data.js 를 직접 돌린다(양성 · 음성 대조군). 그리는 글은 소스에서 잠근다.
"""
from __future__ import annotations

import datetime
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.drawing_workbench_read_model import fetch_board_production_rows
from foms.web.drawing.workbench_board import (
    PRODUCTION_DAYS_AHEAD,
    PRODUCTION_DAYS_BEHIND,
    build_board_b4,
    production_board_row,
    production_window,
)
from models import Order, OrderConstructionAttempt, PartnerOrg
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache_runtime  # noqa: F401 — autouse fixture
from tests.support.rendered_contexts import captured as _captured
from tests.support.session_login import login_new_user

ROOT = Path(__file__).resolve().parents[2]
NODE_CHECK = ROOT / "tests/support/workbench_board_data_node_checks.js"
DATA_JS = "static/js/drawing/workbench-board-data.js"
RENDER_JS = "static/js/drawing/workbench-board-render.js"
ACTIONS_JS = "static/js/drawing/workbench-board-actions.js"
CSS = "static/css/contexts/drawing/workbench-board-b4.css"

META = {
    "today": "2026-12-16", "role": "DRAWING", "can_assign": True,
    "weekdays": ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18",
                 "2026-12-21", "2026-12-22", "2026-12-23", "2026-12-24", "2026-12-25"],
    "off_days": ["2026-12-19", "2026-12-20", "2026-12-25", "2026-12-26", "2026-12-27"],
}
_URLS = {"detail": "/erp/drawing-workbench/{id}", "production": "/erp/drawing-workbench?status=PRODUCTION",
         "list": "/erp/drawing-workbench?list=1"}


def _row(rid, st="IN_PROGRESS", day="2026-12-18", dl=None, **kw):
    base = {"id": rid, "c": f"고객{rid}", "sales": "", "dr": "김한비", "st": st, "as": 0, "day": day, "dl": dl or day,
            "late": False, "r": "", "f": 0, "u": 0, "chg": False, "pend": 0, "mine": False, "url": f"/x/{rid}"}
    base.update(kw)
    return base


def _run(rows, state=None):
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    payload = json.dumps({"rows": rows, "meta": META, "state": state or {}}, ensure_ascii=False)
    proc = subprocess.run([node, str(NODE_CHECK), payload], capture_output=True, text=True, encoding="utf-8",
                          timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


# ---- 1. 넘길 준비 됨은 최종 도면 기다림 칸 맨 위 ----
def test_ready_sits_on_top_of_final_wait_column():
    rows = [_row(1, "FINAL_WAIT", dl="2026-12-17", mine=True), _row(2, "READY", dl="2026-12-18"),
            _row(3, "FINAL_WAIT", dl="2026-12-18")]
    out = _run(rows, state={"day": "2026-12-18"})
    assert out["order"] == ["WAITING", "IN_PROGRESS", "RETURNED", "TRANSFERRED", "FINAL_WAIT", "PRODUCTION"]
    assert "READY" not in out["cols"]
    assert out["cols"]["FINAL_WAIT"] == [2, 1, 3]        # 넘길 준비 됨이 내 일 · 마감 빠른 줄보다 먼저
    assert out["counts"]["FINAL_WAIT"] == 3                # 칩 숫자 = 칸 카드 수(READY 포함)
    assert "READY" not in out["counts"]


def test_final_wait_column_without_ready_keeps_old_order():
    out = _run([_row(1, "FINAL_WAIT", dl="2026-12-18"), _row(3, "FINAL_WAIT", dl="2026-12-17", mine=True)],
               state={"day": "2026-12-18"})
    assert out["cols"]["FINAL_WAIT"] == [3, 1]             # 음성 대조군: READY 가 없으면 내 일 먼저 → 마감 순 그대로


def test_hiding_final_wait_also_hides_ready():
    out = _run([_row(1, "READY"), _row(2, "IN_PROGRESS")], state={"hide": {"FINAL_WAIT": True}, "day": "2026-12-18"})
    assert out["visibleIds"] == [2] and "FINAL_WAIT" not in out["cols"]


def test_ready_keeps_its_own_action_in_pane():
    data = _read(DATA_JS)
    assert "btn: '생산으로 넘기기', cls: 'rdy'" in data
    assert "READY: '최종 도면을 다 올렸어요. 생산으로 넘겨 주세요'" in data
    render = _read(RENDER_JS)
    assert "(r.st === 'READY' ? '<span class=\"tag t-rdy\">넘길 준비 됨</span>' : '')" in render
    css = _read(CSS)
    assert ".b4-root .t-rdy { background: var(--rdy-b); color: var(--rdy-t); }" in css   # 초록 계열 — 무채색 아님


# ---- 2. 생산 넘어감 칸 ----
def test_production_rows_fill_last_column_and_toggle_off():
    rows = [_row(1, "PRODUCTION"), _row(2, "WAITING")]
    out = _run(rows, state={"day": "2026-12-18"})
    assert out["cols"]["PRODUCTION"] == [1] and out["cols"]["WAITING"] == [2]
    off = _run(rows, state={"day": "2026-12-18", "hide": {"PRODUCTION": True}})
    assert "PRODUCTION" not in off["cols"] and off["tiles"]["2026-12-18"] == [2]   # 생산 중 칩으로 끄면 칸 · 날짜 숫자에서 빠진다


def test_production_rows_are_never_mine_and_never_selected_first():
    out = _run([_row(1, "PRODUCTION", dl="2026-12-16", mine=True), _row(2, "TRANSFERRED")], state={"day": "2026-12-18"})
    assert {r["id"]: r["mine"] for r in out["rows"]}[1] is False
    assert out["sel"] == 2                                 # 처음 고르는 카드는 도면팀 · 영업 일 쪽
    only = _run([_row(1, "PRODUCTION")], state={"day": "2026-12-18"})
    assert only["sel"] == 1                                # 음성 대조군: 생산 넘어감뿐이면 그 카드


def test_mine_filter_leaves_out_production():
    out = _run([_row(1, "PRODUCTION"), _row(2, "WAITING", dr="")], state={"mine": True})
    assert out["visibleIds"] == [2]


# ---- 3. 날짜 칸 숫자 = 아래 칸 합계 · 시공일 지남엔 넣지 않음 ----
_MIX = [
    _row(1, "WAITING", day="2026-12-17"), _row(2, "READY", day="2026-12-17"), _row(3, "PRODUCTION", day="2026-12-17"),
    _row(4, "FINAL_WAIT", day="2026-12-22"), _row(5, "PRODUCTION", day="2026-12-22"), _row(6, "TRANSFERRED", day="2026-12-20"),
    _row(7, "PRODUCTION", day="2026-12-19"), _row(8, "PRODUCTION", day="2027-01-20"), _row(9, "IN_PROGRESS", day=""),
    _row(10, "PRODUCTION", day="2026-12-14"), _row(11, "IN_PROGRESS", day="2026-12-14"),
]


@pytest.mark.parametrize("day", ["2026-12-14", "2026-12-17", "2026-12-22", "we0", "later", "none", "late"])
def test_tile_count_equals_column_sum(day):
    out = _run(_MIX, state={"day": day})
    tile = out["tiles"][day]
    assert sum(len(ids) for ids in out["cols"].values()) == len(tile)
    assert sorted(i for ids in out["cols"].values() for i in ids) == sorted(tile)


def test_tile_count_includes_production_rows():
    out = _run(_MIX, state={"day": "2026-12-17"})
    assert sorted(out["tiles"]["2026-12-17"]) == [1, 2, 3]
    assert sorted(out["tiles"]["we0"]) == [6, 7] and out["tiles"]["later"] == [8]


@pytest.mark.parametrize("key", ["cd", "dl"])
def test_late_tile_leaves_out_production(key):
    out = _run(_MIX, state={"key": key})
    assert 10 not in out["tiles"]["late"]
    assert 11 in out["tiles"]["late"]                      # 음성 대조군: 같은 날 도면팀 일은 시공일 지남 칸에


def test_first_day_skips_production_only_day():
    out = _run([_row(1, "PRODUCTION", day="2026-12-17"), _row(2, "WAITING", day="2026-12-22")])
    assert out["day"] == "2026-12-22"
    out = _run([_row(1, "WAITING", day="2026-12-17"), _row(2, "PRODUCTION", day="2026-12-17")])
    assert out["day"] == "2026-12-17"                      # 음성 대조군: 도면팀 일이 함께 있으면 그날


def test_tile_meta_tags_skip_production():
    render = _read(RENDER_JS)
    # 내 일 · 미확인 · 변경 셈은 줄 값(mine · free · u · chg)만 본다 — 생산 넘어감 줄은 서버가 모두 거짓 · 0 으로 싣는다.
    assert "list.forEach(function (r) { if (r.mine || r.free) mine++; if (r.u) unread++; if (r.chg) chg++; });" in render
    assert "return D.colOf(r) === st; }).length;" in render                         # 막대도 칸 기준


def test_production_card_and_pane_in_source():
    data = _read(DATA_JS)
    assert "PRODUCTION: { k: 'pro', label: '생산 넘어감', who: '생산 차례 · 도면팀 일 끝', team: false" in data
    render = _read(RENDER_JS)
    assert "(done ? ' done' : '')" in render
    for text in ("'<dt>생산 넘긴 날</dt><dd>'", "data-b4-prodonly>생산 중 주문만 보기</button>"):
        assert text in render, text
    # 12-20 옛 목록 없앰: 생산 중 모아 보기 · 찾기 Enter 가 옛 표(?status= · ?list=1&q=)로 가지 않는다.
    assert "생산 중 주문 모두 보기" not in render and "meta.production_url" not in render
    actions = _read(ACTIONS_JS)
    assert "Object.keys(D.ST).forEach(function (st) { S.hide[st] = st !== 'PRODUCTION'; });" in actions
    assert "list_url" not in actions and "input.blur();" in actions
    css = _read(CSS)
    rule = css.split(".b4-root .b4-card.done {", 1)[1].split("}", 1)[0]
    assert "opacity" not in rule and "color:" not in rule.replace("background", "")   # 흐린 바탕 · 글자 대비 그대로
    assert ".b4-root .b3-bar i.st-pro { background: var(--s); }" in css


# ---- 출고일 글(사장님 2026-12-16 "생산 탭 날짜에 맞추기") ----
_DAY_TEXT_JS = """
const fs = require('fs'); const vm = require('vm');
const win = { sessionStorage: { getItem() { return null; }, setItem() {} } };
const ctx = vm.createContext({ window: win, Date, Math, JSON, Object, Array, String, Number });
for (const f of ['workbench-board-data.js', 'workbench-board-render.js']) {
  vm.runInContext(fs.readFileSync('static/js/drawing/' + f, 'utf8'), ctx);
}
const D = win.FomsB4Data; const R = win.FomsB4Render;
const rows = D.prepare(JSON.parse(process.argv[1]), { role: 'DRAWING' });
console.log(JSON.stringify(rows.map((r) => ({ card: R.cdText(r), pane: R.dayDl(r) }))));
"""


def _day_texts(rows):
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, "-e", _DAY_TEXT_JS, json.dumps(rows, ensure_ascii=False)], capture_output=True,
                          text=True, encoding="utf-8", timeout=60, cwd=str(ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_ship_day_text_on_card_and_pane():
    load, wish, plain, as_row = _day_texts([
        _row(1, day="2026-12-17", sk="상차", bd="2026-12-23"), _row(2, day="2026-12-18", sk="희망일", bd=""),
        _row(3, day="2026-12-18", sk="", bd="2026-12-18"), _row(4, day="2026-12-18", sk="", bd="", **{"as": 1}),
    ])
    assert load["card"] == "상차 12/17(목) · 시공 12/23(수)"
    assert load["pane"] == "<dt>상차일</dt><dd>12/17(목)</dd><dt>시공일</dt><dd>12/23(수)</dd>"
    assert wish["card"] == "희망일 12/18(금)"
    assert wish["pane"] == "<dt>희망일</dt><dd>12/18(금)</dd><dt>시공일</dt><dd>미정</dd>"
    # 음성 대조군: 보통 주문 · AS 는 예전 글 그대로.
    assert plain["card"] == "시공 12/18(금)" and plain["pane"] == "<dt>시공일</dt><dd>12/18(금)</dd>"
    assert as_row["card"] == "AS 방문 12/18(금)" and as_row["pane"] == "<dt>AS 방문</dt><dd>12/18(금)</dd>"


def test_regional_row_sits_on_load_day_tile():
    out = _run([_row(1, day="2026-12-17", sk="상차", bd="2026-12-23")], state={"day": "2026-12-17"})
    assert out["tiles"]["2026-12-17"] == [1] and out["tiles"]["2026-12-23"] == []


# ---- 4. 서버 ----
_TODAY = datetime.date(2026, 12, 16)


def _prod_item(build="2026-12-22", **kw):
    base = {"id": 5, "customer_name": "열", "stage": "PRODUCTION",
            "stage_updated_at": datetime.datetime(2026, 12, 10, 16, 0),  # UTC → KST 12/11 01:00
            "parties": {"customer": {"name": "생산고객"}, "manager": {"name": "강민경"}},
            "drawing_assignees": [{"user_id": 1, "name": "김한비"}, "고윤형"],
            "is_regional": False, "loading_date": None, "partner_org_id": None,
            "sd": {"schedule": {"construction": {"date": build}}} if build else {}}
    base.update(kw)
    return base


def test_production_board_row_fields():
    row = production_board_row(_prod_item(), today=_TODAY, detail_url="/d/5")
    assert row["st"] == "PRODUCTION" and row["mine"] is False and row["late"] is False
    assert row["c"] == "생산고객" and row["sales"] == "강민경" and row["dr"] == "김한비, 고윤형"
    assert row["day"] == "2026-12-22" and row["dl"] == "2026-12-18" and row["sk"] == "" and row["bd"] == "2026-12-22"
    assert row["ho"] == "2026-12-11" and row["url"] == "/d/5"
    assert production_board_row(_prod_item(stage="CONSTRUCTION"), today=_TODAY, detail_url="")["ho"] == ""   # 시공 단계는 넘긴 날 모름
    assert production_board_row(_prod_item(build=""), today=_TODAY, detail_url="") is None


def test_production_board_row_uses_ship_day():
    regional = production_board_row(_prod_item(is_regional=True, loading_date="2026-12-17", build="2026-12-23"),
                                    today=_TODAY, detail_url="")
    assert (regional["day"], regional["sk"], regional["bd"], regional["dl"]) == ("2026-12-17", "상차", "2026-12-23", "2026-12-15")
    wish = production_board_row(_prod_item(build="", partner_org_id=3,
                                           sd={"partner_intake": {"requested_construction": {"date": "2026-12-18"}}}),
                                today=_TODAY, detail_url="")
    assert (wish["day"], wish["sk"], wish["bd"]) == ("2026-12-18", "희망일", "")
    # 음성 대조군: 지방이 아니면 상차일을 보지 않고 시공일 그대로.
    plain = production_board_row(_prod_item(loading_date="2026-12-17", build="2026-12-23"), today=_TODAY, detail_url="")
    assert (plain["day"], plain["sk"]) == ("2026-12-23", "")


def test_production_board_row_drops_days_outside_window():
    start, end = production_window(_TODAY)
    before = (start - datetime.timedelta(days=1)).isoformat()
    after = (end + datetime.timedelta(days=1)).isoformat()
    assert production_board_row(_prod_item(build=before), today=_TODAY, detail_url="") is None
    assert production_board_row(_prod_item(build=after), today=_TODAY, detail_url="") is None
    assert production_board_row(_prod_item(build=start.isoformat()), today=_TODAY, detail_url="") is not None
    # 시공일은 창 밖이어도 상차일이 창 안이면 상차일에 싣는다.
    far_build = production_board_row(_prod_item(build=after, is_regional=True, loading_date="2026-12-18"),
                                     today=_TODAY, detail_url="")
    assert (far_build["day"], far_build["sk"], far_build["bd"]) == ("2026-12-18", "상차", after)


def test_build_board_appends_production_rows_without_duplicates():
    queue = [{"id": 5, "customer_name": "고객", "manager_name": "-", "assignee_text": "미지정", "bucket": "RETURNED",
              "handover_badge": "", "construction_date": "", "in_queue": True}]
    order = type("O", (), {"id": 5, "structured_data": {}, "partner_org_id": None})()
    out = build_board_b4(queue, [order], user=None, today=_TODAY, production_count=2, urls=_URLS,
                         production_rows=[_prod_item(), _prod_item(id=6), _prod_item(id=7, build="2027-06-01")])
    rows = json.loads(out["rows_json"])
    assert [(r["id"], r["st"]) for r in rows] == [(5, "RETURNED"), (6, "PRODUCTION")]   # 큐 줄에 있는 주문은 한 칸에만, 창 밖은 빠짐
    assert rows[1]["url"] == "/erp/drawing-workbench/6" and rows[1]["day"] == "2026-12-22"


def test_production_window_uses_constants():
    start, end = production_window(_TODAY)
    assert (_TODAY - start).days == PRODUCTION_DAYS_BEHIND == 7
    assert (end - _TODAY).days == PRODUCTION_DAYS_AHEAD


def _seed(name, stage, day, *, started=False, regional=False, loading=None, partner=False, wish=None):
    sd = {"workflow": {"stage": stage}, "parties": {"customer": {"name": name}, "manager": {"name": "강민경"}},
          "drawing_status": "CONFIRMED", "drawing_assignees": [{"user_id": 1, "name": "김한비"}]}
    if day:
        sd["schedule"] = {"construction": {"date": day}}
    if wish:
        sd["partner_intake"] = {"requested_construction": {"date": wish}}
    org_id = None
    if partner:
        org = PartnerOrg(name=f"합성 협력사 {name}")
        db_session.add(org)
        db_session.flush()
        org_id = org.id
    order = Order(
        received_date="2026-12-01", customer_name=name, phone="010-7100-0000", address="서울", product="붙박이장",
        status=stage, manager_name="강민경", is_erp_order=True, erp_stage_code=stage, erp_construction_date=day,
        is_regional=regional, shipping_scheduled_date=loading, partner_org_id=org_id, structured_data=sd,
    )
    db_session.add(order)
    db_session.flush()
    if started:
        db_session.add(OrderConstructionAttempt(order_id=order.id, status="IN_PROGRESS", is_current=True))
    db_session.commit()
    return order.id


def _days(n):
    return (get_today_kst() + datetime.timedelta(days=n)).isoformat()


def _seed_window_cases():
    return {
        "in": _seed("창안생산", "PRODUCTION", _days(3)),
        "in_past": _seed("지난생산", "PRODUCTION", _days(-5)),
        "in_con": _seed("창안시공", "CONSTRUCTION", _days(4)),
        "before": _seed("창앞생산", "PRODUCTION", _days(-(PRODUCTION_DAYS_BEHIND + 3))),
        "after": _seed("창뒤생산", "PRODUCTION", _days(PRODUCTION_DAYS_AHEAD + 5)),
        "no_day": _seed("날없음생산", "PRODUCTION", None),
        "drawing": _seed("도면단계", "DRAWING", _days(3)),
        "started": _seed("시공시작", "CONSTRUCTION", _days(2), started=True),
        # 시공일은 창 뒤지만 상차일이 창 안 — 납작 시공일로만 고르면 놓친다.
        "regional": _seed("지방상차", "PRODUCTION", _days(PRODUCTION_DAYS_AHEAD + 5), regional=True, loading=_days(2)),
        "wish": _seed("협력사희망", "PRODUCTION", None, partner=True, wish=_days(5)),
    }


def test_fetch_reads_only_production_population_inside_window(app):
    ids = _seed_window_cases()
    today = get_today_kst()
    start, end = production_window(today)
    query = db_session.query(Order).filter(Order.is_erp_order.is_(True))
    got = fetch_board_production_rows(query, today=today.isoformat(), start=start.isoformat(), end=end.isoformat())
    got_ids = {r["id"] for r in got}
    assert {ids[k] for k in ("in", "in_past", "in_con", "regional", "wish")} <= got_ids
    # 음성 대조군: 창 밖 · 시공일 없음 · 도면 단계 · 시공 시작한 주문은 후보에서도, 판 줄에서도 빠진다.
    rows = {r["id"]: production_board_row(r, today=today, detail_url="") for r in got}
    for key in ("before", "after", "no_day", "drawing", "started"):
        assert rows.get(ids[key]) is None, key
    one = next(r for r in got if r["id"] == ids["in"])
    assert set(one) == {"id", "customer_name", "stage", "stage_updated_at", "parties", "drawing_assignees", "is_regional",
                        "loading_date", "partner_org_id", "sd"}
    assert one["parties"]["customer"]["name"] == "창안생산" and one["drawing_assignees"][0]["name"] == "김한비"
    assert set(one["sd"]) == {"schedule"}                                       # 필요한 sd 칸만, 빈 칸은 싣지 않음
    assert rows[ids["in"]]["day"] == _days(3)
    assert (rows[ids["regional"]]["day"], rows[ids["regional"]]["sk"]) == (_days(2), "상차")
    assert (rows[ids["wish"]]["day"], rows[ids["wish"]]["sk"]) == (_days(5), "희망일")


def test_route_board_carries_production_rows(client, app, monkeypatch):
    uid = login_new_user(client, "b4_prod_route", role="STAFF", team="DRAWING")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "true")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_COHORT", str(uid))
    ids = _seed_window_cases()
    with _captured(app) as recorded:
        resp = client.get("/erp/drawing-workbench")
    assert resp.status_code == 200
    board = [ctx for ctx in recorded if "board_b4" in ctx][-1]["board_b4"]
    rows = {r["id"]: r for r in json.loads(board["rows_json"])}
    assert rows[ids["in"]]["st"] == "PRODUCTION" and rows[ids["in"]]["c"] == "창안생산"
    assert ids["after"] not in rows and ids["no_day"] not in rows
