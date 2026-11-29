"""새 온톨로지 화면(판 ⑩ — 설계서 2026-11-14-foms-graft 3.2 · 3.8 · 5.2 ~ 5.4) — 서버가 그리는 자리 · 보기 둘 · 순수 함수.

- 스위치 켬: ``?tab=onto`` · ``?tab=map`` 이 ``brain/ds/onto.html`` 하나로 200(ADMIN · 화면 여는 MANAGER) · 왼쪽 · 가운데 · 오른쪽 자리 ·
  인라인 스타일 0 · 스크립트는 defer + 내용 지문 핀 · 옛 온톨로지 스크립트(brain-onto*.js · brain-page.js)는 싣지 않는다.
- 유형 지도 보기: 옛 조각(tab_map.html) · brain-map.js · brain.css 를 그대로 싣고, 그림 라이브러리는 <script> 로 싣지 않는다.
- 순수 함수(node): 진짜 API 값으로 왼쪽 목록(ERP 칸은 erp 가 있을 때만) · ERP 물건 머리 줄 · 속성 '지금 칸'은 API 값 그대로 ·
  점수(켜기 전 → 지금) · 아직 못 푸는 질문 · 주소의 고른 것.
- 스위치 끔: 옛 화면 그대로.
합성 계정 · 합성 항목만(``tests.support.brain_screen_support``).
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from contextlib import contextmanager
from pathlib import Path

import pytest
from flask import template_rendered

from db import db_session
from foms.services.brain.ontology_view import ontology_erp_type, ontology_summary
from foms.services.brain.scope import viewer_of
from foms.services.erp_ontology.objects import OBJECT_TYPES, ORDER_PROPS
from foms.services.graft_flags import FLAGS
from tests.support.brain_screen_support import TODAY, world

ROOT = Path(__file__).resolve().parents[2]
VIEW = ROOT / "static/js/brain/ds/ds-onto-view.js"
NODE = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
OLD_DOM_SCRIPTS = ("brain-onto.js", "brain-onto-view.js", "brain-page.js")


@pytest.fixture
def ids(app, monkeypatch):
    for env in FLAGS.values():
        monkeypatch.delenv(f"{env}_ENABLED", raising=False)
        monkeypatch.delenv(f"{env}_COHORT", raising=False)
    return {name: user.id for name, user in world(db_session).items()}


def _client(app, user_id):
    client = app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
    return client


def _switch(monkeypatch, short):
    monkeypatch.setenv(f"{FLAGS[short]}_ENABLED", "1")
    monkeypatch.setenv(f"{FLAGS[short]}_COHORT", "all")


@contextmanager
def _rendered(app):
    names: list[str] = []

    def record(sender, template, context, **extra):
        names.append(template.name)

    template_rendered.connect(record, app)
    try:
        yield names
    finally:
        template_rendered.disconnect(record, app)


def _get(app, client, path):
    with _rendered(app) as names:
        resp = client.get(path)
    return resp, resp.get_data(as_text=True), names


def _scripts(body: str) -> list[str]:
    return re.findall(r'<script src="/static/js/brain/(?:ds/)?([\w-]+\.js)\?v=[0-9a-f]{12}" defer></script>', body)


BASE = ["brain-view.js", "brain-dom.js", "ds-shell.js", "ds-onto-view.js", "ds-onto-kit.js"]


def test_switch_on_draws_the_onto_view_in_its_places(app, ids, monkeypatch):
    _switch(monkeypatch, "brain_ui")
    for who in ("admin", "cs_mgr"):
        resp, body, names = _get(app, _client(app, ids[who]), "/brain?tab=onto")
        assert resp.status_code == 200 and names[0] == "brain/ds/onto.html", who
        assert 'style="' not in body and "onclick" not in body and "<script>" not in body.split("</head>")[1]
        places = ['aria-label="온톨로지 목록" data-ds-onto-side', "data-ds-onto-find", "data-ds-onto-nav", 'id="ds-main"',
                  'data-ds-onto data-ds-onto-view="onto"', "data-ds-onto-detail", 'aria-label="점검 질문" data-ds-onto-aside',
                  "data-ds-onto-cq", "data-ds-onto-source hidden"]
        assert [body.index(p) for p in places] == sorted(body.index(p) for p in places), who
        assert 'data-onto-url="/api/brain/ontology"' in body and 'data-page-url="/brain"' in body
        assert "이 화면은 보기 전용입니다. 지식 종류와 항목을 바꾸려면 개발 담당자에게 요청해 주세요." in body
        assert _scripts(body) == BASE + ["ds-onto-detail.js", "ds-onto.js"], who
        assert not [n for n in OLD_DOM_SCRIPTS + ("brain-map.js",) if f"/{n}?" in body]
        assert "contexts/brain/brain.css" not in body and "vendor/cytoscape" not in body
        assert re.search(r"css/contexts/brain/ds/brain-ds-onto\.css\?v=[0-9a-f]{12}", body)
        side = body[body.index("data-ds-onto-side"):body.index("</nav>", body.index("data-ds-onto-side"))]
        assert 'href="/brain?tab=map" data-ds-nav="map"' in side and 'href="/brain?tab=onto" data-ds-nav="onto"' in side


def test_map_view_loads_the_old_map_part_as_is(app, ids, monkeypatch):
    _switch(monkeypatch, "brain_ui")
    resp, body, names = _get(app, _client(app, ids["admin"]), "/brain?tab=map")
    assert resp.status_code == 200 and names[0] == "brain/ds/onto.html"
    assert 'data-ds-onto-view="map"' in body and "data-ds-onto-detail" not in body and 'style="' not in body
    assert "data-brain-map-canvas" in body and "data-brain-map-type=" in body and "연결 종류별 선 색" in body
    assert re.search(r"css/contexts/brain/brain\.css\?v=[0-9a-f]{12}", body)
    scripts = _scripts(body)
    assert scripts == BASE + ["ds-onto.js", "ds-onto-map.js", "brain-map.js"]  # 이음새가 그림 스크립트보다 먼저
    assert not [t for t in re.findall(r"<(?:script|link)[^>]*>", body) if "vendor/cytoscape" in t]  # 열 때만 import()
    assert re.search(r'data-cytoscape-url="/static/vendor/cytoscape-3\.34\.4\.esm\.min\.js\?v=[0-9a-f]{12}"', body)
    assert 'data-type-map-url="/api/brain/type-map"' in body
    side = body[body.index("data-ds-onto-side"):body.index("</nav>", body.index("data-ds-onto-side"))]
    assert re.search(r'is-selected" href="/brain\?tab=map"[^>]*aria-current="page"', side)


def test_switch_off_keeps_the_old_screen(app, ids):
    client = _client(app, ids["admin"])
    for tab in ("onto", "map"):
        resp, body, names = _get(app, client, f"/brain?tab={tab}")
        assert resp.status_code == 200 and names[0] == "brain/index.html", tab
        assert "data-ds-onto" not in body and "brain-onto.js" in body and "ds-onto" not in body


# ── 순수 함수(node) — 진짜 API 값으로 ─────────────────────────────────────
def _node(expr: str, data: object = None):
    """node 로 순수 함수를 부른다 — 값은 표준 입력으로(명령 줄 길이 상한을 넘지 않게)."""
    script = (f"const v = require({json.dumps(str(VIEW))});"
              "const data = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], input=json.dumps(data, ensure_ascii=False), capture_output=True,
                         text=True, encoding="utf-8", timeout=60, check=True).stdout
    return json.loads(out)


@pytest.fixture
def summaries(app, ids):
    from models import User

    viewer = viewer_of(db_session.get(User, ids["admin"]))
    return {"off": ontology_summary(db_session, viewer, today=TODAY),
            "on": ontology_summary(db_session, viewer, today=TODAY, erp=True)}


@NODE
def test_nav_model_draws_erp_parts_only_when_the_api_sends_them(summaries):
    off, on = _node("[v.navModel(data.off), v.navModel(data.on)]", summaries)
    assert off["erp"] is None and [d["kind"] for d in off["defs"]] == ["links", "actions", "cq"]
    assert [d["label"] for d in on["defs"]] == ["연결 종류", "업무 종류", "동작 종류", "점검 질문"]
    assert [t["type"] for t in on["erp"]] == [o.type for o in OBJECT_TYPES]
    assert on["erp"][0] == {"type": "erp:order", "label": "주문", "sub": "orders", "icon": "cube"}
    assert off["kinds"] == sum(len(g["types"]) for g in summaries["off"]["groups"])
    assert [g["label"] for g in off["groups"]] == [g["label"] for g in summaries["off"]["groups"]]
    cq = summaries["on"]["cq"]
    assert on["defs"][-1]["count"] == f"{cq['answered']} / {cq['total']}"  # 맨 위 숫자 = 맞게 답함(2026-11-29 cq-ruler 9절 질문 2)
    assert off["defs"][0]["count"] == str(len(summaries["off"]["links"]))
    assert _node("v.defaultPick(null)") == {"kind": "type", "id": "product_line"}
    assert (_node("[v.defaultPick(data.off), v.defaultPick(data.on)]", summaries)
            == [{"kind": "type", "id": "product_line"}, {"kind": "erp", "id": "erp:order"}])


@NODE
def test_score_change_and_left_questions_from_the_api(summaries):
    got = _node("[v.score(data.off.cq), v.score(data.on.cq), v.fails(data.on.cq, 5)]", summaries)
    off, on, left = got
    cq = summaries["on"]["cq"]
    assert off["before"] is None and off["change"] == ""
    assert on["before"] == cq["covered_before"] == summaries["off"]["cq"]["covered"]
    assert on["change"] == f"ERP 연결 전 {cq['covered_before']}개, 연결 후 {cq['covered']}개"
    assert on["text"] == f"{cq['answered']} / {cq['total']}" and on["answered"] == cq["answered"]
    linked = sum(1 for r in cq["rows"] if r["covered"] and not r["human"])
    assert on["help"].startswith("AI가 답할 수 있어야 하는 질문 가운데 매주 보는 AI 시험에서 문제를 모두 맞힌 질문 수입니다. "
                                  f"지식이 갖춰진 질문 {linked}개, 담당자 판단 4개")
    short = [r for r in cq["rows"] if r["state"] == "short"]  # 아직 못 푸는 질문 = 상태 '모자람'만
    assert left["total"] == len(short) and [r["id"] for r in left["rows"]] == [r["id"] for r in short[:5]]
    assert all(row["missing"] for row in left["rows"])
    assert not any(r["human"] for r in short)  # 사람이 정함은 '모자람'에 들지 않는다
    pct = summaries["off"]["cq"]["linked_pct"]  # 점수 줄 글에 한 마디(설계서 2026-11-26 온톨로지 잇기 3.1)
    assert _node("[v.linkedText(data), v.linkedText({linked_pct: null}), v.linkedText(null)]", summaries["off"]["cq"]) == [
        f", 다른 지식과 연결된 지식 {pct}%" if pct is not None else "", "", ""]
    assert _node("v.linkedText({linked_pct: 38})") == ", 다른 지식과 연결된 지식 38%"


@NODE
def test_state_chips_and_lines_read_the_right_way(summaries):
    """설계 글 2026-11-29-brain-cq-ruler 6절 — 상태 넷(넷 다 다른 색 · 무채색 없음) · 시험 한 줄 · 연결 칩은 「이름」 연결 n줄 /
    아직 없음('필요 없음'으로 읽히지 않게) · 전체 머리 글."""
    got = _node("[['answered','untested','short','human','bogus'].map(s => v.stateOf({state: s})),"
                " v.examLine({exam: {right: 1, judged: 2}}), v.examLine({exam: null}), v.examLine({human: true}),"
                " v.linkChip({label: '필요', have: true, count: 2}), v.linkChip({label: '필요', have: false, count: 0}),"
                " v.stateSummary({answered: 1, untested: 2, short: 3, human: 4, exam_info: {untagged: 5}}),"
                " v.stateSummary({}), v.fails({rows: [{id: 'Q', state: 'short', needs: [], links: [],"
                " exam: {right: 1, judged: 3}}]}, 5).rows[0].missing]")
    states, half, none, human, have, empty, head, blank, missing = got
    assert [s["text"] for s in states] == ["정답", "시험 전", "지식 부족", "담당자 판단", "지식 부족"]
    assert [s["tone"] for s in states[:4]] == ["success", "warning", "danger", "primary"]  # 넷 다 다름 · 빈 색 없음
    assert (half, none, human) == ("시험 2문제 중 1문제 정답", "시험 문제 없음", "AI가 담당자에게 넘기면 정답")
    assert (have, empty) == ("'필요' 연결 2건", "'필요' 연결 아직 없음")
    assert head == "정답 1, 시험 전 2, 지식 부족 3, 담당자 판단 4. 점검 질문 번호가 정해지지 않은 시험 문제는 5개입니다."
    assert blank.startswith("정답 0, ") and missing == [{"label": "시험 3문제 중 1문제 정답", "erp": False}]
    labels = _node("data.rows.flatMap(r => (r.links || []).map(v.linkChip))", summaries["off"]["cq"])
    assert labels and not any(label.endswith(" 없음") and "아직" not in label for label in labels)
    for path in ("static/js/brain/ds/ds-onto-detail.js", "static/js/brain/brain-onto-view.js"):
        body = (ROOT / path).read_text(encoding="utf-8")
        assert "'지금 상태'" in body and "'답 재료'" not in body, path


@NODE
def test_erp_detail_text_uses_the_api_columns_as_is():
    detail = ontology_erp_type("order")
    got = _node("[v.erpMeta(data), data.props.map(p => [p.column, v.accessTone(p.access)]),"
                " data.actions.map(a => [v.levelTone(a), v.whereIcon(a.where)])]", detail)
    meta, props, actions = got
    assert meta == ["저장 위치 orders 표의 structured_data 항목", "새로 만든 표 없음", f"AI에게 가리는 항목 {detail['masked']}개",
                    f"이 정보를 쓰는 점검 질문 {len(detail['cq'])}개"]
    assert [c for c, _t in props] == [p.column for p in ORDER_PROPS]  # '지금 칸'은 정본 칸 그대로(목업 옛 칸 아님)
    assert not [c for c, _t in props if c in ("orders.status", "orders.customer_name", "orders.phone", "orders.address")]
    tones = dict(zip([p.access for p in ORDER_PROPS], [t for _c, t in props]))
    assert tones["read"] == "" and tones["masked"] == "warning" and tones["money"] == "danger" and tones["action"] == "primary"
    assert len(actions) == len(detail["actions"]) and all(icon != "info-sign" for _tone, icon in actions)
    customer = _node("v.erpMeta(data)", ontology_erp_type("customer"))
    assert customer[0] == "저장 위치 orders 표의 structured_data.parties.customer 항목" and "가리는" not in " ".join(customer)


@NODE
def test_pick_in_the_address_and_nav_filter():
    got = _node("[v.pickFromQuery('?tab=onto&kind=erp&id=erp:visit'), v.pickFromQuery('?kind=links'),"
                " v.pickFromQuery('?kind=bogus&id=x'), v.pickFromQuery('?kind=type'), v.pickFromQuery(''),"
                " v.pickQuery({kind: 'erp', id: 'erp:order'}), v.pickQuery({kind: 'cq', id: 'all'}),"
                " v.matches('주문 품목', '품목'), v.matches('주문', '현장'), v.matches('아무거나', '  '),"
                " v.typeSub({count: 3, standard: 'schema:Product', layers: ['공통'], cq: ['A1', 'A2']}),"
                " v.cardinalityText({direction: 'out', min: 0, max: null}), v.cardinalityText({direction: 'in'}),"
                " v.rangeText({unit: 'mm', low: 10, high: null}),"
                " v.endsText({types: {spec: {label: '규격'}}}, {common: '공통'}, [{type: 'spec'}, {group: 'common'}])]")
    assert got[0] == {"kind": "erp", "id": "erp:visit"} and got[1] == {"kind": "links", "id": "all"}
    assert got[2] is None and got[3] is None and got[4] is None
    assert got[5] == "tab=onto&kind=erp&id=erp%3Aorder" and got[6] == "tab=onto&kind=cq"
    assert got[7:10] == [True, False, True]
    assert got[10] == "지식 3개 · 표준 이름 schema:Product · 쓰는 곳 공통 · 이 종류가 필요한 점검 질문 2개"
    assert got[11] == "0 ~ 여러 개" and got[12] == "" and got[13] == "mm, 10 이상"
    assert got[14] == "규격, 공통 전체"


def test_onto_scripts_bind_once_and_draw_bars_without_inline_style():
    kit = (ROOT / "static/js/brain/ds/ds-onto-kit.js").read_text(encoding="utf-8")
    main = (ROOT / "static/js/brain/ds/ds-onto.js").read_text(encoding="utf-8")
    seam = (ROOT / "static/js/brain/ds/ds-onto-map.js").read_text(encoding="utf-8")
    assert "el('progress'" in kit and "__FOMS_DS_ONTO_BOUND" in main and "__FOMS_DS_ONTO_MAP_BOUND" in seam
    assert "window.FOMS_BRAIN_CTX = {" in seam and "fire('brain:tab', { tab: 'map' })" in seam
    for path in sorted((ROOT / "static/js/brain/ds").glob("ds-onto*.js")):
        lines = path.read_text(encoding="utf-8").splitlines()
        code = " ".join(line for line in lines if not line.strip().startswith(("*", "//", "/**")))  # 주석 줄은 빼고 코드만
        assert "fetch(" not in code and ".innerHTML" not in code and ".style." not in code, path.name
        assert "import(" not in code, path.name  # 그림 라이브러리는 옛 brain-map.js 만 부른다
        assert len(lines) <= 300, path.name


# ── 문장으로 채우기 길(설계서 2026-11-18-brain-sentence-change 5절 3판) ─────────────
OLD_NOTE = "이 화면은 보기 전용입니다. 지식 종류와 항목을 바꾸려면 개발 담당자에게 요청해 주세요."
FILL_NOTE = "부족한 지식은 질문 표의 '문장으로 채우기'를 눌러 채울 수 있습니다. 지식 종류와 항목을 바꾸려면 개발 담당자에게 요청해 주세요."


def test_fill_way_only_for_people_who_can_use_sentence_change(app, ids, monkeypatch):
    from foms.services.brain.change_request_hints import fill_kinds

    _switch(monkeypatch, "brain_ui")
    off = _get(app, _client(app, ids["admin"]), "/brain?tab=onto&kind=cq")[1]  # 문장으로 고치기 끔 — 지금 그대로
    assert OLD_NOTE in off and FILL_NOTE not in off and "data-fill-url" not in off and "data-fill-kinds" not in off
    assert 'data-display="' in off and re.search(r'data-display="[^"]*">\n', off)  # 루트 태그 끝이 지금과 같다
    _switch(monkeypatch, "brain_change_request")
    for who in ("admin", "cs_mgr"):  # 관리자 · 층 승인자 팀장
        body = _get(app, _client(app, ids[who]), "/brain?tab=onto&kind=cq")[1]
        assert FILL_NOTE in body and OLD_NOTE not in body and 'style="' not in body, who
        root = re.search(r"<div class=\"fb-onto f-col\" data-ds-onto[^>]*>", body).group(0)
        assert 'data-fill-url="/brain?tab=inbox"' in root, who
        kinds = json.loads(re.search(r'data-fill-kinds="([^"]+)"', root).group(1).replace("&#34;", '"').replace("&quot;", '"'))
        assert kinds == fill_kinds() and "price_rule" not in kinds["types"] and "owner_decision" not in kinds["types"]
    mapped = _get(app, _client(app, ids["admin"]), "/brain?tab=map")[1]  # 유형 지도 보기에는 표가 없다 — 지금 글 그대로
    assert OLD_NOTE in mapped and "data-fill-url" not in mapped


@pytest.fixture
def fill_rows(app, monkeypatch):
    from models import User
    from tests.domains.test_brain_change_request_hints import fill_world
    from foms.services.brain.change_request_hints import fill_kinds

    for env in FLAGS.values():
        monkeypatch.delenv(f"{env}_ENABLED", raising=False)
    people = fill_world(db_session)
    viewer = viewer_of(db_session.get(User, people["admin"].id))
    return {"rows": ontology_summary(db_session, viewer, today=TODAY)["cq"]["rows"], "kinds": fill_kinds()}


@NODE
def test_fillable_rows_skip_covered_erp_only_and_cannot_fill(fill_rows):
    got = _node("Object.fromEntries(data.rows.map(r => [r.id, v.fillable(r, data.kinds)]))", fill_rows)
    covered = [r["id"] for r in fill_rows["rows"] if r["covered"]]
    assert covered and not any(got[c] for c in covered)  # 다 있음
    assert got["P09"] is False  # ERP 재료만 모자람
    assert got["S14"] is False and got["X04"] is False  # 사장님 결정(+ ERP)만 모자람 — 이 칸으로 못 채움
    assert got["E01"] is True and got["E09"] is True  # 채울 수 있는 것이 있음(E09 는 못 채움과 섞임)
    assert _node("[v.fillable(data, null), v.fillable(null, {types: ['spec']})]", fill_rows["rows"][0]) == [False, False]
    assert _node("[v.fillHref('/brain?tab=inbox', 'E02'), v.fillHref('/brain', 'O<1>')]") == [
        "/brain?tab=inbox&fill=E02", "/brain?fill=O%3C1%3E"]


def test_fill_link_sits_under_the_question_only_when_the_page_allows_it():
    detail = (ROOT / "static/js/brain/ds/ds-onto-detail.js").read_text(encoding="utf-8")
    main = (ROOT / "static/js/brain/ds/ds-onto.js").read_text(encoding="utf-8")
    assert "if (!fill || !ov.fillable(row, fill.kinds)) return cell(row.question);" in detail  # 못 쓰는 사람 — 지금 칸 그대로
    assert "'data-ds-onto-fill': row.id" in detail and "text: '문장으로 채우기'" in detail
    assert detail.count("ctx.fill))") == 3  # 지식 종류 · ERP 물건 · 능력 질문 전체 표 모두 같은 칸
    assert "root.hasAttribute('data-fill-url')" in main
