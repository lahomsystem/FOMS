"""온톨로지 탭 '지식 연결 현황'(관리자만) — 글 · 0개 줄 숨김 · 표 2 숨김 · 30개 전 안내 · 관리자만 켜짐 · 읽기 규칙.

화면 글 정본은 작업 카드 w-1212-d1c98f5f 의 시안이다. 순수 함수는 node 로, 그리기는 가짜 DOM 으로 부른다.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.domains.test_brain_ds_onto import _client, _get, _scripts, _switch, ids  # noqa: F401  (ids 는 fixture)
from tests.support.node_pure_call import node_eval

ROOT = Path(__file__).resolve().parents[2]
LINKING = ROOT / "static/js/brain/ds/ds-onto-linking.js"
VIEW = ROOT / "static/js/brain/ds/ds-onto-view.js"
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
MAKER = "agent:cs_handoff_learning"


def _cell(new, linked, pct):
    return {"new": new, "linked": linked, "pct": pct}


def _linking(after_human=0, with_effect=True, split=None):
    out = {"unlinked": 12, "same_day_split": {MAKER: split if split is not None else {
        "steady_auto": _cell(40, 30, 75.0), "steady_human": _cell(10, 6, 60.0),
        "batch": _cell(0, 0, None), "old": _cell(70, 20, 28.6)}}}
    if with_effect:
        out["day_link_effect"] = {MAKER: {
            "human": {"before": _cell(53, 0, 0.0), "after": _cell(after_human, after_human // 2, 50.0 if after_human else None)},
            "auto": {"before": _cell(80, 60, 75.0), "after": _cell(12, 9, 75.0)}}}
    return out


def _node(expr, data=None):
    return node_eval(LINKING, expr, data)


@NODE
def test_split_rows_hide_zero_rows_and_keep_the_order():
    rows = _node("v.splitRows(data)", _linking())
    assert [r["label"] for r in rows] == ["평소 · AI가 바로 반영", "평소 · 사람이 승인", "옛 지식(11월 27일 전)"]  # 묶음 0개는 숨김
    assert rows[0] == {"key": "steady_auto", "label": "평소 · AI가 바로 반영", "total": 40, "linked": 30, "pct": "75%"}
    assert _node("[v.splitRows({}), v.splitRows(null)]") == [[], []]
    # '평소' 두 줄은 0개여도 남는다(안내 글 '위 두 줄') — 운영 12-14 처럼 사람 승인 평소 지식이 0개일 때
    zero_human = _linking(split={"steady_auto": _cell(17, 12, 71), "steady_human": _cell(0, 0, None),
                                 "batch": _cell(53, 21, 40), "old": _cell(0, 0, None)})
    got = _node("v.splitRows(data)", zero_human)
    assert [(r["key"], r["pct"]) for r in got] == [("steady_auto", "71%"), ("steady_human", "—"), ("batch", "40%")]


@NODE
def test_effect_rows_and_texts():
    rows = _node("v.effectRows(data)", _linking(after_human=10))
    assert [(r["label"], r["before"], r["after"]) for r in rows] == [
        ("사람이 승인한 지식", "53개 중 0개(0%)", "10개 중 5개(50%)"),
        ("AI가 바로 반영한 지식(비교)", "80개 중 60개(75%)", "12개 중 9개(75%)")]
    assert _node("v.effectText({new: 0, linked: 0, pct: null})") == "0개"
    assert _node("v.effectRows(data)", _linking(with_effect=False)) == []  # 서버 칸이 없으면 표 2 줄이 없다


@NODE
def test_wait_line_shows_only_under_thirty():
    assert _node("v.waitLine(data)", _linking(after_human=7)) == "켠 뒤 지식이 30개가 되면 효과를 판정합니다. 지금은 7개입니다."
    assert _node("v.waitLine(data)", _linking(after_human=29)).endswith("지금은 29개입니다.")
    assert _node("v.waitLine(data)", _linking(after_human=30)) == ""
    assert _node("v.waitLine(data)", _linking(with_effect=False)) == ""
    assert _node("[v.unlinkedLine({unlinked: 12}), v.unlinkedLine({}), v.unlinkedLine(null)]") == [
        "지금 연결 안 된 지식은 12개입니다.", "", ""]


_FAKE = r"""
const kids = (x) => (Array.isArray(x) ? x : x == null ? [] : [x]);
const node = (tag, text, children) => ({ tag, text: text || '', children: kids(children) });
global.window = { FOMS_BRAIN_DOM: { el: (tag, o) => node(tag, (o || {}).text, (o || {}).children) },
  FOMS_DS_ONTO_KIT: {
    crumbs: (items) => node('nav', items.map((i) => i.text).join(' › ')),
    table: (heads, rows) => node('table', heads.join('|'), rows),
    cell: (text) => node('td', text),
    section: (title, _x, body) => node('section', title, body),
    emptyLine: (text) => node('p', text) } };
require(process.argv[1]);
const out = [];
const walk = (n) => { if (!n) return; if (n.text) out.push(n.tag + ':' + n.text); n.children.forEach(walk); };
window.FOMS_DS_ONTO_LINKING.render(JSON.parse(require('fs').readFileSync(0, 'utf8'))).forEach(walk);
process.stdout.write(JSON.stringify(out));
"""


def _drawn(linking):
    out = subprocess.run(["node", "-e", _FAKE, str(LINKING)], input=json.dumps(linking, ensure_ascii=False),
                         capture_output=True, text=True, encoding="utf-8", timeout=60, check=True).stdout
    return json.loads(out)


@NODE
def test_render_draws_the_screen_words_of_the_mockup():
    got = _drawn(_linking(after_human=7))
    for want in ("nav:온톨로지 › 지식 연결 현황", "h1:지식 연결 현황", "p:새 지식이 생긴 그날 다른 지식과 연결됐는지 봅니다.",
                 "p:지금 연결 안 된 지식은 12개입니다.", "section:AI가 상담에서 학습한 지식 · 최근 30일",
                 "table:구분|새 지식|그날 연결|비율",
                 "p:묶음은 10분 안에 20개 넘게 한꺼번에 들어온 지식이고, 옛 지식은 자동 연결을 켜기 전에 생긴 지식입니다. 평소 실력은 위 두 줄로 봅니다.",
                 "section:낮 연결을 켠 효과 · 12월 12일부터", "table:구분|켜기 전(11.27~12.11)|켠 뒤(12.12~)",
                 "td:53개 중 0개(0%)", "td:사람이 승인한 지식", "td:AI가 바로 반영한 지식(비교)",
                 "p:낮 연결은 사람이 승인한 지식만 연결합니다. 아랫줄은 낮 연결과 상관없어 비교용입니다.",
                 "p:켠 뒤 지식이 30개가 되면 효과를 판정합니다. 지금은 7개입니다."):
        assert want in got, want
    assert "td:한꺼번에 들어온 묶음" not in got  # 0개 줄 숨김


@NODE
def test_render_hides_table_two_without_server_field_and_the_wait_line_after_thirty():
    got = _drawn(_linking(with_effect=False))
    assert not [t for t in got if "낮 연결" in t or "판정합니다" in t]
    done = _drawn(_linking(after_human=40))
    assert "section:낮 연결을 켠 효과 · 12월 12일부터" in done and not [t for t in done if "판정합니다" in t]
    empty = _drawn(_linking(split={}, with_effect=False))
    assert "p:최근 30일 안에 상담에서 학습한 지식이 없습니다." in empty and not [t for t in empty if t.startswith("table:구분|새 지식")]


@NODE
def test_pick_kind_linking_reads_and_writes_the_address():
    assert node_eval(VIEW, "[v.pickFromQuery('?tab=onto&kind=linking'), v.pickQuery({kind: 'linking', id: 'all'})]") == [
        {"kind": "linking", "id": "all"}, "tab=onto&kind=linking"]


def test_only_admin_gets_the_link_and_the_script(app, ids, monkeypatch):  # noqa: F811
    _switch(monkeypatch, "brain_ui")
    resp, body, _names = _get(app, _client(app, ids["admin"]), "/brain?tab=onto&kind=linking")
    assert resp.status_code == 200 and 'data-quality-url="/api/brain/quality"' in body
    assert "ds-onto-linking.js" in _scripts(body) and _scripts(body).index("ds-onto-linking.js") < _scripts(body).index("ds-onto.js")
    for who in ("cs_mgr",):
        resp, body, _names = _get(app, _client(app, ids[who]), "/brain?tab=onto")
        assert resp.status_code == 200 and "data-quality-url" not in body and "ds-onto-linking.js" not in body, who
    resp, body, _names = _get(app, _client(app, ids["admin"]), "/brain?tab=map")
    assert "data-quality-url" not in body and "ds-onto-linking.js" not in body  # 유형 지도 보기엔 싣지 않는다


def test_source_reads_only_through_the_dom_helper_and_the_screen_words_are_plain():
    text = LINKING.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.strip().startswith(("*", "/*", "//")))
    assert "fetch(" not in code and ".innerHTML" not in code and ".style." not in code and "$(" not in code
    assert len(text.splitlines()) <= 300
    main = (ROOT / "static/js/brain/ds/ds-onto.js").read_text(encoding="utf-8")
    assert "dom.getJson(ctx.qualityUrl)" in main and "res.data.linking" in main
    kit = (ROOT / "static/js/brain/ds/ds-onto-kit.js").read_text(encoding="utf-8")
    assert "'data-onto-kind': 'linking'" in kit and "fb-onto-link" in kit
