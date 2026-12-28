"""다시 확인 칸의 연결 줄(``static/js/brain/ds/ds-inbox-recheck.js`` — 설계 글 2026-11-29 연결 수명 5절) node 시험.

- 줄 글: 첫 줄(시작 → 끝 · 연결 이름) · 까닭 줄 · 글이 바뀐 줄만 '이을 때' · '지금'. 단추 둘(은퇴 줄은 [닫기] 하나).
- [그대로 두기] → POST /api/brain/recheck/link(종류 · 시작 · 끝 · 판 · 답 · 본 시간) · 누른 뒤 상태 줄. 화면 판 충돌이면 다시 불러온다는 줄.
- 오늘 몫을 다 보면 목록 끝에 한 줄 · 탭 수 = 지식 줄 + 오늘 보일 연결 줄.
- 글은 textContent 만 · 인라인 스타일 없음 · 파일 줄 상한.
옛 시험의 가짜 DOM(``test_brain_fix_inbox_js.HARNESS``)에 실제 새 템플릿을 Flask 로 그려 싣는다. 읽기는 가짜로 답한다. 합성 자료만.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from tests.domains.test_brain_ds_inbox_js import NODE, _run, page  # noqa: F401 — page 는 픽스처

ROOT = Path(__file__).resolve().parents[2]
RECHECK_JS = ROOT / "static/js/brain/ds/ds-inbox-recheck.js"
SCRIPTS = [str(ROOT / "static/js/brain" / name) for name in (
    "brain-view.js", "brain-dom.js", "brain-review-view.js", "ds/ds-inbox-view.js", "ds/ds-inbox-plain.js", "ds/ds-inbox-kit.js",
    "ds/ds-inbox-recheck.js")]
TEXT_ROW = {"kind": "applies_to", "from": "common/test-rule", "to": "common/test-door", "version": 1, "reason": "from_text",
            "from_name": "합성 문 규칙", "to_name": "합성 여닫이문", "kind_label": "적용",
            "line": "이은 뒤 '합성 문 규칙' 글이 바뀌었어요.", "then": "합성 옛 글", "now": "합성 새 글", "close_only": False,
            "open": False}
RETIRED_ROW = {**TEXT_ROW, "from": "common/test-old", "from_name": "합성 옛 규칙", "reason": "from_retired",
               "line": "'합성 옛 규칙' 지식이 은퇴했어요. 이 연결도 닫을까요?", "then": "", "now": "", "close_only": True}


def _answer(links, total):
    return {"items": [], "links": links,
            "counts": {"overdue": 0, "soon": 0, "total": 0, "line": f"다시 볼 연결 {total}개(오늘 {len(links)}개)",
                       "links": {"total": total, "today": len(links), "decided": 0, "cap": 10}}}


def _draw(html, data, body, monkeypatch, tmp_path, post=None):
    """읽기(GET)는 ``data`` 로 답하고, 쓰기(POST)는 ``post``(없으면 가짜 DOM 기본 답 — 받아 적음)."""
    monkeypatch.setattr("tests.domains.test_brain_ds_inbox_js.SCRIPTS", SCRIPTS)
    before = ("(function () { var real = fetch; var data = " + json.dumps(data, ensure_ascii=False) + "; var post = "
              + json.dumps(post, ensure_ascii=False) + ";\n"
              "window.setTimeout = function () { return 0; };  // 다시 불러오기는 부르지 않는다(가짜 DOM 에 시계 없음)\n"
              "globalThis.fetch = async function (url, init) {\n"
              "  if (init && init.method === 'POST') { var res = await real(url, init); return post ? "
              "{ status: 409, json: async () => post } : res; }\n"
              "  return { status: 200, json: async () => ({ success: true, data: data }) }; }; })();\n")
    return _run(html, body, cards=[], search="?tab=recheck", before=before, tmp=tmp_path)


READ = """
  const rows = api.qa('[data-recheck-link]');
  const out = {
    lines: rows.map(r => r.children.map(api.text)),
    buttons: rows.map(r => r.querySelectorAll('[data-link-answer]').map(b => [api.text(b), b.getAttribute('data-link-answer')])),
    head: api.text(api.q('[data-ds-recheck-line]')), done: api.text(api.q('[data-recheck-links-done]')),
    count: api.qa('[data-ds-count="recheck"]').map(api.text) };
  const keep = rows.length ? rows[0].querySelector('[data-link-answer="keep"]') : null;
  if (keep) { await api.click(keep); out.posts = api.posts; out.status = api.text(rows[0].querySelector('[data-recheck-status]')); }
  return out;
"""


@NODE
def test_link_rows_draw_lines_and_buttons_then_keep_posts_the_answer(page, monkeypatch, tmp_path):
    out = _draw(page("/brain?tab=recheck"), _answer([TEXT_ROW, RETIRED_ROW], 2), READ, monkeypatch, tmp_path)
    first, second = out["lines"]
    assert first[:4] == ["합성 문 규칙적용 대상: 합성 여닫이문", "이은 뒤 '합성 문 규칙' 글이 바뀌었어요.", "연결 당시 내용: 합성 옛 글",
                         "현재 내용: 합성 새 글"]
    assert second[:2] == ["합성 옛 규칙적용 대상: 합성 여닫이문", "'합성 옛 규칙' 지식이 은퇴했어요. 이 연결도 닫을까요?"]
    assert not any(text.startswith("연결 당시 내용") for text in second)  # 은퇴 줄은 글 견줌이 없다
    assert out["buttons"] == [[["연결 유지", "keep"], ["연결 해제", "close"]], [["연결 해제", "close"]]]  # 은퇴 줄은 닫기 하나
    assert out["head"] == "다시 볼 연결 2개(오늘 2개)" and out["done"] is None
    assert out["count"] and set(out["count"]) == {"2"}  # 탭 수 = 지식 줄 0 + 오늘 연결 줄 2
    (sent,) = out["posts"]
    assert sent["url"] == "/api/brain/recheck/link" and sent["body"] == {
        "kind": "applies_to", "from": "common/test-rule", "to": "common/test-door", "version": 1, "answer": "keep",
        "view_ms": 0}
    assert out["status"] == "연결을 유지했습니다. 내용이 또 바뀌면 다시 확인 목록에 올립니다."


@NODE
def test_a_stale_screen_says_it_will_reload(page, monkeypatch, tmp_path):
    stale = {"success": False, "data": {"code": "BRAIN_BASE_CHANGED", "current_version": 2}, "error": "바뀜"}
    out = _draw(page("/brain?tab=recheck"), _answer([TEXT_ROW], 1), READ, monkeypatch, tmp_path, post=stale)
    assert out["status"] == "그사이 연결이 바뀌었습니다. 목록을 다시 불러옵니다."


@NODE
def test_after_todays_share_one_line_says_come_back_tomorrow(page, monkeypatch, tmp_path):
    out = _draw(page("/brain?tab=recheck"), _answer([], 5), READ, monkeypatch, tmp_path)
    assert out["lines"] == [] and out["done"] == "오늘 확인할 연결은 모두 확인했습니다. 내일 다시 보여 드립니다."


def test_the_recheck_script_writes_text_only_and_stays_small():
    code = RECHECK_JS.read_text(encoding="utf-8")
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|\.style\b|'style'", code)
    assert len(code.splitlines()) < 300 and "data-recheck-link-url" in code
