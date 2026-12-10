"""승인 대기 묶음 카드(PC)와 폰 질문 카드 — 설계 글 docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md 묶음(⑤) · 일 2.

서버 몫(묶음 만들기 · 묶음 저장)과 따로, 가짜 묶음으로 화면만 시험한다. 가짜 DOM + 실제 새 템플릿 + 실제 JS(ds-inbox-group.js 포함)."""
from __future__ import annotations

import json
import subprocess

from tests.domains import test_brain_ds_inbox_js as base
from tests.domains.test_brain_card_polish_js import _link_card
from tests.domains.test_brain_ds_inbox_js import NODE, page  # noqa: F401  (page 는 fixture)
from tests.domains.test_brain_fix_inbox_js import _card

GROUP_JS = str(base.ROOT / "static/js/brain/ds/ds-inbox-group.js")
URL = "/api/brain/proposals/group"
QUESTION = "아래 3가지가 모두 「합성 슬라이딩장」에 적용하는 규칙이 맞습니까?"
GROUP = {"id": "g-test", "kind": "applies_to", "by": "end", "key": "lahom/s", "label": "합성 슬라이딩장", "question": QUESTION,
         "count": 3, "ids": [10, 20, 30],
         "rows": [{"n": i, "id": i * 10, "name": f"규칙 {i}", "front": f"글 앞머리 {i}"} for i in (1, 2, 3)]}

#: 가짜 서버 — GET 에 묶음을 얹고, 묶음 저장은 결과 글 · 막힌 줄을 돌려준다(저장하면 묶음이 사라진다). 시계는 호출마다 500ms 간다.
BEFORE = """
  window.__groups = %s;
  document.body.setAttribute('data-gets', '0');  // 시험 본문이 읽고 쓰는 칸(본문은 가짜 창 밖에서 돈다)
  let tick = 0;
  window.performance = { now: () => (tick += 500) };
  const plain = fetch;
  fetch = async function (url, init) {
    const res = await plain(url, init);
    const method = (init && init.method) || 'GET';
    if (method === 'GET') {
      document.body.setAttribute('data-gets', String(Number(document.body.getAttribute('data-gets')) + 1));
      const body = await res.json();
      body.data.groups = window.__groups;
      return { status: 200, json: async () => body };
    }
    if (/\\/proposals\\/group$/.test(url)) {
      window.__groups = [];
      return { status: 200, json: async () => ({ success: true, data: { message: '3건을 저장했습니다.', failed: Array(Number(document.body.getAttribute('data-failed') || 0)).fill({ id: 1, code: 'X' }) } }) };
    }
    return res;
  };"""


def _run(html, body, *, cards, phone=False, bin_="rules", tmp, groups=None):
    scripts = list(base.SCRIPTS)
    scripts.insert(scripts.index(str(base.ROOT / "static/js/brain/ds/ds-inbox-card.js")), GROUP_JS)
    before = tmp / "before.js"
    before.write_text(BEFORE % json.dumps([GROUP] if groups is None else groups, ensure_ascii=False), encoding="utf-8")
    scripts.insert(0, str(before))
    payload = {"scripts": scripts, "html": html, "attrs": {"data-bulk-url": base.BULK}, "cards": cards, "phone": phone,
               "search": "?tab=inbox" + ("" if phone else "&bin=" + bin_), "confirm": [], "body": body}
    out = subprocess.run(["node", "-e", base.HARNESS], input=json.dumps(payload, ensure_ascii=False), capture_output=True,
                         text=True, encoding="utf-8", timeout=60)
    assert out.returncode == 0, out.stderr[-1500:]
    return json.loads(out.stdout)


def _rule_card(n):
    return dict(_link_card(n), bin="rules")


SHOWN = "const labels = () => api.qa('[data-ds-group] [data-ds-group-act]').filter(b => api.shown(b)).map(api.text);"


@NODE
def test_group_card_leads_the_table_and_yes_saves_whole_group(page, tmp_path):
    """묶음 카드: 표 위에 질문 · 줄마다 이름과 글 앞머리 · 단추 셋. [예] = 틀린 줄 없이 한 번에 저장 + 본 시간 + 목록 다시 읽기."""
    body = SHOWN + """
      const card = api.q('[data-ds-group]');
      const holder = api.q('[data-ds-inbox-cards]');
      const out = { first: holder.children[0] === card, question: api.text(card.querySelector('.fb-ask-q')),
                    rows: card.querySelectorAll('.fb-group-row').map(api.text), buttons: labels(), table: api.qa('table').length,
                    wrongShown: api.qa('[data-ds-group-wrong]').filter(b => api.shown(b)).length, gets: Number(api.root.parentNode.getAttribute('data-gets')) };
      await api.click(card.querySelectorAll('[data-ds-group-act="yes"]')[0]);
      out.posts = api.posts.slice();
      out.after = { groups: api.qa('[data-ds-group]').length, gets: Number(api.root.parentNode.getAttribute('data-gets')), status: api.text(api.q('[data-ds-inbox-status]')) };
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[_rule_card(5)], tmp=tmp_path)
    assert got["first"] is True and got["question"] == QUESTION and got["table"] == 1
    assert got["rows"] == [f"{i}규칙 {i}글 앞머리 {i}틀림" for i in (1, 2, 3)]  # 가짜 DOM 은 칸 사이 빈칸을 안 넣는다
    assert got["buttons"] == ["예, 모두 맞습니다", "아니요, 틀린 것이 있습니다", "모르겠음"] and got["wrongShown"] == 0
    assert len(got["posts"]) == 1 and got["posts"][0]["url"] == URL
    post = got["posts"][0]["body"]
    assert post["ids"] == [10, 20, 30] and post["wrong"] == [] and post["seen_ms"] > 0
    assert got["after"] == {"groups": 0, "gets": got["gets"] + 1, "status": "3건을 저장했습니다."}


@NODE
def test_no_marks_wrong_rows_then_saves_without_them(page, tmp_path):
    """[아니요] → 줄마다 「틀림」 · [표시한 것만 빼고 저장] [돌아가기]. 표시한 줄 번호만 wrong 에 실린다. 돌아가면 처음 단추."""
    body = SHOWN + """
      const card = api.q('[data-ds-group]');
      const press = async act => { await api.click(card.querySelectorAll('[data-ds-group-act="' + act + '"]')[0]); };
      await press('no');
      const out = { wrongMode: labels(), marks: api.qa('[data-ds-group-wrong]').filter(b => api.shown(b)).length, posts: api.posts.length };
      await press('back');
      out.back = labels();
      await press('no');
      await api.click(card.querySelectorAll('[data-ds-group-wrong="20"]')[0]);
      out.pressed = card.querySelectorAll('[data-ds-group-wrong][aria-pressed="true"]').length;
      await press('save');
      out.sent = api.posts.slice();
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[], tmp=tmp_path)
    assert got["wrongMode"] == ["표시한 것만 빼고 저장", "돌아가기"] and got["marks"] == 3 and got["posts"] == 0
    assert got["back"] == ["예, 모두 맞습니다", "아니요, 틀린 것이 있습니다", "모르겠음"]
    assert got["pressed"] == 1 and len(got["sent"]) == 1
    assert got["sent"][0]["url"] == URL and got["sent"][0]["body"]["wrong"] == [20] and got["sent"][0]["body"]["ids"] == [10, 20, 30]


@NODE
def test_unsure_posts_each_card_to_server_and_reloads_without_session_storage(page, tmp_path):
    """[모르겠음] = 묶음 안 카드마다 /unsure 를 서버에 부르고 목록을 다시 읽는다(브라우저 보류 칸으로 접지 않는다)."""
    body = """
      const gets = () => Number(api.root.parentNode.getAttribute('data-gets'));
      const before = gets();
      await api.click(api.q('[data-ds-group] [data-ds-group-act="unsure"]'));
      return { posts: api.posts.slice(), gets: gets() - before, folded: api.qa('[data-ds-inbox-later] [data-ds-group]').length };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[_rule_card(5)], tmp=tmp_path)
    assert [p["url"] for p in got["posts"]] == [f"/api/brain/proposals/{i}/unsure" for i in (10, 20, 30)]
    assert got["gets"] == 1 and got["folded"] == 0


@NODE
def test_no_mode_without_any_mark_does_not_save(page, tmp_path):
    """[아니요] 뒤 틀림 표시 없이 [표시한 것만 빼고 저장] = 안내만, 저장 호출 0(전부 승인되는 일을 막는다)."""
    body = """
      const card = api.q('[data-ds-group]');
      await api.click(card.querySelectorAll('[data-ds-group-act="no"]')[0]);
      await api.click(card.querySelectorAll('[data-ds-group-act="save"]')[0]);
      return { posts: api.posts.length, status: api.text(card.querySelector('[data-ds-group-status]')) };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[], tmp=tmp_path)
    assert got == {"posts": 0, "status": "틀린 줄을 하나 이상 눌러 주세요."}


@NODE
def test_failed_rows_are_told_after_save(page, tmp_path):
    """저장하지 못한 줄이 있으면 결과 글 뒤에 몇 건인지 알린다."""
    body = """
      api.root.parentNode.setAttribute('data-failed', '2');
      await api.click(api.q('[data-ds-group] [data-ds-group-act="yes"]'));
      return api.text(api.q('[data-ds-inbox-status]'));"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[], tmp=tmp_path)
    assert got == "3건을 저장했습니다. 저장하지 못한 것이 2건 있습니다."


def _phone_card():
    card = _card(1, "content", fields=[{"field": "text", "before": "옛 글", "after": "새 글"}])
    card["ask"] = {"question": "이 글을 지식으로 저장할까요?", "yes": {"act": "apply", "pick": None, "label": "예"},
                   "no": {"act": "reject", "pick": None, "reasons": ["내용이 틀렸습니다"]}, "unsure": True, "chain": [], "edit": None}
    return card


@NODE
def test_phone_card_shows_question_yes_and_unsure_and_keeps_groups_on_pc(page, tmp_path):
    """폰: 제목 밑 질문 한 줄 · 승인 단추 글 [예](data-ds-act=apply 그대로) · [모르겠음] = /unsure. 묶음은 승인하지 않고 PC 칸에만 둔다."""
    body = """
      const card = api.q('[data-ds-phone-list] [data-card-id="c1"]');
      const out = { q: api.text(card.querySelector('.fb-ask-q')), yes: api.text(card.querySelector('[data-ds-act="apply"]')),
                    unsure: api.text(card.querySelector('[data-ds-act="ask-unsure"]')),
                    inPhone: api.qa('[data-ds-phone-list] [data-card-id="g-test"]').length,
                    inPc: api.qa('[data-ds-phone-pc-list] [data-card-id="g-test"]').length,
                    buttons: api.qa('[data-card-id="g-test"] [data-ds-group-act]').length };
      await api.click(card.querySelector('[data-ds-act="ask-unsure"]'));
      out.posts = api.posts.slice();
      return out;"""
    got = _run(page(), body, cards=[_phone_card()], phone=True, tmp=tmp_path)
    assert got["q"] == "이 글을 지식으로 저장할까요?" and got["yes"] == "예" and got["unsure"] == "모르겠음"
    assert got["inPhone"] == 0 and got["inPc"] == 1 and got["buttons"] == 2  # PC에서 보기 · 모르겠음(승인 단추는 없다)
    assert got["posts"] == [{"url": "/api/brain/proposals/10/unsure", "body": {}}]


@NODE
def test_nameless_row_shows_both_front_texts_and_named_row_keeps_one(page, tmp_path):
    """이름 없음 줄은 시작 글 · 끝 글 머리를 나란히(위아래) 보이고, 이름 있는 줄은 옛 꼴(글 머리 한 칸) 그대로다."""
    rows = [{"n": 1, "id": 10, "name": "규칙 1 → 끝 1", "front": "시작 앞머리", "front_from": "시작 앞머리", "front_to": "끝 앞머리"},
            {"n": 2, "id": 20, "name": "규칙 2 → 끝 2", "front": "그냥 앞머리"},
            {"n": 3, "id": 30, "name": "규칙 3 → 끝 3", "front": "", "front_from": "", "front_to": "끝 3 머리"}]
    group = dict(GROUP, by="kind", rows=rows)
    body = """
      const card = api.q('[data-ds-group]');
      const list = card.querySelectorAll('.fb-group-row');
      return { pairs: card.querySelectorAll('.fb-group-pair').map(api.text), pairRows: card.querySelectorAll('.fb-group-row-pair').length,
               first: api.text(list[0]), second: api.text(list[1]) };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=[], tmp=tmp_path, groups=[group])
    assert got["pairRows"] == 2 and len(got["pairs"]) == 2
    assert "시작 글" in got["pairs"][0] and "시작 앞머리" in got["pairs"][0] and "끝 글" in got["pairs"][0] and "끝 앞머리" in got["pairs"][0]
    assert "(글 없음)" in got["pairs"][1] and "끝 3 머리" in got["pairs"][1]
    assert got["second"] == "2규칙 2 → 끝 2그냥 앞머리틀림"
