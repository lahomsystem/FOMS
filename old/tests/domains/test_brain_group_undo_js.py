"""묶음 승인 바로 뒤 [묶음 되돌리기] — ``ds-inbox-group.js`` 가 줄을 켜고 ``ds-inbox-undo.js`` 가 POST …/proposals/group/undo 를 부른다.

가짜 묶음 화면 틀은 ``test_brain_group_ui_js`` 것을 그대로 쓰고, 가짜 서버만 승인한 줄 · 묶음 번호를 돌려주게 바꾼다. 합성 자료만."""
from __future__ import annotations

from tests.domains import test_brain_group_ui_js as ui
from tests.domains.test_brain_ds_inbox_js import NODE, ROOT, page  # noqa: F401  (page 는 fixture)

UNDO_URL = "/api/brain/proposals/group/undo"
UNDO_JS = ROOT / "static/js/brain/ds/ds-inbox-undo.js"
GROUP_JS = ROOT / "static/js/brain/ds/ds-inbox-group.js"
#: 저장 답에 승인한 줄 · 묶음 번호를 싣고(``data-applied`` 가 0 이면 거절만 한 묶음), 되돌리기 답은 글만 돌려준다.
SERVER = ui.BEFORE.replace(
    "data: { message: '3건을 저장했습니다.',",
    "data: { message: '3건을 저장했습니다.', group: 'g-test', rejected: [],"
    " applied: Array(Number(document.body.getAttribute('data-applied') || 0)).fill({ id: 10, version: 2, release: 7 }),",
).replace(
    "    if (/\\/proposals\\/group$/.test(url)) {",
    "    if (/\\/proposals\\/group\\/undo$/.test(url)) {\n"
    "      return { status: 200, json: async () => ({ success: true, data: { message: '3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요.' } }) };\n"
    "    }\n"
    "    if (/\\/proposals\\/group$/.test(url)) {",
)

LINE = """
  const line = api.q('[data-ds-inbox-undo]');
  const look = () => ({ shown: api.shown(line), button: api.text(api.q('[data-ds-inbox-undo-do]')),
                        text: api.text(api.q('[data-ds-inbox-undo-text]')) });
"""


def _go(page, tmp_path, monkeypatch, body, *, applied):
    monkeypatch.setattr(ui, "BEFORE", SERVER)
    scripts = list(ui.base.SCRIPTS)
    monkeypatch.setattr(ui.base, "SCRIPTS", scripts)
    html = page("/brain?tab=inbox&bin=rules")
    attrs = f"api.root.parentNode.setAttribute('data-applied', '{applied}');"
    return ui._run(html, attrs + LINE + body, cards=[ui._rule_card(5)], tmp=tmp_path)


@NODE
def test_after_a_group_approval_the_undo_line_posts_the_group_number(page, tmp_path, monkeypatch):
    body = """
      const card = api.q('[data-ds-group]');
      await api.click(card.querySelectorAll('[data-ds-group-act="yes"]')[0]);
      const before = look();
      await api.click(api.q('[data-ds-inbox-undo-do]'));
      return { before: before, after: look(), posts: api.posts.map(p => ({ url: p.url, body: p.body })),
               status: api.text(api.q('[data-ds-inbox-status]')) };"""
    got = _go(page, tmp_path, monkeypatch, body, applied=3)
    assert got["before"] == {"shown": True, "button": "묶음 되돌리기", "text": "방금 처리한 항목 '합성 슬라이딩장'"}
    assert [p["url"] for p in got["posts"]] == [ui.URL, UNDO_URL] and got["posts"][1]["body"] == {"group": "g-test"}
    assert got["after"]["shown"] is False  # 되돌린 뒤 줄이 사라진다
    assert got["status"] == "3건을 되돌렸습니다. 승인 대기에서 다시 처리해 주세요."


@NODE
def test_a_group_saved_with_only_rejections_offers_no_undo(page, tmp_path, monkeypatch):
    """승인한 줄이 없으면(거절만) 묶음 되돌리기 줄을 켜지 않는다 — 거절은 줄마다 되돌린다."""
    body = """
      await api.click(api.q('[data-ds-group]').querySelectorAll('[data-ds-group-act="yes"]')[0]);
      return { line: look(), posts: api.posts.map(p => p.url) };"""
    got = _go(page, tmp_path, monkeypatch, body, applied=0)
    assert got["line"]["shown"] is False and got["posts"] == [ui.URL]


def test_the_undo_files_write_text_only_and_stay_small():
    for path, limit in ((UNDO_JS, 300), (GROUP_JS, 300)):
        source = path.read_text(encoding="utf-8")
        assert len(source.splitlines()) <= limit
        for banned in ("innerHTML", "insertAdjacentHTML", "outerHTML", ".style", "style=", "jQuery", "$("):
            assert banned not in source, (path.name, banned)
    assert "/group/undo" in UNDO_JS.read_text(encoding="utf-8") and "묶음 되돌리기" in UNDO_JS.read_text(encoding="utf-8")
    assert "FOMS_DS_INBOX_UNDO.offer" in GROUP_JS.read_text(encoding="utf-8")
