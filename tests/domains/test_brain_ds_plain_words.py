"""온톨로지 · AI 직원 화면 쉬운 말(2026-12-08) — 개발 담당자 말은 본문에서 빼고 닫힌 '자세히(관리용)' 칸에만 둔다."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
JS = ROOT / "static/js/brain/ds"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def _words(expr: str):
    script = ("global.window = {};"
              f"require({json.dumps(str(JS / 'ds-words.js'))});"
              "const w = window.FOMS_DS_WORDS;"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60,
                         check=True).stdout
    return json.loads(out)


def test_dictionary_turns_developer_words_into_owner_words():
    got = _words("['knowledge.search','cs.thread.read','schema:ProductGroup','skos:definition','prov:wasQuotedFrom',"
                 "'foms:requires','zzz:unknown'].map(w.plain)")
    assert got == ["회사 지식 찾아보기", "상담 글 읽기", "제품 묶음", "뜻풀이", "값을 가져온 곳", "필요한 것", "관리용 이름"]


def test_unlisted_company_name_has_no_meaning_dash_not_a_repeated_label():
    got = _words("['foms:neverListedName','^foms:neverListedToo','zzz:unknown'].map(w.plain)")
    assert got == ["—", "—", "관리용 이름"]


def test_dictionary_covers_every_standard_and_tool_name():
    """서버가 내는 표준 이름 · 도구 이름이 새로 늘면 사전에도 넣어야 한다(빠지면 '관리용 이름'으로 보인다)."""
    from foms.services.ai_staff.registry import TOOLS
    from foms.services.brain.ontology_view import LINK_STANDARDS, PROP_STANDARDS, TYPE_STANDARDS
    plain = _words("w.PLAIN")
    names = {*TYPE_STANDARDS.values(), *LINK_STANDARDS.values(), *PROP_STANDARDS.values(), *TOOLS}
    assert sorted(n for n in names if n not in plain and not n.startswith("foms:")) == []


def test_body_code_does_not_draw_developer_words():
    """본문 그리기 코드는 코드 글꼴(kit.code · f-mono)로 개발 말을 쓰지 않는다 — 원래 말은 ds-words 의 접이 칸만."""
    for name in ("ds-onto-detail.js", "ds-onto-kit.js", "ds-onto-linking.js", "ds-agents-kit.js"):
        text = (JS / name).read_text(encoding="utf-8")
        assert "kit.code(" not in text and "code(src" not in text, name
        assert name != "ds-agents-kit.js" or "f-mono" not in text, name
    assert "자세히(관리용)" in (JS / "ds-words.js").read_text(encoding="utf-8")
    assert "details" in (JS / "ds-words.js").read_text(encoding="utf-8") and "open" not in (
        JS / "ds-words.js").read_text(encoding="utf-8").replace("opener", "")


def test_details_box_is_closed_by_default_and_keeps_original_words():
    script = ("const made = [];"
              "global.window = { FOMS_BRAIN_DOM: { el: function (tag, o) { const n = { tag, o: o || {} }; made.push(n); return n; } } };"
              f"require({json.dumps(str(JS / 'ds-words.js'))});"
              "const box = window.FOMS_DS_WORDS.details([['검색', 'knowledge.search'], ['빈 것', '']]);"
              "process.stdout.write(JSON.stringify({tag: box.tag, open: !!box.o.attrs.open,"
              " empty: window.FOMS_DS_WORDS.details([]) === null,"
              " all: made.map(n => n.o.text || '').filter(Boolean)}));")
    got = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8",
                                    timeout=60, check=True).stdout)
    assert got["tag"] == "details" and got["open"] is False and got["empty"] is True
    assert got["all"] == ["자세히(관리용)", "검색", "knowledge.search"]
