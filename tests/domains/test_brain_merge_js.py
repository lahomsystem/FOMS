"""합치기 카드 화면(``static/js/brain/ds/ds-inbox-merge.js`` — 설계 글 2026-11-29 3절 · 6절) node 시험.

- 있는 카드 상자 안 글 줄만: 남길 글 · 은퇴할 지식 · 옮겨 갈 연결 · 빼는 연결 · 옮기지 못한 연결(빈 목록이면 줄이 없다).
- 승인 바로 뒤 '방금 정한 것' 줄 단추가 [합치기 되돌리기]가 되고 …/merge-undo 를 부른다(보통 거절 뒤는 그대로 [되돌리기] · reopen).
- 글은 textContent 만(dom.el) · 인라인 스타일 없음 · 파일 줄 상한.
옛 시험의 가짜 DOM(``test_brain_fix_inbox_js.HARNESS``)에 실제 새 템플릿을 Flask 로 그려 싣는다. fetch 는 가짜로 받아 적는다. 합성 자료만.
"""

from __future__ import annotations

from pathlib import Path

from tests.domains.test_brain_ds_inbox_js import NODE, SCRIPTS, _run, page  # noqa: F401 — page 는 픽스처
from tests.domains.test_brain_fix_inbox_js import _card

ROOT = Path(__file__).resolve().parents[2]
MERGE_JS = ROOT / "static/js/brain/ds/ds-inbox-merge.js"
WITH_MERGE = [*SCRIPTS[:SCRIPTS.index(str(ROOT / "static/js/brain/ds/ds-inbox-card.js"))], str(MERGE_JS),
              *SCRIPTS[SCRIPTS.index(str(ROOT / "static/js/brain/ds/ds-inbox-card.js")):]]
TITLES = ["남길 내용", "사용 중지할 지식", "남길 지식으로 옮길 연결", "남길 지식에 이미 있어서 해제할 연결",
          "옮기지 못해 사용이 끝난 지식에 그대로 두는 연결"]


def _merge_card(n: int, **merge) -> dict:
    card = _card(n, "content")
    card["main"].update(action="propose_merge", meaning="승인하면 아래 지식은 은퇴해요", phone_ok=False, bulk_ok=False,
                        sentence="합성 남길 글", merge={"keep_text": "합성 남길 글", "retire": [], "moves": [], "drops": [],
                                                    "stays": [], "overflow": 0, **merge})
    return card


def _draw(html, body, cards, monkeypatch):
    monkeypatch.setattr("tests.domains.test_brain_ds_inbox_js.SCRIPTS", WITH_MERGE)
    return _run(html, body, cards=cards, search="?tab=inbox&bin=content")


READ = """
  const box = n => api.q('[data-card-id="' + n + '"] [data-ds-merge]');
  const lines = n => box(n) ? box(n).children.map(c => [c.tagName, api.text(c)]) : null;
  return { full: lines('c1'), bare: lines('c2'), plain: lines('c3'),
           plainQuote: api.text(api.q('[data-card-id="c3"] .f-quote')) };
"""


@NODE
def test_merge_lines_draw_inside_the_card_and_skip_empty_parts(page, monkeypatch):
    full = _merge_card(1, retire=[{"title": "합성 옛 높이", "text": "합성 옛 글"}, {"title": "합성 낱말", "text": ""}],
                       moves=["합성 남길 → 합성 문짝 (적용)"], drops=["합성 옛 → 합성 미닫이 (적용)"],
                       stays=["합성 넓은 → 합성 옛 (위 항목)"], overflow=2)
    out = _draw(page(), READ, [full, _merge_card(2), _card(3, "content")], monkeypatch)
    assert [text for tag, text in out["full"] if tag == "SPAN"] == TITLES
    assert [text for tag, text in out["full"] if tag == "P"] == [
        "합성 남길 글", "합성 옛 높이: 합성 옛 글", "합성 낱말: (내용 없음)", "합성 남길 → 합성 문짝 (적용)",
        "합성 옛 → 합성 미닫이 (적용)", "합성 넓은 → 합성 옛 (위 항목)", "다른 이름 2개는 등록할 수 있는 개수를 넘어 등록하지 못했습니다."]
    assert out["bare"] == [["SPAN", "남길 내용"], ["P", "합성 남길 글"]]  # 빈 목록은 줄이 없다
    assert out["plain"] is None and out["plainQuote"] == "직원이 알게 될 글"  # 보통 ② 카드는 그대로(대조군)


UNDO = """
  const apply = api.q('[data-change-id="' + input.id + '"] [data-ds-act="apply"]');
  await api.click(apply);
  const line = api.q('[data-ds-inbox-undo]');
  const button = api.q('[data-ds-inbox-undo-do]');
  const before = { shown: api.shown(line), label: api.text(button), text: api.text(api.q('[data-ds-inbox-undo-text]')) };
  await api.click(button);
  return { before: before, posts: api.posts.map(p => p.url) };
"""


@NODE
def test_after_approving_a_merge_card_the_undo_line_offers_merge_undo(page, monkeypatch):
    html = page()
    out = _draw(html, UNDO.replace("input.id", "10"), [_merge_card(1)], monkeypatch)
    assert out["before"] == {"shown": True, "label": "합치기 되돌리기", "text": "방금 처리한 항목 '지식 1'"}
    assert out["posts"] == ["/api/brain/proposals/10/apply", "/api/brain/proposals/10/merge-undo"]
    plain = _draw(html, UNDO.replace("input.id", "10"), [_card(1, "content")], monkeypatch)
    assert plain["before"]["shown"] is False and plain["posts"] == ["/api/brain/proposals/10/apply"]  # 보통 승인 — 줄 없음


def test_the_merge_script_writes_text_only_and_stays_small():
    source = MERGE_JS.read_text(encoding="utf-8")
    assert len(source.splitlines()) <= 80
    for banned in ("innerHTML", "insertAdjacentHTML", "outerHTML", ".style", "style=", "jQuery", "$("):
        assert banned not in source, banned
    assert "text:" in source and "FOMS_DS_INBOX_MERGE" in source
    card = (ROOT / "static/js/brain/ds/ds-inbox-card.js").read_text(encoding="utf-8")
    assert "FOMS_DS_INBOX_MERGE.block(prop)" in card
    undo = (ROOT / "static/js/brain/ds/ds-inbox-undo.js").read_text(encoding="utf-8")
    assert "/merge-undo" in undo and "합치기 되돌리기" in undo
