"""도면 작업실 "요청 · 알림" 서랍 화면(설계서 2026-12-20-drawing-request-drawer §2 · §6 · §10).

A. 렌더 — 스위치 켬 + 도면팀 · 관리자면 목록 · 상세 두 화면에 서랍 뿌리가 붙는다. 스위치 끔 · 영업은 붙지 않는다(음성 대조).
B. 자산 — asset_url 로 싣기 · font-size 는 전부 calc(Npx * var(--foms-fs, 1)) · 인라인 style 없음 · JS 각 300줄 안 · node --check.
C. node — 정렬 · 묶음(긴급 → 시공일 지남 → 시공일별 → 미정) · 숫자 · D-day 글 · 카드 글(AS 딱지 · 펜 · sub).
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.support.asset_urls import asset_url_call, hashed_asset_ref
from tests.support.drawing_fix_transfer_seed import login, make_order, make_user
from tests.support.drawing_workbench_paths import REQUEST_DRAWER_FILES, request_drawer
from tests.support.js_source_helpers import node_eval

ROOT = Path(__file__).resolve().parents[2]
PARTIAL = ROOT / "templates" / "drawing" / "partials" / "workbench_request_drawer.html"
CSS = ROOT / "static" / "css" / "contexts" / "drawing" / "workbench-request-drawer.css"
JS = ROOT / "static" / "js" / "drawing" / "workbench-request-drawer.js"
LIVE = ROOT / "static" / "js" / "drawing" / "workbench-request-drawer-live.js"
DISMISS = ROOT / "static" / "js" / "drawing" / "workbench-request-drawer-dismiss.js"
AS = ROOT / "static" / "js" / "drawing" / "workbench-request-drawer-as.js"
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


# --------------------------------------------------------------------------- A. 렌더
def _html(client, user, path, monkeypatch, *, switch: bool) -> str:
    if switch:
        monkeypatch.setenv(request_drawer.SWITCH_ENV, "1")
    else:
        monkeypatch.delenv(request_drawer.SWITCH_ENV, raising=False)
    login(client, user)
    resp = client.get(path)
    assert resp.status_code == 200, (path, resp.status_code)
    return resp.get_data(as_text=True)


@pytest.mark.parametrize("who", ["drawing", "admin"])
def test_drawer_on_for_drawing_team_and_admin(client, monkeypatch, who):
    user = make_user("김도면", team="DRAWING") if who == "drawing" else make_user("한관리", team=None, role="ADMIN")
    oid = make_order(2, stage="DRAWING")
    detail_files = ("css/contexts/drawing/workbench-request-drawer.css", "js/drawing/workbench-request-drawer.js",
                    "js/drawing/workbench-request-drawer-live.js")
    for path, files in (("/erp/drawing-workbench", REQUEST_DRAWER_FILES), (f"/erp/drawing-workbench/{oid}", detail_files)):
        html = _html(client, user, path, monkeypatch, switch=True)
        assert html.count("data-dwrd-root") == 1, path
        for rel in files:
            assert hashed_asset_ref(rel) in html, (path, rel)


def test_drawer_off_when_switch_off_or_sales(client, monkeypatch):
    drawer, sales = make_user("김도면", team="DRAWING"), make_user("이영업", team="SALES")
    oid = make_order(2, stage="DRAWING")
    for path in ("/erp/drawing-workbench", f"/erp/drawing-workbench/{oid}"):
        assert "data-dwrd-root" not in _html(client, drawer, path, monkeypatch, switch=False), path
    resp_paths = ("/erp/drawing-workbench", f"/erp/drawing-workbench/{oid}")
    for path in resp_paths:
        monkeypatch.setenv(request_drawer.SWITCH_ENV, "1")
        login(client, sales)
        resp = client.get(path)
        assert "data-dwrd-root" not in resp.get_data(as_text=True), path


# --------------------------------------------------------------------------- B. 자산
def test_partial_assets_and_no_inline_style():
    src = PARTIAL.read_text(encoding="utf-8")
    assert asset_url_call("css/contexts/drawing/workbench-request-drawer.css") in src
    for name in ("js/drawing/workbench-request-drawer.js", "js/drawing/workbench-request-drawer-live.js",
                 "js/drawing/workbench-request-drawer-dismiss.js", "js/drawing/workbench-request-drawer-as.js"):
        assert asset_url_call(name) in src, name
    assert not re.search(r"\sstyle\s*=", src)
    for js in (JS, LIVE, DISMISS, AS):
        text = js.read_text(encoding="utf-8")
        assert not re.search(r"style\s*=\s*\\?[\"']", text), js.name
        assert ".style." not in text, js.name


def test_css_font_sizes_scale_with_tab_zoom():
    css = CSS.read_text(encoding="utf-8")
    sizes = re.findall(r"font-size\s*:\s*([^;}]+)", css)
    assert sizes, "font-size 가 하나도 없다"
    bad = [s for s in sizes if not re.fullmatch(r"calc\(\d+(\.\d+)?px \* var\(--foms-fs, 1\)\)", s.strip())]
    assert bad == []
    assert "767.98px" in css and "991.98px" not in css and "--foms-ui-zoom" in css  # 휴대폰만 감춤 — 태블릿 세로는 보임


def test_css_does_not_reserve_room_for_handle():
    """12-20 사장님 "공백만 없애라고" — 손잡이 폭만큼 본문 오른쪽을 비우던 여백을 뺐다. 손잡이는 본문 위에 그대로 뜬다."""
    css = CSS.read_text(encoding="utf-8")
    assert "#main-content" not in css and "padding-right: 54px" not in css
    assert re.search(r"@media \(max-width: 767\.98px\) \{\s*\.dwrd \{ display: none", css)  # 휴대폰 폭은 서랍 자체를 감춘다


def test_js_under_300_lines():
    for js in (JS, LIVE, DISMISS, AS):
        assert len(js.read_text(encoding="utf-8").splitlines()) <= 300, js.name


def test_flash_survives_redraw_and_badge_reload_skipped_after_socket():
    """결함: 소켓 신호로 켠 반짝임이 0.13초 뒤 종 숫자 때문에 다시 받아 오며 지워졌다. 줄 번호 · 끝 시각을 상태에 두고 다시 그릴 때 이어 붙인다."""
    js, live = JS.read_text(encoding="utf-8"), LIVE.read_text(encoding="utf-8")
    assert "flashId: ''" in js and "flashEnd: 0" in js and "FLASH_MS = 2400" in js  # 1.2초 × 2번
    assert "S.flashEnd = Date.now() + FLASH_MS" in js
    body = js.index("[data-dwrd-body]').innerHTML = listHtml")
    assert "paintFlash();" in js[body:body + 120]  # 목록을 다시 그린 바로 뒤에 반짝임을 다시 붙인다
    assert "S.flashEnd - Date.now()" in js and "left > 0" in js  # 끝나지 않은 줄에만(남은 시간만큼)
    assert "socketAt" in live and "BADGE_SKIP_MS = 2000" in live
    assert "Date.now() - socketAt > BADGE_SKIP_MS) pull('badge')" in live  # 소켓 직후 2초 안의 종 숫자 다시 받기는 건너뜀
    assert "pull('socket')" in live and "pull('visible')" in live and "pull('socket-connect')" in live  # 다른 다시 받기는 그대로


def test_drawer_js_contracts_for_reload_reason_write_header_and_note_ids():
    js = JS.read_text(encoding="utf-8")
    assert "767.98px" in js and "matchMedia" in js  # 감춘 폭에서는 받아 오지 않는다
    assert "againReason" in js and "reload(why)" in js and "reload(reason); }" not in js  # 다시 받을 때 처음 이유가 아닌 담아 둔 이유
    assert "'X-FOMS-Notification-Write': '1'" in js  # 공용 도우미가 없을 때 대체 POST 도 같은 머리
    assert "it.note_ids" in js and "typeof it.dday === 'number'" in js


@needs_node
def test_node_check():
    for js in (JS, LIVE, DISMISS, AS):
        subprocess.run(["node", "--check", str(js)], check=True, capture_output=True, timeout=60)


# --------------------------------------------------------------------------- C. node
TODAY = "2026-12-20"


def _it(i, **kw):
    base = {"id": i, "src": "factory", "title": "공장 수정 요청", "status": "open", "unseen": False, "mine": False,
            "urgent": False, "order_id": 100 + i, "customer": "정하늘", "who": "김재단", "at_text": "12/20 09:00",
            "at": f"2026-12-20T0{i % 10}:00:00Z", "due": "", "late": False, "target": "", "text": "상판 깊이",
            "sub": None, "pen": None, "open_url": f"/erp/drawing-workbench/{100 + i}?tab=requests"}
    base.update(kw)
    return base


ITEMS = [
    _it(1, due="2026-12-23"),
    _it(2, due="2026-12-21", at="2026-12-20T01:00:00Z"),
    _it(3, due="2026-12-21", at="2026-12-20T05:00:00Z"),
    _it(4, due=""),
    _it(5, src="urgent", title="긴급 호출", status="new", urgent=True, unseen=True, due="2026-12-28"),
    _it(6, due="2026-12-18", late=True),
    _it(7, src="urgent", title="긴급 호출", status="seen", urgent=False, due="2026-12-22"),
    _it(8, src="sales", due="2026-12-17", late=True, status="done"),
]
ALL = {"src": "all", "unseen": False, "open": False, "mine": False}


@needs_node
def test_groups_order_urgent_late_due_none():
    got = node_eval(JS, "v.groups(data, {src:'all',unseen:false,open:false,mine:false})"
                        ".map(g => [g.kind, g.due || '', g.items.map(i => i.id)])", ITEMS)
    assert got == [
        ["urgent", "", [5]],
        ["late", "", [6]],  # 지난 것 중 반영 끝난 8번은 빠진다
        ["due", "2026-12-21", [3, 2]],  # 같은 날은 받은 시각 새것부터
        ["due", "2026-12-22", [7]],  # 확인한 긴급 호출은 시공일 목록으로 내려온다
        ["due", "2026-12-23", [1]],
        ["none", "", [4]],
    ]


@needs_node
def test_filters_and_counts():
    items = ITEMS + [_it(9, src="as", unseen=True, mine=True, due="2026-12-24"),
                     _it(10, src="partner", unseen=True, status="done", due="2026-12-24")]
    ids = node_eval(JS, "[v.groups(data, {src:'as',unseen:false,open:false,mine:false}),"
                        " v.groups(data, {src:'all',unseen:true,open:true,mine:false}),"
                        " v.groups(data, {src:'urgent',unseen:false,open:false,mine:false}),"
                        " v.groups(data, {src:'all',unseen:false,open:false,mine:true})]"
                        ".map(gs => gs.flatMap(g => g.items.map(i => i.id)))", items)
    assert ids == [[9], [5, 9], [5], [9]]
    c = node_eval(JS, "v.counts(data)", items)
    # 끝난 요청(10번 협력사 반영 완료)은 탭 숫자 · 협력사 칩에 넣지 않고 '끝남' 칩에만 센다(사장님 12-21)
    assert (c["unseen"], c["urgent"], c["open"]) == (2, 1, 7)
    assert c["chips"]["all"] == 2 and c["chips"]["urgent"] == 1 and c["chips"]["as"] == 1
    assert c["chips"]["partner"] == 0 and c["chips"]["factory"] == 0 and c["chips"]["done"] == 1


@needs_node
def test_finished_requests_only_under_done_chip():
    """사장님 12-21 "반영 완료 된건 빼야지 · 따로 놔두던지" — 반영 완료 · 취소 · 반려는 기본 목록에서 빠지고 '끝남' 칩에만 보인다."""
    items = [_it(1, due="2026-12-23"), _it(2, src="sales", status="done", due="2026-12-23"),
             _it(3, src="partner", status="cancel", due="2026-12-24"), _it(4, status="", due="2026-12-24"),
             _it(5, src="as", status="done", due="2026-12-24")]
    ids = node_eval(JS, "[v.groups(data, {src:'all',unseen:false,open:false,mine:false}),"
                        " v.groups(data, {src:'done',unseen:false,open:false,mine:false}),"
                        " v.groups(data, {src:'sales',unseen:false,open:false,mine:false})]"
                        ".map(gs => gs.flatMap(g => g.items.map(i => i.id)))", items)
    assert ids[0] == [1] and ids[2] == []
    assert sorted(ids[1]) == [2, 3, 4, 5]


@needs_node
def test_due_label_and_fresh_request():
    got = node_eval(JS, "[v.dueLabel({due:'2026-12-21'}, data), v.dueLabel({due:'2026-12-20'}, data),"
                        " v.dueLabel({due:'2026-12-18'}, data), v.dueLabel({due:'2026-12-24', dday:3}, data)]", TODAY)
    assert got == ["시공 12/21(월) · D-1", "시공 12/20(일) · 오늘", "시공 12/18(금) · 2일 지남", "시공 12/24(목) · D-3"]
    fresh = node_eval(JS, "[v.isFreshRequest({src:'factory',unseen:true,id:9}, 5), v.isFreshRequest({src:'factory',unseen:true,id:5}, 5),"
                          " v.isFreshRequest({src:'deadline',unseen:true,id:9}, 5), v.isFreshRequest({src:'sales',unseen:false,id:9}, 5)]")
    assert fresh == [True, False, False, False]


@needs_node
def test_list_html_card_parts():
    items = [_it(1, src="as", title="AS 도면 요청", due="2026-12-21", unseen=True),
             _it(2, due="2026-12-21", sub=["note", "반려했어요"], target="도면 2",
                 pen={"url": "/p/full.png", "thumb": "/p/t.png", "by": "김재단"}),
             _it(3, due="2026-12-21", sub=["ok", "반영 완료"], text="<b>꺾쇠</b>"),
             _it(4, src="urgent", title="긴급 호출", status="new", urgent=True, unseen=True, due="2026-12-19")]
    html = node_eval(JS, "v.listHtml(data, {src:'all',unseen:false,open:false,mine:false}, '2026-12-20')", items)
    assert html.index("dwrd-urgent-box") < html.index("시공 12/21(월) · D-1")
    assert "⚠ 긴급 1건 — 먼저 봐 주세요" in html and "시공 12/19(토) · 1일 지남" in html
    assert '<span class="dwrd-src dwrd-src--as">AS</span>' in html
    assert 'dwrd-it-sub is-note">반려했어요' in html and 'dwrd-it-sub is-ok">반영 완료' in html
    assert '<span class="dwrd-target">대상: 도면 2</span>' in html
    assert 'href="/p/full.png"' in html and 'src="/p/t.png"' in html and "펜 기록 · 김재단" in html
    assert "&lt;b&gt;꺾쇠&lt;/b&gt;" in html and "<b>꺾쇠</b>" not in html
    assert html.count('data-dwrd-open="') == 4 and "작업실에서 열기 →" in html
    empty = node_eval(JS, "v.listHtml([], {src:'all',unseen:false,open:false,mine:false}, '2026-12-20')")
    assert empty == '<div class="dwrd-empty">볼 요청 · 알림이 없어요.</div>'


# --------------------------------------------------------------------------- D. 공장 요청 줄 → 작업실 공장 카드 강조
def _factory_page(client, monkeypatch, query: str) -> str:
    sd_req = {"id": "fr_x1", "from": "factory", "targets": ["sheet:s0"], "numbers": [1], "note": "상판 깊이", "photos": [],
              "by_user_id": 1, "by_name": "김재단", "at": "2026-12-20T01:00:00Z", "state": "open"}
    oid = make_order(2, stage="PRODUCTION", extra={"drawing_fix": {"requests": [sd_req, {**sd_req, "id": "fr_x2"}]}})
    return _html(client, make_user("김도면", team="DRAWING"), f"/erp/drawing-workbench/{oid}{query}", monkeypatch, switch=True)


def _card_tag(html: str, rid: str) -> str:
    """공장 카드 한 장의 여는 태그."""
    at = html.index(f'id="factory-request-{rid}"')
    return html[html.rindex("<div", 0, at):html.index(">", at) + 1]


def test_factory_card_is_focused_by_fix_query(client, monkeypatch):
    html = _factory_page(client, monkeypatch, "?tab=requests&fix=fr_x2")
    focused, other = _card_tag(html, "fr_x2"), _card_tag(html, "fr_x1")
    assert "dw-highlight" in focused and " data-dfr-focus" in focused  # 영업 요청과 같은 강조 class + 표지
    assert "dw-highlight" not in other and "data-dfr-focus" not in other
    assert "document.querySelector('[data-dfr-focus]')" in html  # 도착하면 그 카드로 스크롤(영업 강조 코드를 넓힘)


def test_factory_card_not_focused_without_or_with_unknown_fix(client, monkeypatch):
    for query in ("?tab=requests", "?tab=requests&fix=nope"):  # 번호 없음 · 모르는 번호 = 지금처럼 칸만 연다
        html = _factory_page(client, monkeypatch, query)
        for rid in ("fr_x1", "fr_x2"):
            assert "data-dfr-focus" not in _card_tag(html, rid) and "dw-highlight" not in _card_tag(html, rid), (query, rid)


def test_outside_click_closes_drawer_1220():
    """서랍 바깥 빈 곳을 누르면 닫힌다(사장님 12-20). 떨어져 나간 조각은 바깥으로 치지 않는다."""
    from pathlib import Path

    src = Path("static/js/drawing/workbench-request-drawer.js").read_text(encoding="utf-8")
    assert "if (S.isOpen && document.contains(t)) setOpen(false);" in src


@needs_node
def test_confirm_button_only_on_late_cards():
    """사장님 12-23 "확인 하면 없어지게" — [확인]은 시공일 지난 미완료 줄에만. 앞으로 시공할 줄에는 없다(음성 대조)."""
    html = node_eval(JS, "v.listHtml(data, {src:'all',unseen:false,open:false,mine:false}, '2026-12-20')", ITEMS)
    assert re.findall(r'data-dwrd-dismiss="(\d+)"', html) == ["6"]
