"""읽기만 하는 사람의 바뀐 기록 머리도 쓰는 사람과 같다 — "재단 도면 1/2" · "재단 취소된 도면"(사장님 2026-12-02 답 239 (나), 글자 그대로
"(나) 읽기만 하는 사람의 바뀐 기록").

작업 시트 [바뀐 기록 보기]는 도면 카드를 읽을 수 있는 사람 모두에게 보인다(``parts_read``). 그런데 머리 번호를 매길 자료(지금 확정 도면
key · 품목 취소로 빠진 장 key)는 쓰기 단추가 있는 사람에게만 싣는 손 체크 확인 창 자료(``data-foms-sheet-parts``)에 들어 있었다. 그래서
읽기만 하는 사람(영업 · CS 태블릿, [고치기]를 안 켠 PC 관리자 등)에게는 모든 장이 "재단 옛 도면"으로 묶여 보였다(12-02 실화면 재현).

고침: 번호 자료를 바뀐 기록 목록 자기 칸(``data-foms-sheet-log-keys``)에 싣는다 — 목록이 그려지는 사람 모두. 손 체크 확인 창 자료는
쓰는 사람에게만 그대로(권한은 안 넓힌다 — 실리는 것은 번호를 매길 key 둘뿐). PC 도면 목록 창은 원래 창 API 자료로 번호를 매겨 바뀌지 않는다.

품목 취소 · 시작은 진짜 API 로 한다. 이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import html as htmllib
import json
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from foms.services.production.pc_view import EDIT_COOKIE
from tests.domains.test_production_item_cancel_tag_1202 import (  # noqa: F401  _cohort = 준비물(새 흐름 셸)
    SHEET, TABLET, _cancel, _cohort, _get, _login, _order, _user,
)
from tests.support.production_factory_seed import PC

ROOT = Path(__file__).resolve().parents[2]
SHEET_PARTS = ROOT / "static/js/production/foms-production-sheet-parts.js"
FAKE_DOM = ROOT / "tests/support/production_fake_dom.js"
ONE = "/api/production/part-marks"
HISTORY = "/api/production/part-history"


def _log_keys(html: str) -> dict | None:
    found = re.search(r'<ul class="fpp-log"[^>]*data-foms-sheet-log-keys="([^"]*)"', html)
    return json.loads(htmllib.unescape(found.group(1))) if found else None


def _box_attrs(html: str) -> str:
    found = re.search(r'<section class="foms-prod-page__box" aria-label="공정"([^>]*)>', html)
    assert found, "공정 칸 없음"
    return found.group(1)


def _people():
    """쓰는 사람(반장 태블릿 · [고치기] 켠 PC 관리자)과 읽기만 하는 사람(영업 · CS 태블릿, [고치기] 안 켠 PC 관리자)."""
    lead, sales = _user("박반장가짜", lead=True), _user("영업서가짜", team="SALES", role="MANAGER")
    cs, admin = _user("최상담가짜", team="CS"), _user("정관리가짜", role="ADMIN")
    return lead, sales, cs, admin


def _take(client, oid: int, keys) -> None:
    """김재단이 그 장들 재단을 시작(진짜 API) — 카드를 쓴 주문이 돼 [바뀐 기록 보기]가 선다."""
    cut = _user("김재단가짜", part="cut")
    for key in keys:
        _login(client, cut, TABLET)
        resp = client.post(ONE, json={"order_id": oid, "drawing_key": key, "part": "cut", "action": "take", "seen": "none",
                                      "seen_me": "none"})
        assert resp.status_code == 200, resp.get_json()


def _seed(client, sales) -> tuple[int, tuple[str, ...]]:
    """도면 셋 주문 — 김재단이 붙박이장 · 화장대 도면을 시작한 뒤 영업이 화장대를 취소(그 장은 '작업 멈춤'으로 닫힌다)."""
    oid, keys = _order("읽기기록가짜")
    _take(client, oid, (keys[0], keys[2]))
    _cancel(client, sales, oid)
    return oid, keys


def _pc_edit(client) -> None:
    client.set_cookie(EDIT_COOKIE, str(int(time.time()) - 60), domain="localhost", path="/erp/production")


def test_읽기만_하는_사람도_목록_칸에_번호_자료가_실린다(client) -> None:
    lead, sales, cs, admin = _people()
    oid, keys = _seed(client, sales)
    want = {"keys": list(keys[:2]), "cancel_keys": [keys[2]]}
    url = SHEET.format(oid)
    seen = {}
    for name, who, cookies in (("반장 태블릿", lead, TABLET), ("영업 태블릿", sales, TABLET), ("CS 태블릿", cs, TABLET),
                               ("관리자 PC 보기", admin, PC)):
        page = _get(client, who, url, cookies)
        assert "data-foms-sheet-loglink" in page, name  # [바뀐 기록 보기]는 원래 모두에게 보인다
        seen[name] = (_log_keys(page), "data-foms-sheet-parts" in _box_attrs(page))
    _login(client, admin, PC)
    _pc_edit(client)
    page = client.get(url).get_data(as_text=True)
    seen["관리자 PC 고치기"] = (_log_keys(page), "data-foms-sheet-parts" in _box_attrs(page))
    for name, (log, _parts) in seen.items():
        assert log == want, name  # 옛: 읽기만 하는 사람은 번호 자료가 없어 None
    # 권한은 그대로 — 손 체크 확인 창 자료는 쓰는 사람에게만
    assert {name: parts for name, (_log, parts) in seen.items()} == {
        "반장 태블릿": True, "영업 태블릿": False, "CS 태블릿": False, "관리자 PC 보기": False, "관리자 PC 고치기": True}


def test_대조군_취소가_없는_주문은_취소_목록이_빈다(client) -> None:
    lead, sales, _cs, _admin = _people()
    plain, keys = _order("보통기록가짜")
    _take(client, plain, keys[:1])
    page = _get(client, sales, SHEET.format(plain), TABLET)
    assert _log_keys(page) == {"keys": list(keys), "cancel_keys": []} and "data-foms-sheet-parts" not in _box_attrs(page)
    assert _log_keys(_get(client, lead, SHEET.format(plain), TABLET)) == {"keys": list(keys), "cancel_keys": []}


# --------------------------------------------------------------------------- #
# 진짜 작업 시트 HTML 위에서 [바뀐 기록 보기]를 눌러 머리 글을 읽는다(Node · 가짜 DOM)
# --------------------------------------------------------------------------- #
NODE_TOGGLE = r"""
const fs = require('fs');
const vm = require('vm');
const { fakeDom } = require(process.argv[2]);
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[3], 'utf8'));
const items = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
const document = {
  body, querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => D.makeEl(t), createTextNode: (t) => ({ tag: null, children: [], parentNode: null, textContent: String(t) }),
  addEventListener: (t, f) => { (D.docListeners[t] = D.docListeners[t] || []).push(f); }, contains: (n) => body.contains(n),
};
const ctx = { console, document, CustomEvent: function CustomEvent() {},
  fetch: (url) => (url === process.argv[6] ? Promise.resolve({ json: () => Promise.resolve({ success: true, data: { items } }) })
    : Promise.reject(new Error('모르는 주소 ' + url))) };
ctx.window = ctx;
vm.createContext(ctx);
const js = fs.readFileSync(process.argv[5], 'utf8');
vm.runInContext(js, ctx);
vm.runInContext(js, ctx); // 셸이 화면을 다시 끼우면 같은 JS 가 또 돈다 — 그래도 한 번 누르면 한 번만 펼친다
D.dispatch(body.querySelector('[data-foms-sheet-loglink]'), 'click');
setTimeout(() => {
  const list = body.querySelector('[data-foms-sheet-log]');
  if (list.hidden) { throw new Error('한 번 눌렀는데 목록이 도로 접혔다 — 누름이 두 벌로 묶였다'); }
  process.stdout.write(JSON.stringify(list.children.map((li) => li.textContent.split(':')[0])));
}, 40);
"""


def _heads(tmp_path: Path, html: str, items: list[dict], name: str, history: str) -> list[str]:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    script, page, data = tmp_path / "toggle.js", tmp_path / f"{name}.html", tmp_path / f"{name}.json"
    script.write_text(NODE_TOGGLE, encoding="utf-8")
    page.write_text(html, encoding="utf-8")
    data.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run([node, str(script), str(FAKE_DOM), str(page), str(data), str(SHEET_PARTS), history], capture_output=True, text=True,
                          encoding="utf-8", timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_읽기만_하는_사람이_누른_바뀐_기록_머리가_쓰는_사람과_같다(client, tmp_path) -> None:
    lead, sales, cs, admin = _people()
    oid, _keys = _seed(client, sales)
    _login(client, lead, TABLET)
    items = client.get(HISTORY, query_string={"order_id": oid}).get_json()["data"]["items"]
    url = SHEET.format(oid)
    heads = {name: _heads(tmp_path, _get(client, who, url, cookies), items, name, f"{HISTORY}?order_id={oid}")
             for name, who, cookies in (("lead", lead, TABLET), ("sales", sales, TABLET), ("cs", cs, TABLET), ("admin_pc", admin, PC))}
    assert heads["lead"] == ["재단 취소된 도면", "재단 도면 1/2"]  # 대조군 — 쓰는 사람(지금도 이 글, 지금 도면에 없는 장이 앞)
    for name in ("sales", "cs", "admin_pc"):
        assert heads[name] == heads["lead"], (name, heads[name])  # 옛: ["재단 옛 도면", "재단 옛 도면"]


# --------------------------------------------------------------------------- #
# 이어 붙임 · 핀
# --------------------------------------------------------------------------- #
def test_목록_칸에서_번호_자료를_읽고_핀을_올렸다() -> None:
    js = SHEET_PARTS.read_text(encoding="utf-8")
    assert "list.getAttribute('data-foms-sheet-log-keys')" in js and "d.keys || [], d.cancel_keys || []" in js
    sheet = (ROOT / "templates/production/sheet.html").read_text(encoding="utf-8")
    assert "data-foms-sheet-log-keys=" in sheet and "'keys': order.current_keys, 'cancel_keys': order.cancel_keys" in sheet
    assert "'keys': order.current_keys} %}" not in sheet and "cancel_keys=order.cancel_keys" not in sheet  # 손 체크 자료엔 안 싣는다
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    assert f"foms-production-sheet-parts.js') }}}}" in sheet
    assert scripts.count(f"foms-production-sheet-parts.js') }}}}") == 2
    # PC 로 연 작업 시트에서 도면 목록 창으로 쓰고 닫으면 다시 받은 시트의 번호 자료도 옮겨 온다(옛 손 체크 자료 copyAttr 와 같은 몫)
    write = (ROOT / "static/js/production/foms-production-pc-sheet-write.js").read_text(encoding="utf-8")
    assert "if (log && nlog) { copyAttr(log, nlog, 'data-foms-sheet-log-keys'); }" in write
    for text in (sheet, scripts):
        assert f"foms-production-pc-sheet-write.js') }}}}" in text
