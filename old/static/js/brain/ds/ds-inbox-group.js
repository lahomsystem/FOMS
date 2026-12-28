/**
 * 새 승인 대기 화면 — 묶음 카드(설계 글 docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md 묶음(⑤)).
 *
 * 서버가 data.groups 로 내려 준 묶음(같은 끝 · 같은 시작의 ⑥ 규칙 잇기 · ④ 같은 값 표시 연결)을 그 묶음의 맨 앞 카드로 그린다.
 * 카드 하나: 서버 질문 · 줄마다 이름과 글 앞머리 · [예, 모두 맞습니다] [아니요, 틀린 것이 있습니다] [모르겠음].
 * 아니요 → 줄마다 '틀림' 표시 → [표시한 것만 빼고 저장](표시가 하나도 없으면 저장하지 않고 안내만).
 * 모르겠음 = 묶음 안 카드마다 POST …/<번호>/unsure 로 서버에 남기고 목록을 다시 읽는다(서버는 모르겠음 카드를 묶지 않아 낱장 맨 뒤로 간다).
 * 저장 뒤 승인한 줄이 있으면 방금 정한 줄(FOMS_DS_INBOX_UNDO)에 [묶음 되돌리기]를 놓는다(POST …/proposals/group/undo).
 * 본 시간(seen_ms)은 묶음 카드가 처음 그려진 때부터 센다. 저장은 POST /api/brain/proposals/group — 끝나면 목록을 다시 읽는다.
 * 목록 꾸러미(data.cards)에는 묶음마다 '자리표 카드' 하나를 맨 앞에 넣어(merge) 수 · 묶음 줄 · 폰 나누기가 그대로 돌게 한다.
 * 글은 textContent 만 · 인라인 스타일 없음 · fetch 는 brain-dom.js 한 곳(try/catch + success 검사).
 * FOMS_DS_INBOX_GROUP = { merge(data), build(card), place(list, later, cards, deferred), stub(card) }
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var kit = window.FOMS_DS_INBOX_KIT;
  if (!dom || !kit) return;
  var el = dom.el;
  var known = {};  // 묶음 번호 → 묶음
  var shown = {};  // 묶음 번호 → 처음 그린 시각(ms)
  var busy = {};

  function now() {
    return window.performance && window.performance.now ? window.performance.now() : Date.now();
  }

  /** 묶음 → 자리표 카드(수 · 묶음 줄 · 폰 나누기용). 연결 더하기(④ 같은 값 표시)는 ④ 묶음, 그 밖은 ⑥ 묶음. */
  function stubOf(group) {
    known[group.id] = group;
    return { id: group.id, group: group, bin: group.kind === 'copy_in' ? 'mark' : 'rules', type: '', title: group.question,
             name: group.question, attached: [], main: { id: -1, bulk_ok: false, link: { kind: group.kind } } };
  }

  /** 목록 꾸러미 맨 앞에 묶음 자리표 카드를 넣는다(묶음에 든 카드는 서버가 이미 뺐다). */
  function merge(data) {
    if (!data) return;
    data.cards = (data.groups || []).map(stubOf).concat(data.cards || []);
  }

  function setStatus(card, text, kind) {
    dom.setStatus(card.querySelector('[data-ds-group-status]'), text, kind);
  }

  /** 이름 없음 줄 — 시작 글 머리 · 끝 글 머리를 위아래로 나란히(상대 이름이 글에 없어 두 글을 보고 판단한다). */
  function pairOf(item) {
    function line(label, text) {
      return el('p', { cls: 'f-small fb-group-pair-line', children: [
        el('span', { cls: 'f-muted fb-group-pair-tag', text: label }), el('span', { text: text || '(글 없음)' })] });
    }
    return el('div', { cls: 'f-col f-gap4 fb-group-pair', children: [line('시작 글', item.front_from), line('끝 글', item.front_to)] });
  }

  function row(item) {
    var wrong = kit.button('틀림', null, 'f-btn-small f-btn-minimal', null);
    wrong.setAttribute('data-ds-group-wrong', String(item.id));
    wrong.setAttribute('aria-pressed', 'false');
    wrong.hidden = true;
    var pair = item.front_from !== undefined || item.front_to !== undefined;
    var cells = [
      el('span', { cls: 'f-small f-muted f-num', text: String(item.n) }),
      el('span', { cls: 'f-strong f-ellipsis', text: item.name || '' })];
    if (!pair) cells.push(el('span', { cls: 'f-small f-muted f-ellipsis', text: item.front || '' }));
    cells.push(wrong);
    if (pair) cells.push(pairOf(item));
    return el('li', { cls: 'f-row-nw fb-group-row' + (pair ? ' fb-group-row-pair' : ''), children: cells });
  }

  function actions() {
    var yes = kit.button('예, 모두 맞습니다', null, 'f-btn-primary', 'tick');
    yes.setAttribute('data-ds-group-act', 'yes');
    var no = kit.button('아니요, 틀린 것이 있습니다', null, null, null);
    no.setAttribute('data-ds-group-act', 'no');
    var unsure = kit.button('모르겠음', null, 'f-btn-minimal', null);
    unsure.setAttribute('data-ds-group-act', 'unsure');
    var save = kit.button('표시한 것만 빼고 저장', null, 'f-btn-primary', 'tick');
    save.setAttribute('data-ds-group-act', 'save');
    var back = kit.button('돌아가기', null, 'f-btn-minimal', null);
    back.setAttribute('data-ds-group-act', 'back');
    save.hidden = back.hidden = true;
    return el('div', { cls: 'f-actions fb-ask-row', children: [yes, no, unsure, save, back] });
  }

  /** 묶음 카드 하나 — li[data-ds-group]. */
  function build(card) {
    var group = card.group;
    known[group.id] = group;
    if (!shown[group.id]) shown[group.id] = now();
    var list = el('ul', { cls: 'f-col f-gap4 fb-group-rows' });
    (group.rows || []).forEach(function (item) { list.appendChild(row(item)); });
    var li = el('li', { cls: 'f-card f-card-compact f-col fb-icard fb-group', attrs: { 'data-card-id': group.id, 'data-ds-group': group.id } });
    li.appendChild(el('p', { cls: 'f-strong fb-ask-q', text: group.question || '' }));
    li.appendChild(list);
    li.appendChild(actions());
    li.appendChild(el('p', { cls: 'fb-status', attrs: { role: 'status', 'aria-live': 'polite', 'data-ds-group-status': '1' } }));
    return li;
  }

  /** 표 묶음(PC) — 묶음 카드는 표 위(접은 것은 보류 칸)에 놓고, 표에 남을 카드만 돌려준다. */
  function place(list, later, cards, deferred) {
    var rest = [];
    (cards || []).forEach(function (card) {
      if (!card.group) { rest.push(card); return; }
      var node = build(card);
      if ((deferred || {})[card.id] && later) later.appendChild(node); else list.appendChild(node);
    });
    return rest;
  }

  /** 폰 — 묶음은 폰에서 승인하지 않는다('PC에서 처리할 항목' 칸에 안내 · [PC에서 보기] 안내 단추 · [모르겠음]). */
  function stub(card) {
    var li = el('li', { cls: 'f-card f-card-e1 f-col fb-phone-card', attrs: { 'data-card-id': card.id, 'data-ds-group-phone': card.id } });
    li.appendChild(el('p', { cls: 'f-strong', text: card.group.question || '' }));
    li.appendChild(el('p', { cls: 'f-help', text: '같은 종류의 제안 ' + card.group.count + '건을 한 번에 확인하는 묶음입니다. PC에서 처리해 주세요.' }));
    var pc = kit.button('PC에서 보기', null, 'f-btn-small', null);
    pc.setAttribute('data-ds-group-act', 'pc');
    var unsure = kit.button('모르겠음', null, 'f-btn-small f-btn-minimal', null);
    unsure.setAttribute('data-ds-group-act', 'unsure');
    li.appendChild(el('div', { cls: 'f-actions fb-ask-row', children: [pc, unsure] }));
    li.appendChild(el('p', { cls: 'fb-status', attrs: { role: 'status', 'aria-live': 'polite', 'data-ds-group-status': '1' } }));
    return li;
  }

  function mode(card, wrong) {
    Array.prototype.slice.call(card.querySelectorAll('[data-ds-group-act]')).forEach(function (b) {
      var act = b.getAttribute('data-ds-group-act');
      b.hidden = wrong ? !(act === 'save' || act === 'back') : (act === 'save' || act === 'back');
    });
    Array.prototype.slice.call(card.querySelectorAll('[data-ds-group-wrong]')).forEach(function (b) {
      b.hidden = !wrong;
      b.setAttribute('aria-pressed', 'false');
    });
    setStatus(card, wrong ? '틀린 줄에 「틀림」을 눌러 표시한 뒤 저장해 주세요.' : '');
  }

  function wrongIds(card) {
    return Array.prototype.slice.call(card.querySelectorAll('[data-ds-group-wrong][aria-pressed="true"]'))
      .map(function (b) { return Number(b.getAttribute('data-ds-group-wrong')); });
  }

  function idOf(card) {
    return card.getAttribute('data-ds-group') || card.getAttribute('data-ds-group-phone');
  }

  /** [모르겠음] — 묶음 안 카드마다 서버에 남기고 목록을 다시 읽는다(브라우저에만 남기지 않는다). 하나라도 막히면 거기서 멈추고 알린다. */
  async function unsure(card) {
    var id = idOf(card);
    var group = known[id];
    var c = kit.ctx();
    if (!group || !c || busy[id]) return;
    busy[id] = true;
    var buttons = Array.prototype.slice.call(card.querySelectorAll('button'));
    buttons.forEach(function (b) { b.disabled = true; });
    setStatus(card, '모르겠음으로 남기는 중…');
    for (var i = 0; i < group.ids.length; i += 1) {
      var res = await dom.postJson(c.urls.proposals + '/' + group.ids[i] + '/unsure', {});
      if (!res.ok) {
        busy[id] = false;
        buttons.forEach(function (b) { b.disabled = false; });
        setStatus(card, res.error, 'error');
        return;
      }
    }
    busy[id] = false;
    var inbox = window.FOMS_DS_INBOX;
    if (inbox && inbox.reload) await inbox.reload();
  }

  /** 저장 — 보낸 뒤 목록을 다시 읽고, 결과 글(막힌 줄 수 포함)을 화면 위 알림 줄에 남긴다. */
  async function save(card, wrong) {
    var id = card.getAttribute('data-ds-group');
    var group = known[id];
    var c = kit.ctx();
    if (!group || !c || busy[id]) return;
    busy[id] = true;
    var buttons = Array.prototype.slice.call(card.querySelectorAll('button'));
    buttons.forEach(function (b) { b.disabled = true; });
    setStatus(card, '저장하는 중…');
    var body = { ids: group.ids, wrong: wrong };
    var ms = Math.round(now() - (shown[id] || now()));
    if (ms > 0) body.seen_ms = ms;  // 0 은 '못 잼' — 싣지 않는다
    var res = await dom.postJson(c.urls.proposals + '/group', body);
    busy[id] = false;
    if (!res.ok) {
      buttons.forEach(function (b) { b.disabled = false; });
      setStatus(card, res.error, 'error');
      return;
    }
    var data = res.data || {};
    var failed = (data.failed || []).length;
    var text = (data.message || '저장했습니다.') + (failed ? ' 저장하지 못한 것이 ' + failed + '건 있습니다.' : '');
    var inbox = window.FOMS_DS_INBOX;
    if (inbox && inbox.reload) await inbox.reload();
    dom.setStatus(document.querySelector('[data-ds-inbox-status]'), text, failed ? 'error' : '');
    var first = (data.applied || [])[0];  // 승인한 줄이 있으면 방금 정한 줄에 [묶음 되돌리기]를 놓는다(거절만 한 묶음은 줄마다 되돌린다)
    if (first && data.group && window.FOMS_DS_INBOX_UNDO) window.FOMS_DS_INBOX_UNDO.offer({ id: first.id, group: data.group, title: group.label || '' });
  }

  if (!window.__FOMS_DS_INBOX_GROUP_BOUND) {
    window.__FOMS_DS_INBOX_GROUP_BOUND = true;
    (document.body || document).addEventListener('click', function (event) {
      var target = event.target;
      var button = target && target.closest ? target.closest('[data-ds-group-act], [data-ds-group-wrong]') : null;
      var card = button && button.closest('[data-ds-group], [data-ds-group-phone]');
      if (!card) return;
      var act = button.getAttribute('data-ds-group-act');
      if (!act) { button.setAttribute('aria-pressed', button.getAttribute('aria-pressed') === 'true' ? 'false' : 'true'); return; }
      if (act === 'yes') save(card, []);
      else if (act === 'save') {
        var marked = wrongIds(card);
        if (!marked.length) setStatus(card, '틀린 줄을 하나 이상 눌러 주세요.', 'error');  // 표시 없이 저장하면 전부 승인돼 버린다
        else save(card, marked);
      }
      else if (act === 'pc') setStatus(card, '이 묶음은 PC 화면의 승인 대기에서 확인해 주세요.');
      else if (act === 'no' || act === 'back') mode(card, act === 'no');
      else if (act === 'unsure') unsure(card);
    });
  }

  window.FOMS_DS_INBOX_GROUP = { merge: merge, build: build, place: place, stub: stub };
})();
