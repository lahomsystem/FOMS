"""승인 대기 질문 카드(card.ask) 화면 — 설계 글 docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md 일 2.

서버 몫(card.ask 를 내려 주는 일)과 따로, 가짜 카드로 화면만 시험한다. 가짜 DOM + 실제 새 템플릿 + 실제 JS."""
from __future__ import annotations


from tests.domains.test_brain_card_polish_js import ADDED, _link_card
from tests.domains.test_brain_ds_inbox_js import NODE, page  # noqa: F401  (page 는 fixture)
from tests.domains.test_brain_ds_inbox_js import _run as _run_raw
from tests.domains.test_brain_fix_inbox_js import _card

def _run(html, body, **kw):
    """주소 꼬리(?tab=inbox&bin=…)는 화면 쪽 JS 도 읽으므로 page() 가 연 주소와 같이 맞춘다."""
    kw.setdefault("search", "?tab=inbox&bin=" + kw.pop("bin_", "content"))
    return _run_raw(html, body, **kw)


REASONS = ["둘은 서로 관계가 없습니다", "지금 회사 규칙과 맞지 않습니다", "내용이 틀렸습니다"]
CHAIN_B = {"key": "lahom/w", "label": "합성 여닫이장", "question": "그러면 「합성 여닫이장」과는 맞습니까?"}
CHAIN_C = {"key": "lahom/d", "label": "합성 슬라이딩 도어", "question": "그러면 「합성 슬라이딩 도어」와는 맞습니까?"}


def _ask(*, chain=None, yes=None, edit=None, reasons=None, unsure=True, question="합성 높이 추가비는 합성 슬라이딩장에 붙습니까?"):
    return {"question": question, "yes": yes or {"act": "pick", "pick": "this", "label": "예"},
            "no": {"act": "reject", "pick": None, "reasons": REASONS if reasons is None else reasons},
            "unsure": unsure, "chain": chain or [], "edit": edit}


def _link(n, ask, *, action=None, choices=None, bin_="rules"):
    card = dict(_link_card(n, action=action, choices=choices), bin=bin_)
    card["ask"] = ask
    return card


def _text_card(n, ask):
    card = _card(n, "content", fields=[{"field": "text", "before": "옛 글", "after": "새 글"}])
    card["ask"] = ask
    return card


ROW = "const row = id => api.qa('[data-card-id=\"' + id + '\"] [data-ds-ask-row] button').map(api.text);"
Q = "const q = id => api.text(api.q('[data-card-id=\"' + id + '\"] [data-ds-ask-q]'));"
CLICK = ("const press = async (id, label) => { const b = api.qa('[data-card-id=\"' + id + '\"] [data-ds-ask-row] button')"
         ".filter(n => api.text(n) === label)[0]; await api.click(b); };")


@NODE
def test_yes_goes_through_apply_or_pick(page, tmp_path):
    """② 는 [예] = 승인(apply), 연결 카드는 [예] = pick this. 둘 다 질문 한 줄 + [예] [아니요] [모르겠음]."""
    cards = [_text_card(1, _ask(question="이 글을 지식으로 저장할까요?", yes={"act": "apply", "pick": None, "label": "예"})),
             _link(2, _ask(), bin_="content")]
    body = ROW + Q + CLICK + """
      const out = { q1: q('c1'), row1: row('c1'), q2: q('c2'), row2: row('c2') };
      await press('c1', '예');
      await press('c2', '예');
      out.posts = api.posts.slice();
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=cards, before=ADDED, tmp=tmp_path)
    assert got["q1"] == "이 글을 지식으로 저장할까요?" and got["row1"] == ["예", "아니요", "모르겠음"]
    assert got["row2"] == ["예", "아니요", "모르겠음"]
    assert got["posts"][0] == {"url": "/api/brain/proposals/10/apply", "body": {"base_version": 1}}
    assert got["posts"][1]["url"] == "/api/brain/proposals/20/pick"
    assert got["posts"][1]["body"]["pick"] == "this"


@NODE
def test_no_shows_reason_sentences_and_one_tap_rejects(page):
    """[아니요] = 까닭 문장 2~3개 + 직접 쓰는 한 줄(선택). 문장 하나를 누르면 코드 other 로 바로 거절한다."""
    cards = [_text_card(1, _ask(yes={"act": "apply", "pick": None, "label": "예"}))]
    body = ROW + CLICK + """
      const card = api.q('[data-card-id="c1"]');
      const box = card.querySelector('[data-ds-reject-box]');
      const before = api.shown(box);
      await press('c1', '아니요');
      const out = { before: before, open: api.shown(box), sentences: box.querySelectorAll('[data-ds-act="ask-reason"]').map(api.text),
                    free: !!box.querySelector('[data-ds-reject-note]'), none: api.posts.length };
      await api.click(box.querySelectorAll('[data-ds-act="ask-reason"]')[1]);
      out.posts = api.posts.slice();
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=cards)
    assert got["before"] is False and got["open"] is True and got["free"] is True and got["none"] == 0
    assert got["sentences"] == REASONS
    assert got["posts"] == [{"url": "/api/brain/proposals/10/reject", "body": {"code": "other", "note": REASONS[1]}}]


@NODE
def test_no_with_own_line_and_recheck_no_is_pick_drop(page, tmp_path):
    """직접 쓴 한 줄도 코드 other 로 거절. 다시 보기 카드의 [아니요] 문장은 pick drop + 까닭."""
    recheck = _link(2, _ask(yes={"act": "pick", "pick": "keep", "label": "예"}, question="이 연결이 아직 맞습니까?"),
                    action="link_recheck", bin_="content")
    cards = [_text_card(1, _ask(yes={"act": "apply", "pick": None, "label": "예"})), recheck]
    body = CLICK + """
      const one = api.q('[data-card-id="c1"] [data-ds-reject-box]');
      await press('c1', '아니요');
      const note = one.querySelector('[data-ds-reject-note]');
      const send = one.querySelector('[data-ds-act="reject-send"]');
      const off = send.disabled;
      note.value = '손님이 따로 물은 적이 없어요';
      note.dispatchEvent(new CustomEvent('input'));
      const on = !send.disabled;
      await api.click(send);
      await press('c2', '아니요');
      await api.click(api.q('[data-card-id="c2"] [data-ds-act="ask-reason"]'));
      return { off: off, on: on, posts: api.posts.slice() };"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=cards, before=ADDED, tmp=tmp_path)
    assert got["off"] is True and got["on"] is True
    assert got["posts"][0] == {"url": "/api/brain/proposals/10/reject", "body": {"code": "other", "note": "손님이 따로 물은 적이 없어요"}}
    assert got["posts"][1]["url"] == "/api/brain/proposals/20/pick"
    assert got["posts"][1]["body"]["pick"] == "drop" and got["posts"][1]["body"]["note"] == REASONS[0]


@NODE
def test_unsure_posts_then_folds_card_and_server_flag_folds_on_load(page):
    """[모르겠음] = POST …/unsure 뒤 '모르겠다고 한 것' 접힌 줄 맨 뒤로. 서버가 unsure 로 준 카드는 처음부터 접혀 있다."""
    cards = [_link(1, _ask()), _link(2, _ask()), dict(_link(3, _ask()), unsure=True)]
    body = CLICK + """
      const start = { open: api.ids('[data-ds-inbox-cards]'), folded: api.ids('[data-ds-inbox-later]') };
      await press('c1', '모르겠음');
      return { start: start, posts: api.posts.slice(), open: api.ids('[data-ds-inbox-cards]'), folded: api.ids('[data-ds-inbox-later]'),
               title: api.text(api.q('[data-ds-inbox-later-title]')) };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, bin_="rules")
    assert got["start"] == {"open": ["c1", "c2"], "folded": ["c3"]}
    assert got["posts"] == [{"url": "/api/brain/proposals/10/unsure", "body": {}}]
    assert got["open"] == ["c2"] and sorted(got["folded"]) == ["c1", "c3"]
    assert got["title"] == "모르겠다고 한 것 2건"


@NODE
def test_unsure_failure_keeps_card(page, tmp_path):
    """서버가 실패라고 하면 카드를 접지 않고 글로 알린다."""
    fail = """
      const plain = fetch;
      fetch = async function (url, init) {
        if (init && init.method === 'POST' && /\\/unsure$/.test(url)) return { status: 200, json: async () => ({ success: false, error: '지금은 안 돼요' }) };
        return plain(url, init);
      };"""
    cards = [_link(1, _ask())]
    body = CLICK + """
      await press('c1', '모르겠음');
      return { open: api.ids('[data-ds-inbox-cards]'), folded: api.ids('[data-ds-inbox-later]'),
               text: api.text(api.q('[data-card-id="c1"]')).indexOf('지금은 안 돼요') >= 0 };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, bin_="rules", before=fail, tmp=tmp_path)
    assert got == {"open": ["c1"], "folded": [], "text": True}


@NODE
def test_chain_single_candidate_yes_asks_both_then_sends_once(page, tmp_path):
    """고를 곳이 하나: [예] → '「B」에도 해당합니까?' → 예 = both · 아니요 = this. 중간엔 아무것도 보내지 않는다."""
    cards = [_link(1, _ask(chain=[CHAIN_B]), choices=[{"key": "lahom/w", "label": "합성 여닫이장", "type": "product_line"}]),
             _link(2, _ask(chain=[CHAIN_B]), choices=[{"key": "lahom/w", "label": "합성 여닫이장", "type": "product_line"}])]
    body = ROW + Q + CLICK + """
      await press('c1', '예');
      const mid = { q: q('c1'), row: row('c1'), posts: api.posts.length };
      await press('c1', '예');
      await press('c2', '예');
      await press('c2', '아니요');
      return { mid: mid, posts: api.posts.slice() };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, bin_="rules", before=ADDED, tmp=tmp_path)
    assert got["mid"] == {"q": "「합성 여닫이장」에도 해당합니까?", "row": ["예", "아니요", "모르겠음"], "posts": 0}
    assert [(p["url"], p["body"]["pick"], p["body"].get("to")) for p in got["posts"]] == [
        ("/api/brain/proposals/10/pick", "both", "lahom/w"), ("/api/brain/proposals/20/pick", "this", None)]


@NODE
def test_chain_no_asks_next_then_yes_picks_other(page, tmp_path):
    """[아니요] → '그러면 「B」와는 맞습니까?' → [예] 면 그 곳으로(pick other + to). 한 번만 보낸다."""
    cards = [_link(1, _ask(chain=[CHAIN_B, CHAIN_C]))]
    body = ROW + Q + CLICK + """
      await press('c1', '아니요');
      const first = { q: q('c1'), posts: api.posts.length };
      await press('c1', '아니요');
      const second = { q: q('c1'), posts: api.posts.length };
      await press('c1', '예');
      return { first: first, second: second, posts: api.posts.slice() };"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, bin_="rules", before=ADDED, tmp=tmp_path)
    assert got["first"] == {"q": CHAIN_B["question"], "posts": 0} and got["second"] == {"q": CHAIN_C["question"], "posts": 0}
    assert len(got["posts"]) == 1 and got["posts"][0]["url"] == "/api/brain/proposals/10/pick"
    assert got["posts"][0]["body"]["pick"] == "other" and got["posts"][0]["body"]["to"] == "lahom/d"


@NODE
def test_chain_no_all_the_way_opens_reject_box_and_sends_nothing(page):
    """끝까지 아니요 → 거절 칸이 열릴 뿐 — 그 사이 아무것도 안 보낸다. 문장을 눌러야 보낸다."""
    cards = [_link(1, _ask(chain=[CHAIN_B]))]
    body = CLICK + """
      const box = api.q('[data-card-id="c1"] [data-ds-reject-box]');
      await press('c1', '아니요');
      await press('c1', '아니요');
      const out = { open: api.shown(box), posts: api.posts.length };
      await api.click(box.querySelector('[data-ds-act="ask-reason"]'));
      out.sent = api.posts.slice();
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, bin_="rules")
    assert got["open"] is True and got["posts"] == 0
    assert got["sent"] == [{"url": "/api/brain/proposals/10/reject", "body": {"code": "other", "note": REASONS[0]}}]


@NODE
def test_text_card_edit_makes_yes_save_edited_text_and_link_card_has_edit_link(page):
    """② 는 [고치기] → 입력 칸 → [예] 가 '고친 글로 저장'(고친 글을 보낸다). 연결 카드는 [이 글 고치기] 링크."""
    cards = [_text_card(1, _ask(yes={"act": "apply", "pick": None, "label": "예"}, edit={"where": "text", "href": None})),
             _link(2, _ask(edit={"where": "item", "href": "/brain/items/lahom/s"}), bin_="content")]
    body = CLICK + """
      const card = api.q('[data-card-id="c1"]');
      const input = card.querySelector('[data-ds-edit="text"]');
      const start = { input: api.shown(input), yes: api.text(card.querySelector('[data-ds-ask-yes]')) };
      await api.click(card.querySelector('[data-ds-act="ask-edit"]'));
      const open = { input: api.shown(input), yes: api.text(card.querySelector('[data-ds-ask-yes]')) };
      input.value = '손본 글입니다';
      await api.click(card.querySelector('[data-ds-ask-yes]'));
      const link = api.q('[data-card-id="c2"] a[data-ds-ask-edit-link]');
      return { start: start, open: open, posts: api.posts.slice(), link: link && [api.text(link), link.getAttribute('href')] };"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=cards)
    assert got["start"] == {"input": False, "yes": "예"} and got["open"] == {"input": True, "yes": "고친 글로 저장"}
    assert got["posts"] == [{"url": "/api/brain/proposals/10/apply", "body": {"base_version": 1, "edits": {"text": "손본 글입니다"}}}]
    assert got["link"] == ["이 글 고치기", "/brain/items/lahom/s"]


@NODE
def test_card_without_ask_keeps_old_buttons(page):
    """ask 가 없는 카드는 예전 단추 줄 그대로."""
    body = """return { row: api.qa('[data-card-id="c1"] [data-ds-act]').map(api.text), ask: api.qa('[data-ds-ask]').length };"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=[_card(1, "content")])
    assert got["ask"] == 0 and "승인" in got["row"] and "보류" in got["row"]


@NODE
def test_phone_link_card_has_no_yes(page):
    """폰: ⑥ 연결 카드는 [아니요] [모르겠음] [PC에서 보기]만. 다시 보기 카드는 [아니요]도 없다. [PC에서 보기]는 접어 둔다."""
    cards = [_link(1, _ask(chain=[CHAIN_B])), _link(2, _ask(), action="link_recheck")]
    body = ROW + """
      await api.click(api.q('[data-ds-phone-pc-toggle]'));
      const labels = id => api.qa('[data-ds-phone-pc-list] [data-card-id="' + id + '"] [data-ds-ask-row] button').map(api.text);
      const out = { link: labels('c1'), recheck: labels('c2'), yes: api.qa('[data-ds-ask-yes]').length };
      await api.click(api.qa('[data-ds-phone-pc-list] [data-card-id="c1"] [data-ds-act="ask-pc"]')[0]);
      out.posts = api.posts.length;
      return out;"""
    got = _run(page(), body, cards=cards, phone=True, search="?tab=inbox")
    assert got["link"] == ["아니요", "모르겠음", "PC에서 보기"] and got["recheck"] == ["모르겠음", "PC에서 보기"]
    assert got["yes"] == 0 and got["posts"] == 0


def _confirm_card(n):
    """등급 B 확인이 필요한 ② 문장 카드 + 질문(yes = 승인)."""
    card = _text_card(n, _ask(question="이렇게 고칠까요?", yes={"act": "apply", "pick": None, "label": "예"}))
    card["main"]["confirm"] = {"field": "text", "value": "새 글"}
    return card


@NODE
def test_phone_ask_card_has_no_confirm_checkbox_and_yes_carries_confirm(page):
    """폰: 질문 카드는 확인란이 없고 [예] 한 번이 확인 — 보내는 값에 confirm 이 실린다."""
    body = """
      const card = api.q('[data-ds-phone-list] [data-card-id="c1"]');
      const out = { boxes: card.querySelectorAll('[data-ds-confirm]').length, q: api.text(card.querySelector('.fb-ask-q')) };
      await api.click(card.querySelector('[data-ds-act="apply"]'));
      out.posts = api.posts.slice();
      return out;"""
    got = _run(page(), body, cards=[_confirm_card(1)], phone=True, search="?tab=inbox&bin=content")
    assert got["boxes"] == 0 and got["q"] == "이렇게 고칠까요?"
    assert got["posts"] == [{"url": "/api/brain/proposals/10/apply",
                             "body": {"base_version": 1, "confirm": {"field": "text", "value": "새 글"}}}]


@NODE
def test_pc_ask_card_has_no_confirm_checkbox_and_yes_carries_confirm(page):
    """PC: 질문 카드도 같다. 질문 없는 카드는 확인란이 그대로 있다."""
    plain = _card(2, "content", fields=[{"field": "text", "before": "옛 글", "after": "새 글"}])
    plain["main"]["confirm"] = {"field": "text", "value": "새 글"}
    body = """
      const card = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      const out = { boxes: card.querySelectorAll('[data-ds-confirm]').length,
                    plain: api.qa('[data-ds-inbox-cards] [data-card-id="c2"] [data-ds-confirm]').length };
      await api.click(card.querySelector('[data-ds-ask-yes]'));
      out.posts = api.posts.slice();
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=content"), body, cards=[_confirm_card(1), plain])
    assert got["boxes"] == 0 and got["plain"] == 1
    assert got["posts"] == [{"url": "/api/brain/proposals/10/apply",
                             "body": {"base_version": 1, "confirm": {"field": "text", "value": "새 글"}}}]


@NODE
def test_phone_ask_card_keeps_what_changes_as_text(page):
    """폰: 확인란을 뺀 질문 카드도 무엇이 바뀌는지는 글 한 줄로 남는다('…로 바뀝니다.')."""
    card = _confirm_card(1)
    card["main"]["confirm"] = {"field": "title", "value": "D8"}
    card["main"]["fields"].append({"field": "title", "before": "D7", "after": "D8"})  # 바뀐 칸 둘 — 바뀜 한 줄(changeRow)이 안 나오는 카드
    body = """
      const card = api.q('[data-ds-phone-list] [data-card-id="c1"]');
      const line = card.querySelector('.fb-ask-change');
      return { boxes: card.querySelectorAll('[data-ds-confirm]').length, line: line ? api.text(line) : null };"""
    got = _run(page(), body, cards=[card], phone=True, search="?tab=inbox&bin=content")
    assert got["boxes"] == 0
    assert got["line"] and got["line"].endswith("바뀝니다.") and "D8" in got["line"] and "확인했습니다" not in got["line"]
