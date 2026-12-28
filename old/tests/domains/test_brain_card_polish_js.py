"""카드 다듬기 화면 스크립트(설계 글 ``docs/specs/2026-11-29-brain-card-polish_SPEC.md`` 1단계 1 · 2 · 5 · 2단계 · 6절) node 시험.

- 시계(``ds-inbox-clock.js``): 보인 시간만 · 한 번에 한 장 · 다시 그려도 제안 번호로 이어 간다.
- 넣기 본문은 잰 시간이 없으면 ``view_ms`` 를 싣지 않는다.
- ⑥ 연결 카드 단추에 끝 이름 · 다시 보기 카드 단추 · 고르기 보내기 · 다른 곳 뒤 [되돌리기] 가 넣은 연결 번호를 싣는다.
- 거절은 칩 하나 고르기 + 한 줄(2자 넘게) 뒤에만 보낸다 · 연결 카드는 한 줄만.
- ⑥ 은 서버 차례 그대로 · 글은 textContent 만 · 인라인 스타일 없음 · 새 파일 줄 상한.
가짜 DOM(``test_brain_fix_inbox_js.HARNESS``) · 가짜 fetch(바깥으로 보내지 않는다) · 합성 자료만.
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from tests.domains.test_brain_ds_inbox_js import NODE, _node, _run, page  # noqa: F401 — page 는 fixture
from tests.domains.test_brain_fix_inbox_js import _card

ROOT = Path(__file__).resolve().parents[2]
DS = ROOT / "static/js/brain/ds"
CLOCK = DS / "ds-inbox-clock.js"
LINKPICK = DS / "ds-inbox-linkpick.js"
CHANGED = [CLOCK, LINKPICK, DS / "ds-inbox-card.js", DS / "ds-inbox-act.js", DS / "ds-inbox-kit.js", DS / "ds-inbox-phone.js",
           DS / "ds-inbox-view.js", DS / "ds-inbox-table.js", DS / "ds-inbox-undo.js"]


def _clock(body: str):
    script = (f"const k = require({json.dumps(str(CLOCK))}); let t = 0; const now = () => t;"
              f"const out = (() => {{ {body} }})(); process.stdout.write(JSON.stringify(out));")
    run = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    return json.loads(run.stdout)


@NODE
def test_clock_counts_visible_time_only():
    got = _clock("""
      const c = k.make(now);
      c.see('7', 400); t = 1000;           // 1초 보임
      c.wake(false); t = 3000;             // 창이 뒤로 — 세지 않음
      c.wake(true); t = 3500;              // 다시 앞 — 0.5초
      c.see('7', 0); t = 9000;             // 반 넘게 안 보임 — 세지 않음
      return [c.ms('7'), c.ms('8')];""")
    assert got == [1500, 0]


@NODE
def test_clock_one_card_at_a_time():
    got = _clock("""
      const c = k.make(now);
      c.see('a', 300); t = 1000;
      c.see('b', 500); t = 3000;           // 더 많이 보이는 b 만
      c.forget('b'); t = 3500;             // b 를 정하면 a 로 돌아온다
      return [c.ms('a'), c.ms('b'), c.ms('a') + c.ms('b')];""")
    assert got == [1500, 2000, 3500]  # 합이 실제로 지난 시간과 같다


@NODE
def test_clock_same_height_goes_to_touched_card():
    """스테이징 실화면(11-29) — 똑같이 다 보이는 카드 둘 가운데 번호가 작은 쪽에만 세어, 거절한 카드는 0 이었다."""
    got = _clock("""
      const c = k.make(now);
      c.see('216', 193); c.see('308', 193); t = 1000;   // 똑같이 보임 — 먼저 세던 216
      c.point('308'); t = 5000;                          // 손이 간 308 에 4초
      c.see('308', 0); t = 6000;                         // 308 이 안 보이면 보이는 216 으로
      return [c.ms('216'), c.ms('308')];""")
    assert got == [2000, 4000]


@NODE
def test_clock_same_height_keeps_current_card():
    got = _clock("""
      const c = k.make(now);
      c.see('9', 200); t = 1000;
      c.see('3', 200); t = 3000;                         // 번호가 작아도 같으면 세던 9 를 그대로
      c.point('3'); c.forget('3'); t = 4000;             // 정한 카드는 손이 간 카드에서도 뺀다
      return [c.ms('9'), c.ms('3')];""")
    assert got == [4000, 0]


@NODE
def test_clock_remeasures_when_card_grows():
    body = f"""
      let t = 0; let io = null; let ro = null; const log = [];
      class IO {{ constructor(cb) {{ this.cb = cb; io = this; }} observe(n) {{ log.push('see'); }} unobserve() {{ log.push('drop'); }} }}
      class RO {{ constructor(cb) {{ this.cb = cb; ro = this; }} observe() {{}} unobserve() {{}} }}
      const node = () => {{ const a = {{}}; return {{ setAttribute(k, v) {{ a[k] = String(v); }}, getAttribute(k) {{ return a[k]; }} }}; }};
      global.window = {{ IntersectionObserver: IO, ResizeObserver: RO, innerHeight: 800, performance: {{ now: () => t }} }};
      global.document = {{ addEventListener() {{}}, visibilityState: 'visible' }};
      const k = require({json.dumps(str(CLOCK))});
      const card = node(); k.watch(card, 308); log.length = 0;
      ro.cb([{{ target: card }}]);                         // 거절 칸을 열어 키가 커짐 — 다시 지켜봐 새로 잰다
      ro.cb([{{ target: node() }}]);                       // 모르는 노드는 무시
      process.stdout.write(JSON.stringify(log));"""
    run = subprocess.run(["node", "-e", body], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    assert json.loads(run.stdout) == ["drop", "see"]


@NODE
def test_clock_survives_rerender_by_change_id():
    body = f"""
      let t = 0; let observer = null;
      class IO {{ constructor(cb) {{ this.cb = cb; observer = this; }} observe() {{}} unobserve(n) {{ n.gone = true; }} }}
      const node = () => {{ const a = {{}}; return {{ attrs: a, setAttribute(k, v) {{ a[k] = String(v); }},
                                                getAttribute(k) {{ return a[k]; }} }}; }};
      global.window = {{ IntersectionObserver: IO, innerHeight: 800, performance: {{ now: () => t }} }};
      global.document = {{ addEventListener() {{}}, visibilityState: 'visible' }};
      const k = require({json.dumps(str(CLOCK))});
      const fire = (n, ratio, h) => observer.cb([{{ target: n, isIntersecting: ratio > 0, intersectionRatio: ratio,
                                                   intersectionRect: {{ height: h }} }}]);
      const first = node(); k.watch(first, 7); fire(first, 0.8, 300); t = 1000;
      const again = node(); k.watch(again, 7);              // 결정 뒤 목록을 다시 그림 — 같은 제안 번호
      fire(first, 0, 0);                                     // 옛 노드 소식은 무시
      fire(again, 0.8, 300); t = 1500;
      const small = node(); k.watch(small, 8); fire(small, 0.3, 100); t = 2000;   // 반 안 보임 — 안 센다
      const tall = node(); k.watch(tall, 9); fire(tall, 0.4, 420); t = 2600;      // 화면보다 큰 카드가 화면 반을 덮음 — 더 많이 보임
      const out = [k.ms(7), k.ms(8), k.ms(9), first.gone === true];
      k.done(9); t = 3000;
      out.push(k.ms(7));
      process.stdout.write(JSON.stringify(out));"""
    run = subprocess.run(["node", "-e", body], capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
    assert json.loads(run.stdout) == [2000, 0, 600, True, 2400]  # 다시 그려도 7 은 이어 세고, 9 를 정하면 7 로 돌아온다


@NODE
def test_apply_body_omits_missing_ms():
    got = _node("[r.applyBody({base_version: 3}, {viewMs: 0}), r.applyBody({base_version: 3}, {viewMs: 0.4}),"
                " r.applyBody({base_version: 3}, {viewMs: 3.6}), r.applyBody({base_version: 3}, {})]")
    assert got == [{"base_version": 3}, {"base_version": 3}, {"base_version": 3, "view_ms": 4}, {"base_version": 3}]


def _link_card(n: int, *, choices=None, action=None, proof=None) -> dict:
    card = _card(n, "rules", phone_ok=False, bulk_ok=False, fields=[])
    card["main"].update(op="link_remove" if action else "link_add", grade="B", ai=not action, action=action,
                        reason="밤 배우기 이어 붙이기 — 합성 키 큰 장에 걸려요", base_version=4 if action else None,
                        link={"kind": "applies_to", "from": "lahom/r", "to": "lahom/s", "from_label": "합성 높이 추가비",
                              "to_label": "합성 슬라이딩장"},
                        choices=choices or [], proof=proof, meaning="규칙과 제품 · 옵션을 잇기만 해요. 글 · 금액은 그대로예요.")
    return card


#: 고르기 가짜 서버 — /pick 은 같이 넣은 연결 번호를 돌려준다.
ADDED = """
  const plain = fetch;
  fetch = async function (url, init) {
    const res = await plain(url, init);
    if (init && init.method === 'POST' && /\\/pick$/.test(url)) {
      return { status: 200, json: async () => ({ success: true, data: { message: '정했어요.', change_id: 10, added: 99 } }) };
    }
    return res;
  };"""
TEXTS = """
  const texts = id => api.qa('[data-card-id="' + id + '"] .fb-pick button').map(api.text);
"""


@NODE
def test_link_card_buttons_name_targets(page, tmp_path):
    cards = [_link_card(1, choices=[{"key": "lahom/w", "label": "합성 여닫이장", "type": "product_line"}],
                        proof={"from": "case", "text": "합성 슬라이딩장은 높이 추가가 붙어요"}),
             _link_card(2, action="link_recheck", choices=[{"key": "lahom/d", "label": "합성 슬라이딩 도어", "type": "option"}],
                        proof={"from": "none", "text": "지식 글에 「합성 슬라이딩장」 이름은 없어요."})]
    body = TEXTS + """
      const one = api.q('[data-card-id="c1"]');
      const out = { link: texts('c1'), recheck: texts('c2'),
                    asks: api.qa('.fb-prop p.f-h6').map(api.text),
                    proof: api.qa('[data-card-id="c1"] .fb-prop p').map(api.text),
                    ai: api.qa('[data-card-id="c2"] .f-ai-mark').length, table: api.qa('table.fb-rows').length };
      await api.click(one.querySelector('[data-pick="other"]'));
      out.posts = api.posts.slice();
      await api.click(api.q('[data-ds-inbox-undo-do]'));
      out.undo = api.posts[api.posts.length - 1];
      return out;"""
    got = _run(page("/brain?tab=inbox&bin=rules"), body, cards=cards, search="?tab=inbox&bin=rules", before=ADDED,
               tmp=tmp_path)
    assert got["table"] == 0  # ⑥ 은 표가 아니라 카드
    assert got["link"] == ["'합성 슬라이딩장'과 연결", "'합성 여닫이장'과 연결", "둘 다 연결", "거절", "보류"]
    assert got["recheck"] == ["연결 유지", "'합성 슬라이딩 도어'로 연결 대상 변경", "연결 해제", "보류"]
    assert got["asks"] == ["'합성 높이 추가비'를 '합성 슬라이딩장'과 연결할까요?", "'합성 높이 추가비'를 '합성 슬라이딩장'과 연결한 것이 맞습니까?"]
    assert "AI가 제안한 이유: 합성 키 큰 장에 걸려요" in got["proof"]  # 기계 머리 '밤 배우기 이어 붙이기 —' 는 뺀다
    assert "상담 내용: '합성 슬라이딩장은 높이 추가가 붙어요'" in got["proof"] and got["ai"] == 0
    assert got["posts"] == [{"url": "/api/brain/proposals/10/pick",
                             "body": {"pick": "other", "base_version": None, "to": "lahom/w"}}]
    assert got["undo"] == {"url": "/api/brain/proposals/10/reopen", "body": {"undo_link": 99}}


@NODE
def test_reject_send_needs_line(page, tmp_path):
    cards = [_card(1, "content"), dict(_link_card(2), bin="content")]  # ② 연결 카드(꼭 같이 · 같이 못 함 같은 한 장씩)
    body = """
      const one = api.q('[data-card-id="c1"]');
      const send = () => one.querySelector('[data-ds-act="reject-send"]');
      const note = one.querySelector('[data-ds-reject-note]');
      const type = async (box, v) => { const n = box.querySelector('[data-ds-reject-note]'); n.value = v;
                                       n.dispatchEvent(new CustomEvent('input')); };
      await api.click(one.querySelector('[data-ds-act="reject"]'));
      const steps = [send().disabled];
      await type(one, '합성 손님 일');
      steps.push(send().disabled);                       // 칩을 안 골랐다
      await api.click(one.querySelector('[data-reject-code="one_customer"]'));
      steps.push(send().disabled, api.posts.length);     // 칩은 고르기만 — 보내지 않는다(글이 있으니 켜짐)
      await type(one, '가');
      steps.push(send().disabled);                       // 한 글자
      await type(one, '합성 그 손님만 따로 부탁');
      steps.push(send().disabled);
      const pressed = one.querySelectorAll('[data-reject-code]').filter(b => b.getAttribute('aria-pressed') === 'true')
        .map(b => b.getAttribute('data-reject-code'));
      await api.click(send());
      const two = api.q('[data-card-id="c2"]');
      await api.click(two.querySelector('[data-ds-act="reject"]'));
      const linkChips = two.querySelectorAll('[data-reject-code]').length;
      const label = api.text(two.querySelector('[data-ds-reject-box] label'));
      await type(two, '합성 여닫이장에도 걸려요');
      await api.click(two.querySelector('[data-ds-act="reject-send"]'));
      return { steps: steps, pressed: pressed, chips: linkChips, label: label, posts: api.posts };"""
    got = _run(page("/brain?tab=inbox"), body, cards=cards, search="?tab=inbox&bin=content", tmp=tmp_path)
    assert got["steps"] == [True, True, False, 0, True, False] and got["pressed"] == ["one_customer"]
    assert got["chips"] == 0 and got["label"] == "연결하지 않는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다."
    assert got["posts"][0] == {"url": "/api/brain/proposals/10/reject", "body": {"code": "one_customer",
                                                                               "note": "합성 그 손님만 따로 부탁"}}
    assert got["posts"][-1] == {"url": "/api/brain/proposals/20/reject", "body": {"code": "other", "note": "합성 여닫이장에도 걸려요"}}


@NODE
def test_rules_bin_keeps_server_order():
    cards = [_link_card(3), _link_card(1), _link_card(2)]
    cards[0]["main"]["link"]["from_label"] = "하"
    cards[1]["main"]["link"]["from_label"] = "가"
    got = _node("v.inBin(data, 'rules').map(c => c.id)", cards)
    assert got == ["c3", "c1", "c2"]  # 이름 순으로 바꾸지 않는다(서버의 쓰임 × 위험 차례)
    assert _node("[v.find('rules').secs, (v.setEst({rules: 12}), v.secsOf(v.find('rules'))), (v.setEst(null), v.secsOf(v.find('rules')))]") \
        == [25, 12, 25]


def test_textcontent_only_no_inline_style():
    for path in CHANGED:
        code = path.read_text(encoding="utf-8")
        assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|\.style\b|style\s*=", code), path.name


def test_new_files_under_300_lines():
    sizes = {path.name: len(path.read_text(encoding="utf-8").splitlines()) for path in CHANGED}
    assert all(n < 300 for n in sizes.values()), sizes
    assert sizes["ds-inbox-clock.js"] <= 135 and sizes["ds-inbox-linkpick.js"] <= 120


@NODE
def test_link_card_says_what_it_links(page, tmp_path):
    """연결 카드 — 맨 위 한 문장 · 두 지식 글 나란히 · 토막 이유 숨김 · 고를 곳 안내 · 확인 칸 글 · 겹친 종류 이름 한 번."""
    link = {"kind": "answers", "from": "lahom/t", "to": "lahom/s", "from_label": "도면 요청", "to_label": "맞춤 견적 문의",
            "sentence": "손님이 「맞춤 견적 문의」를 물으면 AI가 「도면 요청」 문구를 참고해 답합니다.",
            "question": "손님이 「맞춤 견적 문의」를 물으면 「도면 요청」 문구를 참고해 답하는 게 맞습니까?"}
    glance = {"from": "도면과 현장 사진을 보내 주세요", "to": ""}
    plain = _link_card(1, proof=None)
    plain["main"].update(link=link, glance=glance, reason="같은 주제의 가격 · 규격 규칙을 자세히 풂",
                         confirm={"field": "evidence_ref", "value": "x"}, base={"changed": False})
    plain["title"] = plain["name"] = "도면 요청 " + "상용구"
    plain["type"] = "template"
    plain["bin"] = "content"
    picked = _link_card(2, choices=[{"key": "lahom/w", "label": "합성 여닫이장", "type": "product_line"}])
    picked["main"].update(link=link, glance=glance)
    picked["bin"] = "content"
    body = """
      return { c1: api.qa('[data-card-id="c1"] .fb-prop p').map(api.text),
               glance: api.qa('[data-card-id="c1"] .fb-glance p').map(api.text),
               confirm: api.qa('[data-card-id="c1"] .fb-confirm').map(api.text),
               head: api.qa('[data-card-id="c1"] .f-strong').map(api.text).slice(0, 1),
               c2: api.qa('[data-card-id="c2"] .fb-prop p').map(api.text).slice(0, 4) };"""
    got = _run(page("/brain?tab=inbox"), body, cards=[plain, picked], search="?tab=inbox&bin=content", before="",
               tmp=tmp_path)
    assert got["c1"][0] == link["sentence"] and not any("자세히 풂" in t for t in got["c1"])
    assert got["glance"] == ["「도면 요청」 글: 도면과 현장 사진을 보내 주세요", "「맞춤 견적 문의」 글: (보일 글이 없습니다)"]
    assert got["confirm"] == ["두 지식이 이어지는 게 맞는지 확인했습니다"]
    assert any(h == "도면 요청" for h in got["head"]) or got["head"] == []  # 끝에 또 붙은 종류 이름은 뺀다
    assert link["question"] in got["c2"] and link["sentence"] not in got["c2"]
