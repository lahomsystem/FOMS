"""③ 질문 카드 답 한 번에 저장 — 화면 스크립트(설계서 2026-11-26 온톨로지 잇기 3.2 · 카드 비평 S4 · S8 · S3) node 시험.

- 새 화면(``ds-inbox-question.js``): 답 하나 = POST ``…/<id>/answer`` 한 번. 결정 시간(view_ms)은 카드를 보인 때부터 누를 때까지의
  실제 값(예전에는 늘 0).
- 금액 알림: 서버가 ``saved`` 거짓 + 알림 한 줄을 주면 그 줄을 보이고 단추를 다시 살린다 — 같은 글로 다시 누르면 ``money_ok`` 를
  싣는다(대조군: 글을 바꾸면 싣지 않는다).
- 옛 화면(``brain-inbox-question.js``)도 같은 한 번 부르기.
가짜 DOM · 가짜 fetch(바깥으로 보내지 않는다) · 합성 자료만.
"""

from __future__ import annotations

from tests.domains.test_brain_ds_inbox_js import NODE, _run, page  # noqa: F401 — page 는 fixture
from tests.domains.test_brain_fix_inbox_js import _card
from tests.domains.test_brain_fix_inbox_js import _run as _old_run
from tests.domains.test_brain_reopen import _question_card

#: 시계 — 몸통이 ``document.body`` 의 data-clock 을 바꾸면 performance.now() 가 그 값을 낸다.
CLOCK = """
  window.performance = { now: function () { return Number(document.body.getAttribute('data-clock') || 1000); } };"""
#: 한 번에 저장 가짜 서버 — money_ok 없이 오면 금액 알림(saved 거짓), 있으면 저장.
MONEY = CLOCK + """
  const plain = fetch;
  fetch = async function (url, init) {
    const res = await plain(url, init);
    if (init && init.method === 'POST' && /\\/answer$/.test(url)) {
      const sent = JSON.parse(init.body);
      const data = sent.money_ok ? { saved: true, change_id: 10, edit: 777 }
                                 : { saved: false, change_id: 10, ask: 'calc_money', message: '합성 금액 알림 한 줄' };
      return { status: 200, json: async () => ({ success: true, data: data }) };
    }
    return res;
  };"""


@NODE
def test_one_post_per_answer_with_the_real_decision_time(page, tmp_path):
    body = """
      api.root.parentNode.setAttribute('data-clock', '4200');
      const box = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      await api.click(box.querySelector('[data-ds-answer="knowledge"]'));
      return { posts: api.posts, status: api.text(api.q('[data-ds-inbox-status]')) };"""
    got = _run(page("/brain?tab=inbox&bin=decide"), body, cards=[_question_card(1)], search="?tab=inbox&bin=decide",
               before=CLOCK, tmp=tmp_path)
    assert got["posts"] == [{"url": "/api/brain/proposals/10/answer", "body": {"code": "knowledge_right", "view_ms": 3200}}]
    assert got["status"] == "회사 지식이 맞는 것으로 결정했습니다."


@NODE
def test_money_alert_is_shown_once_and_the_same_text_pressed_again_saves(page, tmp_path):
    body = """
      const box = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      const save = () => box.querySelector('[data-ds-answer="outside-save"]');
      const input = () => box.querySelector('[data-ds-answer-text="outside"]');
      await api.click(box.querySelector('[data-ds-answer="outside"]'));
      input().value = '합성 손잡이는 12,345원';
      await api.click(save());
      const first = { status: api.text(box.querySelector('[data-ds-prop-status]')), disabled: save().disabled };
      input().value = '합성 손잡이는 23,456원';  // 글을 바꾸면 다시 묻는다(대조군)
      await api.click(save());
      await api.click(save());
      return { first: first, posts: api.posts, status: api.text(api.q('[data-ds-inbox-status]')) };"""
    got = _run(page("/brain?tab=inbox&bin=decide"), body, cards=[_question_card(1)], search="?tab=inbox&bin=decide",
               before=MONEY, tmp=tmp_path)
    assert got["first"] == {"status": "합성 금액 알림 한 줄", "disabled": False}  # 저장 전에 묻고 단추는 다시 눌린다
    url = "/api/brain/proposals/10/answer"
    base = {"code": "outside_right", "view_ms": 0, "base_version": 3}
    assert got["posts"] == [{"url": url, "body": {**base, "text": "합성 손잡이는 12,345원"}},
                            {"url": url, "body": {**base, "text": "합성 손잡이는 23,456원"}},
                            {"url": url, "body": {**base, "text": "합성 손잡이는 23,456원", "money_ok": True}}]
    assert got["status"] == "다른 곳의 내용이 맞는 것으로 결정했습니다."


@NODE
def test_old_screen_question_card_saves_in_one_call_too():
    card = _card(1, "decide")
    card["main"]["about"] = [{"key": "common/door", "title": "여닫이 문짝", "text": "옛 글", "version": 3}]
    body = """
      const box = api.q('[data-card-id="c1"]');
      await api.click(box.querySelector('[data-brain-answer="both"]'));
      box.querySelector('[data-brain-answer-text="both"]').value = ' 벽이 약하면 한 줄 ';
      await api.click(box.querySelector('[data-brain-answer="both-save"]'));
      const first = api.posts.slice();
      await api.click(api.q('[data-card-id="c1"] [data-brain-answer="knowledge"]'));
      return { first: first, all: api.posts };"""
    got = _old_run(body, cards=[card], search="?tab=inbox&bin=decide")
    url = "/api/brain/proposals/10/answer"
    assert got["first"] == [{"url": url, "body": {"code": "both_right", "view_ms": 0, "text": "벽이 약하면 한 줄",
                                                  "base_version": 3}}]
    assert got["all"][1:] == [{"url": url, "body": {"code": "knowledge_right", "view_ms": 0}}]


@NODE
def test_card_without_related_knowledge_still_has_direct_write_box(page, tmp_path):
    card = _question_card(1)
    card["main"]["about"] = []
    body = """
      const box = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      const labels = Array.from(box.querySelectorAll('button')).map((b) => api.text(b));
      await api.click(box.querySelector('[data-ds-answer="direct"]'));
      box.querySelector('[data-ds-answer-text="direct"]').value = '합성 맞는 말';
      await api.click(box.querySelector('[data-ds-answer="direct-save"]'));
      return { labels: labels, posts: api.posts };"""
    got = _run(page("/brain?tab=inbox&bin=decide"), body, cards=[card], search="?tab=inbox&bin=decide", tmp=tmp_path)
    assert "맞는 말 직접 쓰기" in got["labels"] and "보류" in got["labels"]
    assert "왼쪽이 맞음" not in got["labels"] and "오른쪽이 맞음" not in got["labels"]  # 찾은 지식이 없으면 왼쪽 · 오른쪽도 없다
    assert got["posts"][0]["body"]["code"] == "outside_right" and got["posts"][0]["body"]["text"] == "합성 맞는 말"


def _real_card(title: str, about: list) -> dict:
    card = _question_card(1)
    card["title"] = card["name"] = title
    card["main"]["sentence"] = title
    card["main"]["about"] = about
    return card


@NODE
def test_card_without_found_knowledge_draws_no_fake_sides_and_only_two_buttons(page, tmp_path):
    body = """
      const box = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      const buttons = Array.from(box.querySelector('.f-actions').querySelectorAll('button')).map((b) => api.text(b));
      return { buttons: buttons, text: api.text(box), pair: !!box.querySelector('.fb-pair') };"""
    title = "무몰딩 천고 한도를 네 항목이 글로 되풀이한다 — 새 규격 항목 하나를 정본으로 두고 가리킨다(새 4)."
    got = _run(page("/brain?tab=inbox&bin=decide"), body, cards=[_real_card(title, [])], search="?tab=inbox&bin=decide",
               before=CLOCK, tmp=tmp_path)
    assert got["pair"] is False and "왼쪽" not in got["text"] and "오른쪽" not in got["text"]
    assert got["buttons"][:2] == ["맞는 말 직접 쓰기", "보류"] and len(got["buttons"]) == 2
    assert "정본" not in got["text"].split("자세히")[0] and "(새 4)" not in got["text"].split("자세히")[0]
    assert got["text"].count("무몰딩 천고 한도를") == 2  # 위 제목 한 번 + 접힌 '자세히(관리용)' 원문 한 번


@NODE
def test_card_with_found_knowledge_keeps_four_buttons_and_plain_words(page, tmp_path):
    body = """
      const box = api.q('[data-ds-inbox-cards] [data-card-id="c1"]');
      return { buttons: Array.from(box.querySelector('.f-actions').querySelectorAll('button')).map((b) => api.text(b)),
               text: api.text(box) };"""
    title = "배송 · 시공 기간: 스토어 상세 '2주 이내'와 '5~7일'(D84 ③) — 기준 단계가 다르다."
    about = [{"key": "common/ship", "title": "배송 · 시공 기간", "text": "합성 기간 글", "version": 3}]
    got = _run(page("/brain?tab=inbox&bin=decide"), body, cards=[_real_card(title, about)], search="?tab=inbox&bin=decide",
               before=CLOCK, tmp=tmp_path)
    assert got["buttons"][:5] == ["왼쪽이 맞음", "오른쪽이 맞음", "맞는 말 직접 쓰기", "둘 다 맞음", "보류"]
    assert "왼쪽: 회사 지식 '배송 · 시공 기간'" in got["text"] and "기준으로 삼는 단계가 서로 다릅니다" in got["text"]
