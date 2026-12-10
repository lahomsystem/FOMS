"""바뀐 기록에서 품목 취소로 빠진 장의 머리는 "재단 취소된 도면"(사장님 2026-12-02 답 235 (다), 글자 그대로 "(다) \"취소된 도면\"으로").

답 230 ① 로 품목을 취소하면 그 도면의 열린 작업 기록을 '작업 멈춤'으로 닫는다. 그런데 바뀐 기록(작업 시트 [바뀐 기록 보기] · PC 도면
목록 창 — 같은 ``renderLog``)은 지금 확정 도면에 없는 key 를 모두 "옛 도면"으로 묶어 "재단 옛 도면: 김재단 시작 → 김재단 작업 멈춤"으로
적었다 — 도면이 바뀐 것이 아니라 품목이 취소된 것인데. 품목 취소로 빠진 장(주문 ``drawing_excluded_files`` 가운데 빠진 까닭이 품목 취소인
장)은 "재단 취소된 도면: …", 도면이 바뀌어 옛 도면이 된 장은 "재단 옛 도면: …" 그대로.

가르는 재료는 화면이 이미 받는 자료에 싣는다(쿼리 그대로 — 두 곳 모두 이미 읽은 주문 JSON): 작업 시트 바뀐 기록 목록 칸
``data-foms-sheet-log-keys`` 의 ``cancel_keys``(12-02 답 239 (나) 로 손 체크 자료에서 옮김 — 읽기만 하는 사람도 같은 머리,
``test_production_readonly_log_heads_1202``) · PC 도면 목록 창 ``GET /api/production/part-sheet`` 의 ``cancel_keys``. 바뀐 기록 API 는 그대로.

품목 취소는 진짜 API 로 한다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import html as htmllib
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.domains.test_production_item_cancel_tag_1202 import (  # noqa: F401  _cohort = 준비물(새 흐름 셸)
    SHEET, TABLET, UIDS, _cancel, _cohort, _get, _login, _order, _user,
)

ROOT = Path(__file__).resolve().parents[2]
PROD_JS = ROOT / "static/js/production"
SHEET_PARTS = PROD_JS / "foms-production-sheet-parts.js"
PC_SHEET = PROD_JS / "foms-production-pc-sheet.js"
PART_SHEET_API = "/api/production/part-sheet"
PARTS_PIN = "20261210ev"  # 12-02 w: 바뀐 기록 번호 자료를 목록 칸에서(test_production_readonly_log_heads_1202) · 12-02 t: 바뀐 기록 머리 '취소된 도면'(이 시험)
PC_PIN = "20261203p"  # 12-03 p: 영어 보기 PC · 12-02 x: 막힘 칸에서 온 날짜 탭은 그 공정 창을 바로(test_production_pc_open_sheet_1202) · 12-02 w: 엣지 창 색 이름표(test_production_pc_edge_color_1202) · 12-02 t: 바뀐 기록에 취소된 도면 key 를 넘김(이 시험)


# --------------------------------------------------------------------------- #
# 가르는 재료 — 품목 취소로 빠진 장만
# --------------------------------------------------------------------------- #
def test_취소된_도면_key는_품목_취소로_빠진_장만() -> None:
    from foms.services.production.item_cancel_tag import cancelled_drawing_keys  # noqa: PLC0415

    sd = {"drawing_current_files": [{"key": "o/s0-v2.png"}],
          "drawing_excluded_files": [{"key": "o/s2.png", "excluded_reason": "item_cancelled_after_confirm"},  # 확정 뒤 품목 취소
                                     {"key": "o/s3.png", "excluded_reason": "item_cancelled"},  # 확정 창에서 품목 취소
                                     {"key": "o/s4.png", "excluded_reason": "not_selected"},  # 확정 창에서 안 고름 — 취소 아님
                                     {"key": "", "excluded_reason": "item_cancelled"}, "깨진 값"]}
    assert cancelled_drawing_keys(sd) == ["o/s2.png", "o/s3.png"]
    # 대조군 — 도면이 바뀌어 옛 도면이 된 장(o/s0.png)은 빠진 목록에 없다 · 빈 주문
    assert "o/s0.png" not in cancelled_drawing_keys(sd)
    assert cancelled_drawing_keys({}) == [] and cancelled_drawing_keys(None) == []


# --------------------------------------------------------------------------- #
# 바뀐 기록 머리 글(renderLog)
# --------------------------------------------------------------------------- #
NODE_LOG = r"""
const fs = require('fs');
function el(tag) { return { tag, kids: [], textContent: '', setAttribute() {}, appendChild(c) { this.kids.push(c); } }; }
global.window = {};
global.document = { addEventListener() {}, createElement: el, createTextNode: (t) => ({ text: t }), querySelector: () => null };
eval(fs.readFileSync(process.argv[2], 'utf8'));
const items = JSON.parse(process.argv[3]);
const args = JSON.parse(process.argv[4]);
const list = el('ul');
window.FomsSheetParts.renderLog.apply(null, [list, items].concat(args));
const out = list.kids.map((li) => li.kids.map((k) => (k.text != null ? k.text : k.textContent)).join(''));
process.stdout.write(JSON.stringify(out));
"""


def _render(tmp_path: Path, items: list[dict], args: list) -> list[str]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    script = tmp_path / "log.js"
    script.write_text(NODE_LOG, encoding="utf-8")
    proc = subprocess.run([node, str(script), str(SHEET_PARTS), json.dumps(items, ensure_ascii=False), json.dumps(args)],
                          capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


AT = "2026-12-02T01:%02d:00+00:00"
ITEMS = [
    {"part": "cut", "drawing_key": "o/s2.png", "kind": "take", "by_name": "김재단가짜", "at": AT % 0},
    {"part": "cut", "drawing_key": "o/s1.png", "kind": "take", "by_name": "박재단가짜", "at": AT % 1},
    {"part": "cut", "drawing_key": "o/s1-v2.png", "kind": "take", "by_name": "박재단가짜", "at": AT % 5},
    {"part": "cut", "drawing_key": "o/s1.png", "kind": "done", "word": "작업 멈춤", "via": "restart", "by_name": "박재단가짜", "at": AT % 5},
    {"part": "cut", "drawing_key": "o/s2.png", "kind": "done", "word": "작업 멈춤", "via": "restart", "by_name": "김재단가짜", "at": AT % 9},
]


def test_바뀐_기록_머리_취소된_도면과_옛_도면을_가른다(tmp_path) -> None:
    lines = _render(tmp_path, ITEMS, [["o/s0.png", "o/s1-v2.png"], ["o/s2.png"]])
    assert "재단 취소된 도면: 김재단가짜 시작 12/2 10:00 → 김재단가짜 작업 멈춤 10:09" in lines  # 옛: "재단 옛 도면: 김재단가짜 시작 …"
    assert "재단 옛 도면: 박재단가짜 시작 12/2 10:01 → 박재단가짜 작업 멈춤 10:05" in lines  # 대조군 — 도면이 바뀐 진짜 옛 도면
    assert "재단 도면 2/2: 박재단가짜 시작 12/2 10:05" in lines
    assert len(lines) == 3


def test_대조군_취소_목록을_안_넘기면_지금처럼_옛_도면(tmp_path) -> None:
    """자료가 없는 화면(옛 캐시 · 취소 없는 주문)은 지금 글 그대로 — 넷째 값이 없거나 빈 목록이면 "옛 도면"."""
    for args in ([["o/s0.png", "o/s1-v2.png"]], [["o/s0.png", "o/s1-v2.png"], []]):
        lines = _render(tmp_path, ITEMS, args)
        assert sum(1 for x in lines if x.startswith("재단 옛 도면: ")) == 2 and not [x for x in lines if "취소된 도면" in x]


# --------------------------------------------------------------------------- #
# 화면이 받는 자료 — 작업 시트 · PC 도면 목록 창(진짜 품목 취소 API)
# --------------------------------------------------------------------------- #
def _log_keys(html: str) -> dict:
    found = re.search(r'data-foms-sheet-log-keys="([^"]*)"', html)
    assert found, "data-foms-sheet-log-keys 없음"
    return json.loads(htmllib.unescape(found.group(1)))


def _part_sheet(client, who, oid: int) -> dict:
    _login(client, who)
    resp = client.get(f"{PART_SHEET_API}?order_id={oid}&part=cut")
    assert resp.status_code == 200, resp.get_json()
    return resp.get_json()["data"]


def test_작업_시트와_PC_도면_목록_창_자료에_취소된_도면_key(client) -> None:
    lead, sales = _user("박반장가짜", lead=True), _user("영업서가짜", team="SALES", role="MANAGER")
    oid, keys = _order("취소도면가짜")
    plain, _pk = _order("보통도면가짜")
    _login(client, _user("김재단가짜", part="cut"), TABLET)  # 카드를 쓴 주문이어야 [바뀐 기록 보기]가 선다(번호 자료는 그 목록 칸에)
    resp = client.post("/api/production/part-marks", json={"order_id": oid, "drawing_key": keys[0], "part": "cut", "action": "take",
                                                           "seen": "none", "seen_me": "none"})
    assert resp.status_code == 200, resp.get_json()
    _cancel(client, sales, oid)  # 화장대(도면 3) 취소 → 도면 3 이 확정 도면에서 빠진다
    data = _log_keys(_get(client, lead, SHEET.format(oid), TABLET))
    assert data["keys"] == list(keys[:2]) and data["cancel_keys"] == [keys[2]]  # 옛: cancel_keys 없음
    assert _part_sheet(client, lead, oid)["cancel_keys"] == [keys[2]]
    # 대조군 — 취소가 없는 주문: 카드를 안 쓴 주문이라 바뀐 기록 칸이 없고(번호 자료도 없음) PC 창 자료는 빈 목록
    assert "data-foms-sheet-log-keys" not in _get(client, lead, SHEET.format(plain), TABLET)
    assert _part_sheet(client, lead, plain)["cancel_keys"] == []


# --------------------------------------------------------------------------- #
# 이어 붙임 · 핀
# --------------------------------------------------------------------------- #
def test_두_화면이_취소된_도면_key를_renderLog에_넘기고_핀을_올렸다() -> None:
    parts = SHEET_PARTS.read_text(encoding="utf-8")
    pc = PC_SHEET.read_text(encoding="utf-8")
    assert "function renderLog(list, items, keys, gone)" in parts and "' 취소된 도면'" in parts and "' 옛 도면'" in parts
    assert "renderLog(list, (body.data && body.data.items) || [], d.keys || [], d.cancel_keys || [])" in parts  # 작업 시트
    assert "sp.renderLog(list, r.body.data.items || [], (S.data && S.data.keys) || [], (S.data && S.data.cancel_keys) || [])" in pc
    sheet = (ROOT / "templates/production/sheet.html").read_text(encoding="utf-8")
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert f"foms-production-sheet-parts.js') }}}}?v={PARTS_PIN}" in sheet
    assert scripts.count(f"foms-production-sheet-parts.js') }}}}?v={PARTS_PIN}") == 2
    assert f"foms-production-pc-sheet.js') }}}}?v={PC_PIN}" in sheet and f"foms-production-pc-sheet.js') }}}}?v={PC_PIN}" in scripts
    assert "'cancel_keys': order.cancel_keys" in sheet  # 작업 시트 바뀐 기록 목록 칸(답 239 (나) — 읽기만 하는 사람도)
