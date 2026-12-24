"""PC 도면 목록 창 엣지 공정에도 장마다 색 이름표(사장님 2026-12-02 답 239 (가), 글자 그대로 "(가) PC 도면 목록 창에도 이름표" —
질문 창 설명 "PC 에서 엣지 공정을 볼 때도 색 이름을 크게 보입니다").

태블릿 엣지 카드 이름표(답 220 ~ 227 · 234)와 같은 규칙 — 판정은 서버 :func:`foms.services.production.part_color.card_color` 하나:
색 이름 굵게 크게(22px) · 네 색(화이트 · 클린화이트 · 포그그레이 · 샌드그레이, 띄어쓰기 무시) 밖은 빨간 글 · 색이 둘이면 둘 다(드문 쪽만
빨강) · 없으면 "색은 도면에서 확인해 주세요"(작은 회색 글). 차례 · "같은 색 N장"은 넣지 않는다(창 줄 차례 = 도면 번호 그대로).
자리는 줄 가운데 칸 맨 위(도면 번호 · 품목 줄 위) — 그림 칸(80px) 높이 안이라 줄 높이가 그대로다(실화면으로 잼). 다른 공정 창은 그대로
(자료에 ``color`` 칸이 없다).

이름 · 번호는 모두 지어낸 값이다.

2026-12-10: 엣지는 보기만 하는 파트가 되어 PC 첫 화면 줄에서 엣지 칸이 빠졌고(창 자료 API 는 그대로 열린다), 재단 창도 같은 색 이름표를
단다(``part_constants.COLOR_LABEL_PARTS``). 그래서 '진짜 PC 화면' 시험은 엣지 대신 재단 칸을 눌러 읽고, 대조군은 조립 · 검수다.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from foms.services.production.pc_sheet import build_part_sheet
from tests.domains.test_production_item_cancel_tag_1202 import _cohort, _get, _login, _order, _user  # noqa: F401  _cohort = 준비물
from tests.support.production_factory_seed import PC

ROOT = Path(__file__).resolve().parents[2]
PROD_JS = ROOT / "static/js/production"
PC_SHEET = PROD_JS / "foms-production-pc-sheet.js"
FAKE_DOM = ROOT / "tests/support/production_fake_dom.js"
PC_CSS = ROOT / "static/css/contexts/production/pc.css"
API = "/api/production/part-sheet"
NONE_TEXT = "색은 도면에서 확인해 주세요"
PC_PIN = "20261224a"  # 12-03 p: 영어 보기 PC · 12-02 x: 막힘 칸에서 온 날짜 탭은 그 공정 창을 바로(test_production_pc_open_sheet_1202) · 12-02 w: 엣지 창 색 이름표(이 시험)
CSS_PIN = "20261210ev"  # 12-03 q: 영어 보기 고침 넷(답 264 · 265) · 12-03 p: 영어 보기 PC 위 줄 칸 사이(영어만) · 12-02 w: 엣지 창 색 이름표(이 시험)


def _sd() -> dict:
    """도면 다섯 — 포그 그레이(넷 안, 띄어 씀) · 메이플(드문 색) · 두 품목 이은 장(색 둘) · 클린화이트 · 못 이은 장(품목 셋이라 색 모름)."""
    uids = ("idx:0", "idx:1", "idx:2")  # uid 없는 품목 = 자리 참조(drawing_confirm_partial.item_ref)
    items = [{"product_name": "안방 붙박이장", "spec_width": "2400", "color": "포그 그레이"},
             {"product_name": "화장대", "spec_width": "1200", "color": "메이플"},
             {"product_name": "거실 선반장", "spec_width": "1800", "color": "클린화이트"}]
    links = ([uids[0]], [uids[1]], [uids[0], uids[1]], [uids[2]], None)
    files = [{"key": f"o/e{j}.png", "filename": f"e{j}.png", **({"item_uids": list(link)} if link else {})}
             for j, link in enumerate(links)]
    return {"items": items, "drawing_current_files": files, "production": {"steps": []}}


def _segs(sheet: dict) -> list:
    return [[(s["text"], s["rare"]) for s in r["color"]["segs"]] for r in sheet["rows"]]


def test_엣지_창_줄마다_색_이름표_자료() -> None:
    sheet = build_part_sheet(_sd(), [], "edge", hold_active=False)
    assert _segs(sheet) == [
        [("포그 그레이", False)],  # 띄어쓰기 무시 — 넷 안이라 지금 글자색
        [("메이플", True)],  # 넷 밖 = 빨강
        [("포그 그레이", False), ("메이플", True)],  # 색이 둘이면 둘 다, 드문 쪽만 빨강
        [("클린화이트", False)],
        [("포그 그레이", False), ("메이플", True), ("클린화이트", False)],  # 못 이은 장(품목 셋) = 품목 색 모두(사장님 2026-12-18)
    ]
    assert [r["label"] for r in sheet["rows"]] == [f"도면 {j}/5" for j in range(1, 6)]  # 차례 그대로(색끼리 모으지 않는다)
    assert all(r["color"]["n"] == 0 and r["color"]["run"] == "" for r in sheet["rows"])  # "같은 색 N장" 없음


def test_못_이은_장도_품목이_하나면_그_색_태블릿_카드와_같은_규칙() -> None:
    sd = {"items": [{"product_name": "현관 신발장", "color": "화이트"}], "drawing_current_files": [{"key": "o/one.png"}]}
    assert _segs(build_part_sheet(sd, [], "edge", hold_active=False)) == [[("화이트", False)]]
    sd["items"][0]["color"] = "LX 하우시스 PET 무광 스톤 그레이 (도어 유광 · 몸통 무광)"  # 손으로 길게 적은 글 = 쪼개지 않고 통째 빨강
    assert _segs(build_part_sheet(sd, [], "edge", hold_active=False)) == [[(sd["items"][0]["color"], True)]]


def test_대조군_다른_공정_창_자료에는_색_칸이_없다() -> None:
    for part in ("assemble", "inspect"):
        sheet = build_part_sheet(_sd(), [], part, hold_active=False)
        assert all("color" not in r for r in sheet["rows"]), part


def test_재단_창_자료에도_같은_색_이름표가_있고_엣지_줄에는_단추가_없다() -> None:
    """사장님 2026-12-10 "재단 탭에서도 엣지 탭처럼 위에 컬러 표기" · "엣지는 보여주기만" — 재단 창 = 엣지와 같은 색 칸, 엣지 창 줄은 act 없음."""
    cut = build_part_sheet(_sd(), [], "cut", hold_active=False)
    edge = build_part_sheet(_sd(), [], "edge", hold_active=False)
    assert _segs(cut) == _segs(edge) and all(r["color"]["n"] == 0 and r["color"]["run"] == "" for r in cut["rows"])
    assert all(r["act"] is None for r in edge["rows"]) and edge["all"] is False and edge["hand_off"] is False
    assert any(r["act"] is not None for r in cut["rows"])  # 대조군: 재단 줄은 그대로 누를 수 있다


def test_창_API_엣지_재단만_색_이름표(client) -> None:
    admin = _user("정관리가짜", role="ADMIN")
    oid, keys = _order("색창가짜")  # 품목 셋 모두 "화이트 오크"(넷 밖) — 품목마다 도면 한 장
    _login(client, admin, PC)
    edge = client.get(f"{API}?order_id={oid}&part=edge").get_json()["data"]
    assert [r["color"]["segs"] for r in edge["rows"]] == [[{"text": "화이트 오크", "rare": True}]] * 3
    cut = client.get(f"{API}?order_id={oid}&part=cut").get_json()["data"]
    assert [r["key"] for r in cut["rows"]] == list(keys)
    assert [r["color"]["segs"] for r in cut["rows"]] == [[{"text": "화이트 오크", "rare": True}]] * 3  # 재단도 같은 이름표(2026-12-10)
    asm = client.get(f"{API}?order_id={oid}&part=assemble").get_json()["data"]
    assert [r["key"] for r in asm["rows"]] == list(keys) and all("color" not in r for r in asm["rows"])


# --------------------------------------------------------------------------- #
# 진짜 PC 첫 화면 위에서 엣지 · 재단 칸을 눌러 창 줄을 읽는다(Node · 가짜 DOM)
# --------------------------------------------------------------------------- #
NODE_OPEN = r"""
const fs = require('fs');
const vm = require('vm');
const { fakeDom } = require(process.argv[2]);
const D = fakeDom();
const body = D.parse(fs.readFileSync(process.argv[3], 'utf8'));
const want = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
function textNode(t) { return { tag: null, children: [], parentNode: null, textContent: String(t) }; }
function made(node) {
  Object.defineProperty(node, 'textContent', {
    get() { return this.children.map((c) => c.textContent).join(''); },
    set(v) { this.children = []; if (String(v)) { this.appendChild(textNode(v)); } },
  });
  return node;
}
const document = {
  body, querySelector: (s) => body.querySelector(s), querySelectorAll: (s) => body.querySelectorAll(s),
  createElement: (t) => made(D.makeEl(t.toLowerCase())), createTextNode: textNode,
  addEventListener: (t, f) => { (D.docListeners[t] = D.docListeners[t] || []).push(f); }, contains: (n) => body.contains(n),
};
const reply = (data) => Promise.resolve({ ok: true, status: 200, json: () => Promise.resolve(data) });
const ctx = { console, document, setTimeout, clearTimeout, CustomEvent: function CustomEvent() {}, fetch: (url) => {
  const u = new URL(url, 'http://127.0.0.1');
  if (u.pathname === '/api/production/part-history') { return reply({ success: true, data: { items: [] } }); }
  return reply({ success: true, data: want.sheets[u.searchParams.get('part')] });
} };
ctx.window = ctx;
vm.createContext(ctx);
for (const rel of want.js) { vm.runInContext(fs.readFileSync(rel, 'utf8'), ctx); }
const row = body.querySelectorAll('[data-foms-home-dayrow]').find((n) => n.getAttribute('data-foms-home-dayrow') === String(want.oid));
const box = body.querySelector('[data-foms-pc-sheet-box]');
const out = {};
(async () => {
  for (const part of ['cut', 'assemble']) {
    D.dispatch(row.querySelector(`[data-foms-pc-sheet="${part}"]`), 'click');
    await new Promise((r) => setTimeout(r, 30));
    out[part] = box.querySelector('[data-foms-pc-sheet-rows]').children.map((li) => {
      const main = li.querySelector('.fpc-sheet__main');
      const c = li.querySelector('.fpc-sheet__color');
      return { first: main.children[0].getAttribute('class'), cls: c ? c.getAttribute('class') : null, text: c ? c.textContent : null,
        rare: c ? c.querySelectorAll('.is-rare').map((s) => s.textContent) : null, nm: li.querySelector('.fpc-sheet__nm').textContent };
    });
    D.dispatch(box.querySelector('.fpc-sheet__x'), 'click');
  }
  process.stdout.write(JSON.stringify(out));
})().catch((e) => { process.stderr.write(String(e && e.stack || e)); process.exit(1); });
"""


def _open(tmp_path: Path, html: str, want: dict) -> dict:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node 없음")
    script, page, data = tmp_path / "open.js", tmp_path / "pc.html", tmp_path / "want.json"
    script.write_text(NODE_OPEN, encoding="utf-8")
    page.write_text(html, encoding="utf-8")
    data.write_text(json.dumps(want, ensure_ascii=False), encoding="utf-8")
    proc = subprocess.run([node, str(script), str(FAKE_DOM), str(page), str(data)], capture_output=True, text=True, encoding="utf-8",
                          timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def test_진짜_PC_화면에서_재단_창만_줄_맨_위에_이름표(client, tmp_path) -> None:
    from db import db_session  # noqa: PLC0415
    from models import Order  # noqa: PLC0415

    admin = _user("정관리가짜", role="ADMIN")
    oid, _keys = _order("색화면가짜")
    order = db_session.get(Order, oid)
    sd = json.loads(json.dumps(order.structured_data))
    sd["items"][0]["color"], sd["items"][1]["color"] = "포그그레이", "샌드 그레이"  # 넷 안 둘 · 셋째는 "화이트 오크"(넷 밖) 그대로
    sd["drawing_current_files"][2].pop("item_uids")  # 셋째 장은 못 이음(품목 셋) — 품목 색 모두
    order.structured_data = sd
    db_session.commit()
    day = order.erp_construction_date
    html = _get(client, admin, f"/erp/production/home?day={day}", PC)
    sheets = {part: client.get(f"{API}?order_id={oid}&part={part}").get_json()["data"] for part in ("cut", "assemble")}
    js = [str(PROD_JS / "foms-production-sheet-parts.js"), str(PC_SHEET)]
    out = _open(tmp_path, html, {"oid": oid, "sheets": sheets, "js": js})
    assert [(r["cls"], r["text"], r["rare"]) for r in out["cut"]] == [
        ("fpc-sheet__color", "포그그레이", []), ("fpc-sheet__color", "샌드 그레이", []),
        ("fpc-sheet__color", "포그그레이 · 샌드 그레이 · 화이트 오크", ["화이트 오크"])]  # 못 이은 장 = 품목 색 모두(2026-12-18)
    assert all(r["first"] == r["cls"] for r in out["cut"])  # 줄 가운데 칸 맨 위(도면 번호 · 품목 줄 위)
    assert [r["nm"][:6] for r in out["cut"]] == ["도면 1/3", "도면 2/3", "도면 3/3"]  # 차례 그대로
    assert all(r["cls"] is None and r["first"] == "fpc-sheet__nm" for r in out["assemble"])  # 대조군 — 조립 창은 그대로
    assert 'data-foms-pc-sheet="edge"' not in html  # 엣지 칸은 첫 화면 줄에서 빠졌다(보기만, 2026-12-10)


def test_빨간_글은_넷_밖_색만(client, tmp_path) -> None:
    admin = _user("정관리가짜", role="ADMIN")
    oid, _keys = _order("빨강화면가짜")  # 셋 모두 "화이트 오크"
    from db import db_session  # noqa: PLC0415
    from models import Order  # noqa: PLC0415

    order = db_session.get(Order, oid)
    sd = json.loads(json.dumps(order.structured_data))
    sd["drawing_current_files"][0]["item_uids"] = [sd["items"][0]["uid"], sd["items"][1]["uid"]]
    sd["items"][0]["color"] = "화이트"  # 첫 장 = 화이트 · 화이트 오크(색 둘, 드문 쪽만 빨강)
    order.structured_data = sd
    db_session.commit()
    html = _get(client, admin, f"/erp/production/home?day={order.erp_construction_date}", PC)
    sheets = {part: client.get(f"{API}?order_id={oid}&part={part}").get_json()["data"] for part in ("cut", "assemble")}
    out = _open(tmp_path, html, {"oid": oid, "sheets": sheets, "js": [str(PROD_JS / "foms-production-sheet-parts.js"), str(PC_SHEET)]})
    assert [(r["text"], r["rare"]) for r in out["cut"]] == [
        ("화이트 · 화이트 오크", ["화이트 오크"]), ("화이트 오크", ["화이트 오크"]), ("화이트 오크", ["화이트 오크"])]


# --------------------------------------------------------------------------- #
# 정적 — CSS 크기 · 빨강 · 핀, 안내 글은 태블릿 이름표와 같은 글
# --------------------------------------------------------------------------- #
def test_이름표_CSS_는_태블릿과_같은_크기_굵기_빨강이고_PC_글자를_줄이지_않는다() -> None:
    css = PC_CSS.read_text(encoding="utf-8")
    rule = re.search(r"\.fpc-sheet__color \{([^}]*)\}", css).group(1)
    assert "font-size: calc(22px * var(--foms-fs, 1))" in rule and "font-weight: 800" in rule  # 태블릿 .pp-colorhd > b 와 같은 값
    assert re.search(r"\.fpc-sheet__color \.is-rare \{ color: var\(--fpc-danger-ink\); \}", css)
    none = re.search(r"\.fpc-sheet__color\.is-none \{([^}]*)\}", css).group(1)
    assert "font-size: calc(16px * var(--foms-fs, 1))" in none and "color: var(--fpc-text2)" in none
    tokens = dict(re.findall(r"(--f(?:ph|pc)-danger(?:-ink)?):\s*([^;]+);", css + (ROOT / "static/css/contexts/production/home.css").read_text(
        encoding="utf-8")))
    assert tokens["--fpc-danger-ink"].strip() == tokens["--fph-danger"].strip()  # 태블릿 빨강과 같은 색
    js = PC_SHEET.read_text(encoding="utf-8")
    macro = (ROOT / "templates/production/partials/home_parts.html").read_text(encoding="utf-8")
    assert f"'{NONE_TEXT}'" in js and f"{{% else %}}{NONE_TEXT}{{% endfor %}}" in macro  # 안내 글 = 태블릿 이름표와 같은 글
    assert "if (r.color) { main.appendChild(colorNode(r.color)); }" in js and "s.rare ? 'is-rare' : ''" in js


def test_핀을_올렸다() -> None:
    sheet = (ROOT / "templates/production/sheet.html").read_text(encoding="utf-8")
    scripts = (ROOT / "templates/production/partials/home_scripts.html").read_text(encoding="utf-8")
    styles = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
    assert f"foms-production-pc-sheet.js') }}}}?v={PC_PIN}" in sheet and f"foms-production-pc-sheet.js') }}}}?v={PC_PIN}" in scripts
    assert f"css/contexts/production/pc.css') }}}}?v={CSS_PIN}" in sheet and f"css/contexts/production/pc.css') }}}}?v={CSS_PIN}" in styles
