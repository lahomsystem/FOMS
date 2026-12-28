/**
 * AI 직원 'AI 시험' 칸의 '고친 답 시험 문제' 확인(설계서 docs/specs/2026-12-15-ai-eval-grow-from-corrections_SPEC.md 3.4 · 3.5) —
 * partials/agents_evals.html 의 [data-ds-evals-grow](ADMIN 에게만 있다).
 *
 * - ds-agents.js 가 직원을 그릴 때마다 내는 document 'ds:agents-detail' 이벤트({key})를 듣는다. 상담 AI(cs)면 GET data-grow-url
 *   로 '시험에 넣을지 물어볼 고친 답'과 '이미 넣은 문제'를 읽는다. 다른 직원이면 자리를 숨긴다.
 * - 물어볼 줄: 손님 글 · AI 초안 · 직원 답 세 덩어리 + 'AI 판정' 한 줄 + [시험에 넣기] [넣지 않기].
 *   POST data-grow-url {id, action: approve | reject} → 그 줄을 걷고 한 줄 수를 고친다. 이미 처리했거나 가득 찬 때(409)는
 *   서버 글을 빨간 줄로 보이고 목록을 다시 읽는다.
 * - 넣은 문제는 접어 둔다('넣은 문제 N개 보기'). 펼친 줄은 같은 모양에 [빼기] 하나(action: remove).
 * - 이 조각은 본문 안이라 brain-dom.js 보다 먼저 실릴 수 있다 — 듣개만 바로 걸고 그리기는 이벤트 때 window.FOMS_BRAIN_DOM 을 쓴다.
 * fetch 는 brain-dom.js 한 곳(try/catch · success 확인) · 글은 textContent 만 · 듣개는 한 번만(window.__FOMS_DS_EVAL_GROW_BOUND).
 */
(function () {
  'use strict';

  if (window.__FOMS_DS_EVAL_GROW_BOUND) return;
  window.__FOMS_DS_EVAL_GROW_BOUND = true;

  /** AI 판정 코드 한 개의 말. 사진 답은 따로 문장 전체를 쓴다. */
  var VERDICT = {
    pass: '통과',
    fail_conflict: '사실이 틀림',
    fail_promise: '없는 약속',
    fail_unanswered: '답을 빠뜨림'
  };
  var PHOTO_TEXT = '직원 답이 사진이라 글만으로는 판단할 수 없습니다';
  var OTHER_TEXT = '규칙에 걸림';
  var state = { key: '', busy: false, seq: 0, cap: 0 };

  function dom() { return window.FOMS_BRAIN_DOM; }
  function root() { return document.querySelector('[data-ds-evals-grow]'); }
  function part(name) {
    var box = root();
    return box ? box.querySelector('[data-ds-evals-grow-' + name + ']') : null;
  }

  /** 코드 하나 → 말(모르는 코드는 '규칙에 걸림'). */
  function word(code) { return Object.prototype.hasOwnProperty.call(VERDICT, code) ? VERDICT[code] : OTHER_TEXT; }

  /** 'a,b' 꼴 코드 → 'AI 판정: …' 한 줄 글. 코드가 비면 빈 글(줄을 그리지 않는다). */
  function verdictText(code) {
    var parts = String(code || '').split(',').map(function (one) { return one.trim(); }).filter(Boolean);
    if (!parts.length) return '';
    if (parts.indexOf('photo') >= 0) return 'AI 판정: ' + PHOTO_TEXT;
    if (parts.length === 1) return 'AI 판정: ' + word(parts[0]);
    if (parts[0] === parts[1]) return 'AI 판정: 두 번 다 ' + word(parts[0]);
    return 'AI 판정: 한 번은 ' + word(parts[0]) + ', 한 번은 ' + word(parts[1]);
  }

  /** 맨 위 한 줄 수 — 오류 글이 오면 그 글(빨강). */
  function paintCount(errorText) {
    var node = part('count');
    var list = part('list');
    if (!node || !list) return;
    var shown = list.children.length;
    node.textContent = errorText || (shown ? '시험에 넣을지 물어볼 고친 답 ' + shown + '건' : '지금은 물어볼 고친 답이 없습니다.');
    node.classList.toggle('is-error', Boolean(errorText));
    list.hidden = !shown;
  }

  /** 접힌 칸 — 넣은 문제 수 · 빈 칸이면 숨김. */
  function paintAdded() {
    var box = part('added');
    var list = part('added-list');
    var title = part('added-title');
    if (!box || !list || !title) return;
    var count = list.children.length;
    title.textContent = '넣은 문제 ' + count + '개 보기' + (state.cap ? ' (최대 ' + state.cap + '개)' : '');
    box.hidden = !count;
  }

  function button(label, cls, onClick) {
    var node = dom().el('button', { cls: 'f-btn' + (cls ? ' ' + cls : ''), text: label, attrs: { type: 'button' } });
    node.addEventListener('click', onClick);
    return node;
  }

  /** 이름 · 글 한 덩어리(글은 줄바꿈 그대로). */
  function block(label, text) {
    var el = dom().el;
    return el('div', { cls: 'f-col', children: [
      el('span', { cls: 'f-small f-muted', text: label }),
      el('p', { cls: 'f-quote fb-evals-mark-text', text: text })] });
  }

  function setDisabled(li, disabled) {
    Array.prototype.slice.call(li.querySelectorAll('button')).forEach(function (node) { node.disabled = disabled; });
  }

  /** 누른 일 하나 보내기 — 되면 목록을 서버 답 그대로 다시 읽는다(수 · 넣은 문제가 함께 맞는다). 안 되면 서버 글을 빨간 줄로. */
  async function send(li, item, action) {
    var box = root();
    if (!box || state.busy) return;
    state.busy = true;
    setDisabled(li, true);
    var res = await dom().postJson(box.getAttribute('data-grow-url'), { id: item.id, action: action });
    state.busy = false;
    if (res.ok) {
      await load();
      return;
    }
    var conflict = res.data && /^EVAL_GROW_GONE$|^EVAL_ADDED_FULL$/.test(res.data.code || '');
    var message = res.error || '저장하지 못했습니다.';
    if (conflict) await load();
    else setDisabled(li, false);
    paintCount(message);
  }

  /** 줄 하나 — 손님 글 · AI 초안 · 직원 답 · AI 판정 한 줄 · 단추. */
  function row(item, buttons) {
    var el = dom().el;
    var li = el('li', { cls: 'f-col fb-evals-mark', attrs: { 'data-ds-evals-grow-item': String(item.id) } });
    li.appendChild(block('고객 문의', item.question));
    li.appendChild(block('AI 초안', item.draft));
    li.appendChild(block('직원 답변', item.staff));
    var verdict = verdictText(item.code);
    if (verdict) li.appendChild(el('p', { cls: 'f-small fb-evals-grow-verdict', text: verdict }));
    var acts = el('div', { cls: 'fb-evals-mark-acts' });
    buttons.forEach(function (spec) {
      acts.appendChild(button(spec.label, spec.cls, function () { send(li, item, spec.action); }));
    });
    li.appendChild(acts);
    return li;
  }

  function fill(list, items, buttons) {
    dom().clear(list);
    (items || []).forEach(function (item) { list.appendChild(row(item, buttons)); });
  }

  /** GET data-grow-url → 두 목록을 새로 그린다(늦게 온 앞 답은 버린다). */
  async function load() {
    var box = root();
    if (!box) return;
    state.seq += 1;
    var mine = state.seq;
    var res = await dom().getJson(box.getAttribute('data-grow-url'));
    if (mine !== state.seq || state.key !== 'cs') return;
    box.hidden = false;
    if (!res.ok || !res.data) {
      fill(part('list'), [], []);
      fill(part('added-list'), [], []);
      paintCount(res.error || '고친 답 시험 문제를 불러오지 못했습니다.');
      paintAdded();
      return;
    }
    state.cap = res.data.added_cap || 0;
    fill(part('list'), res.data.pending, [
      { label: '시험에 넣기', cls: 'f-btn-success', action: 'approve' },
      { label: '넣지 않기', cls: 'f-btn-danger', action: 'reject' }]);
    fill(part('added-list'), res.data.added, [{ label: '빼기', cls: 'f-btn-danger', action: 'remove' }]);
    paintCount();
    paintAdded();
  }

  document.addEventListener('ds:agents-detail', function (event) {
    var detail = event.detail || {};
    state.key = detail.key || '';
    var box = root();
    if (!box || !dom()) return;
    if (state.key === 'cs') {
      load();
      return;
    }
    state.seq += 1;  // 읽는 중이던 답은 버린다
    box.hidden = true;
  });
})();
