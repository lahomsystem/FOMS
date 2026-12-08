/**
 * 새 승인 대기 화면 — 한 장에 질문 하나(설계 글 docs/specs/2026-12-08-brain-inbox-ask-redesign_SPEC.md 일 2).
 * 서버가 카드마다 내려 주는 card.ask 가 있으면 "질문 한 줄 + [예] [아니요] [모르겠음]" 으로 그린다. 없는 카드(③ 사장님 결정 등)는 예전
 * 단추 줄(actions) 그대로. 이 파일은 카드 상자(ds-inbox-card.js) 안의 결정 단추 줄 · 거절 칸 · 되묻기 · 모르겠음을 맡는다.
 *
 * - [예] = 있는 길 그대로: data-ds-act apply(승인) 또는 pick(ask.yes.pick). ② 는 [고치기] 로 글 칸을 열면 [예] 가 '고친 글로 저장'.
 * - [아니요] = 거절 칸(data-ds-reject-box)을 연다. 안에는 까닭 문장 단추 2~3개(누르면 그 문장을 까닭 한 줄로 바로 거절 — 코드 other ·
 *   다시 보기는 pick drop)와 직접 쓰는 한 줄 칸(선택). 고를 곳이 있으면(ask.chain) 먼저 "그러면 「B」와는 맞습니까?" 를 차례로 묻고,
 *   끝까지 아니요일 때만 거절 칸이 열린다. 고를 곳이 하나인 카드의 [예] 는 "「B」에도 해당합니까?" 를 한 번 더 묻는다(예=both · 아니요=this).
 *   되묻기는 화면에서만 넘기고 마지막 한 번만 /pick 으로 보낸다(중간에 나가면 아무것도 안 보낸다).
 * - [모르겠음] = POST …/<번호>/unsure 뒤 그 카드를 '모르겠다고 한 것' 접힌 줄(맨 뒤)로 옮긴다. 서버에 남는다(창을 닫아도).
 * - 폰: ⑥ 연결 카드는 [예] 없이 [아니요] [모르겠음] [PC에서 보기]만.
 * 글은 textContent 만 · 인라인 스타일 없음. FOMS_DS_INBOX_ASK = { block, phone, actions, rejectBox, rejectReady, pickChip, create, ... }.
 */
(function () {
  'use strict';

  var dom = window.FOMS_BRAIN_DOM;
  var review = window.FOMS_BRAIN_REVIEW;
  var kit = window.FOMS_DS_INBOX_KIT;
  if (!dom || !review || !kit) return;
  var el = dom.el;
  var MIN_NOTE = 2;
  var LINK_HEAD = '연결하지 않는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';
  var DROP_HEAD = '연결을 해제하는 이유를 한 줄로 적어 주세요. AI가 다음 학습 때 참고합니다.';
  var ANSWER_CODES = ['knowledge_right', 'outside_right', 'both_right'];  // ③ 질문 카드의 답 까닭 — 거절 칩에는 안 보인다
  var EDIT_YES = '고친 글로 저장';
  var asks = {};  // 제안 번호 → ask (누를 때 다시 찾는다)
  var marked = {};  // 이 화면에서 [모르겠음]을 누른 카드 번호(서버 표시가 돌아오기 전에도 같은 접힌 줄 이름)

  /** 거절 보내기가 켜지는가 — 칩이 있으면 하나 골랐고, 한 줄을 MIN_NOTE 자 넘게(서버와 같은 2자) 적었을 때. */
  function rejectReady(box) {
    var input = box && box.querySelector('[data-ds-reject-note]');
    var chips = box ? Array.prototype.slice.call(box.querySelectorAll('[data-reject-code]')) : [];
    var picked = !chips.length || chips.some(function (chip) { return chip.getAttribute('aria-pressed') === 'true'; });
    return !!input && picked && input.value.trim().length >= MIN_NOTE;
  }

  function syncReject(box) {
    var send = box && box.querySelector('[data-ds-act="reject-send"]');
    if (send) send.disabled = !rejectReady(box);
  }

  /** 까닭 칩 하나 고르기 — 누르면 눌림 표시만(바로 보내지 않는다). */
  function pickChip(chip) {
    var box = chip.closest('[data-ds-reject-box]');
    Array.prototype.slice.call(box.querySelectorAll('[data-reject-code]')).forEach(function (one) {
      one.setAttribute('aria-pressed', one === chip ? 'true' : 'false');
    });
    syncReject(box);
  }

  /** 거절 칸 — ② 같은 내용 카드는 칩 하나 고르기 + 한 줄, 연결 · 다시 보기 카드는 한 줄만(코드 other · 빼기). */
  function rejectBox(c, prop) {
    var link = !!(prop && prop.link);
    var recheck = !!(prop && prop.action === kit.RECHECK);
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-reject-box': '1' } });
    box.hidden = true;
    var id = 'fb-reject-' + (prop ? prop.id : 'x');
    if (link) {
      box.appendChild(el('label', { cls: 'f-h6', text: recheck ? DROP_HEAD : LINK_HEAD, attrs: { 'for': id } }));
    } else {
      box.appendChild(el('span', { cls: 'f-h6', text: '거절 사유를 고르고 한 줄로 적어 주세요.' }));
      var row = el('div', { cls: 'f-row f-gap4 fb-reject-chips', attrs: { role: 'group', 'aria-label': '거절 사유' } });
      review.actionChoices(c.actions, 'reject', 'code').filter(function (choice) {
        return ANSWER_CODES.indexOf(choice.value) < 0;
      }).forEach(function (choice) {
        var chip = kit.button(choice.label, 'reject-code', 'f-btn-small f-btn-outlined');
        chip.setAttribute('data-reject-code', choice.value);
        chip.setAttribute('aria-pressed', 'false');
        row.appendChild(chip);
      });
      box.appendChild(row);
    }
    var input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-reject-note': '1',
                                                       'aria-label': link ? null : '거절 사유 한 줄' } });
    input.addEventListener('input', function () { syncReject(box); });
    var send = kit.button(recheck ? '연결 해제 확정' : '거절 확정', 'reject-send', '');
    send.disabled = true;
    box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, send] }));
    return box;
  }

  /** 질문이 없는 카드(③ 밖 예전 모양)의 결정 단추 줄 — PC 판정(review.actionsFor(prop, false)). */
  function actions(prop, c) {
    var allowed = review.actionsFor(prop, false);
    var bar = el('div', { cls: 'f-actions' });
    if (allowed.apply) bar.appendChild(kit.button(review.actionLabel(c.actions, 'apply'), 'apply', 'f-btn-primary', 'tick'));
    if (allowed.edit) bar.appendChild(kit.button(review.actionLabel(c.actions, 'edit_apply'), 'edit', '', 'edit'));
    if (allowed.reject) bar.appendChild(kit.button(review.actionLabel(c.actions, 'reject'), 'reject', 'f-btn-minimal', 'cross'));
    if (allowed.later) bar.appendChild(kit.button('보류', 'later', 'f-btn-minimal', 'time'));
    var wrap = el('div', { cls: 'f-col', children: [bar] });
    if (allowed.reject) wrap.appendChild(rejectBox(c, prop));
    return wrap;
  }

  function askOf(prop, card) {
    var ask = (card && card.ask) || (prop && prop.ask) || null;
    return ask && ask.question ? ask : null;
  }

  /** 서버가 '모르겠음'으로 표시한 카드(card.unsure 또는 gates.decision.pick). */
  function isUnsure(card) {
    var gates = card && card.main && card.main.gates;
    return !!(card && (marked[card.id] || card.unsure === true || (gates && gates.decision && gates.decision.pick === 'unsure')));
  }

  /** 서버가 모르겠다고 한 카드는 접은 줄로 — deferred(카드 번호 → true)에 넣는다. */
  function syncUnsure(cards, deferred) {
    (cards || []).forEach(function (card) { if (isUnsure(card)) deferred[card.id] = true; });
  }

  function laterTitle(cards, deferred) {
    var held = cards.filter(function (card) { return deferred[card.id]; });
    return (held.length && held.every(isUnsure) ? '모르겠다고 한 것 ' : '보류한 항목 ') + held.length + '건';
  }

  function btn(text, act, cls, icon, attrs) {
    var b = kit.button(text, act, cls, icon);
    Object.keys(attrs || {}).forEach(function (key) { if (attrs[key] !== undefined && attrs[key] !== null) b.setAttribute(key, attrs[key]); });
    return b;
  }

  function pickBtn(text, pick, to, cls) {
    return btn(text, 'pick', cls, 'tick', { 'data-pick': pick, 'data-pick-to': to });
  }

  /** 지금 단계(start · both · c0 c1 …)의 질문 글. */
  function questionText(ask, step) {
    var chain = ask.chain || [];
    if (step === 'both') return '「' + chain[0].label + '」에도 해당합니까?';
    return /^c\d+$/.test(step) ? chain[Number(step.slice(1))].question : ask.question;
  }

  function unsureButton(ask) {
    return ask.unsure === false ? null : btn('모르겠음', 'ask-unsure', 'f-btn-minimal', 'time');
  }

  /** 단추 줄 안 — 단계마다 다시 채운다. 마지막 단추만 서버로 보낸다(pick · apply · reject 칸). */
  function fillRow(row, prop, ask, step) {
    var allowed = review.actionsFor(prop, false);
    var recheck = prop.action === kit.RECHECK;
    var chain = ask.chain || [];
    var yes = ask.yes || {};
    var at = /^c\d+$/.test(step) ? Number(step.slice(1)) : -1;
    var keys = { primary: 'f-btn-primary', plain: 'f-btn-outlined' };
    dom.clear(row);
    if (step === 'both') {
      row.appendChild(pickBtn('예', 'both', chain[0].key, keys.primary));
      row.appendChild(pickBtn('아니요', 'this', null, keys.plain));
    } else if (at >= 0) {
      row.appendChild(pickBtn('예', 'other', chain[at].key, keys.primary));
      row.appendChild(at + 1 < chain.length ? btn('아니요', 'ask-step', keys.plain, 'cross', { 'data-step': 'c' + (at + 1) })
        : btn('아니요', 'reject', keys.plain, 'cross'));
    } else {
      if (recheck || allowed.apply) {
        if (yes.act === 'pick' && chain.length === 1) row.appendChild(btn('예', 'ask-step', keys.primary, 'tick', { 'data-step': 'both' }));
        else if (yes.act === 'pick') row.appendChild(pickBtn(yes.label || '예', yes.pick || 'this', null, keys.primary));
        else row.appendChild(btn(yes.label || '예', 'apply', keys.primary, 'tick', { 'data-ds-ask-yes': '1' }));
      }
      if (allowed.reject || recheck) {
        row.appendChild(chain.length ? btn('아니요', 'ask-step', keys.plain, 'cross', { 'data-step': 'c0' }) : btn('아니요', 'reject', keys.plain, 'cross'));
      }
    }
    var unsure = unsureButton(ask);
    if (unsure) row.appendChild(unsure);
  }

  /** 까닭 문장 단추 + 직접 쓰는 한 줄(선택) — 열고 닫기는 예전 거절 칸과 같은 data-ds-reject-box. */
  function noBox(prop, ask) {
    var box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-reject-box': '1' } });  // 열고 닫기 · 보내기는 예전 거절 칸 길
    box.hidden = true;
    var reasons = ((ask.no && ask.no.reasons) || []).slice(0, 3);
    box.appendChild(el('span', { cls: 'f-h6', text: reasons.length ? '아니라면 이유를 하나 눌러 주세요.' : '아니라면 이유를 한 줄로 적어 주세요.' }));
    if (reasons.length) {
      box.appendChild(el('div', { cls: 'f-col f-gap4 fb-ask-reasons', children: reasons.map(function (text) {
        return btn(text, 'ask-reason', 'f-btn-outlined', null, { 'data-reason': text });
      }) }));
    }
    var id = 'fb-reject-' + prop.id;
    var input = el('input', { cls: 'f-input', attrs: { id: id, type: 'text', maxlength: 80, 'data-ds-reject-note': '1',
                                                       'aria-label': '직접 쓰기(선택)', placeholder: '직접 쓰려면 한 줄로 적어 주세요(선택)' } });
    var send = kit.button('이 글로 거절', 'reject-send', '');
    send.disabled = true;
    input.addEventListener('input', function () { send.disabled = !rejectReady(box); });
    box.appendChild(el('div', { cls: 'fb-reject-line', children: [input, send] }));
    return box;
  }

  /** 질문 한 줄(단계가 바뀌면 글만 바뀐다). */
  function question(prop, ask) {
    asks[prop.id] = ask;
    return el('p', { cls: 'f-h6 fb-ask-q', text: ask.question, attrs: { 'data-ds-ask-q': '1' } });
  }

  /** ② 글 고치기 — [고치기] 단추 + 처음엔 숨긴 입력 칸(data-ds-edit — 있는 '수정 후 승인' 길이 읽는다). 이 글 고치기 링크(연결 카드). */
  function editPart(prop, ask) {
    var edit = ask.edit || null;
    if (!edit) return null;
    if (edit.where === 'item') {
      var href = String(edit.href || '');
      return href.charAt(0) === '/' ? el('a', { cls: 'f-btn f-btn-minimal', text: '이 글 고치기', attrs: { href: href, 'data-ds-ask-edit-link': '1' } }) : null;
    }
    var row = review.editRows(prop).filter(function (one) { return one.field === 'text'; })[0];
    if (!row || !review.actionsFor(prop, false).edit) return null;
    var input = el('textarea', { cls: 'f-input', attrs: { 'data-ds-edit': 'text', rows: 4, 'aria-label': '고친 글' } });
    input.value = row.after === null || row.after === undefined ? '' : String(row.after);
    input.setAttribute('data-ds-orig', input.value);
    input.hidden = true;
    return el('div', { cls: 'f-col f-gap4', children: [btn('고치기', 'ask-edit', 'f-btn-small f-btn-minimal', 'edit', { 'aria-expanded': 'false' }), input] });
  }

  /** 결정 줄 — 단추 줄 · 거절 칸 · (고치기). ask 가 있는 PC 카드 몫. */
  function block(prop, card, c) {
    var ask = askOf(prop, card);
    asks[prop.id] = ask;
    var wrap = el('div', { cls: 'f-col fb-ask', attrs: { 'data-ds-ask': '1' } });
    var edit = editPart(prop, ask);
    if (edit) wrap.appendChild(edit);
    var row = el('div', { cls: 'f-actions fb-ask-row', attrs: { 'data-ds-ask-row': '1' } });
    fillRow(row, prop, ask, 'start');
    wrap.appendChild(row);
    wrap.appendChild(noBox(prop, ask));
    return wrap;
  }

  /** 폰 ⑥ 연결 카드 — 질문 + [아니요] [모르겠음] [PC에서 보기](다시 보기 카드는 아니요도 없다 — PC 에서만 정한다). */
  function phone(prop, card, c) {
    var ask = askOf(prop, card);
    var wrap = el('div', { cls: 'f-col fb-ask', attrs: { 'data-ds-ask': '1' } });
    wrap.appendChild(question(prop, ask));
    var row = el('div', { cls: 'f-actions fb-ask-row', attrs: { 'data-ds-ask-row': '1' } });
    if (prop.action !== kit.RECHECK && review.actionsFor(prop, false).reject) row.appendChild(btn('아니요', 'reject', 'f-btn-outlined', 'cross'));
    var unsure = unsureButton(ask);
    if (unsure) row.appendChild(unsure);
    row.appendChild(btn('PC에서 보기', 'ask-pc', 'f-btn-minimal', 'time'));
    wrap.appendChild(row);
    if (prop.action !== kit.RECHECK) wrap.appendChild(noBox(prop, ask));
    return wrap;
  }

  /** 누름 — deps: { urls, defer(cardId), reload() }, api: { sendReject(box, prop, button), propStatus(box, text, kind) }. 받았으면 true. */
  function create(deps, api) {
    async function unsure(box, prop) {
      var res = await dom.postJson(deps.urls.proposals + '/' + prop.id + '/unsure', {});
      if (!res.ok) { api.propStatus(box, res.error, 'error'); return; }
      var card = box.closest('[data-card-id]');
      if (card) { marked[card.getAttribute('data-card-id')] = true; deps.defer(card.getAttribute('data-card-id')); }
      await deps.reload();
    }

    function toggleEdit(box, button) {
      var input = box.querySelector('[data-ds-edit="text"]');
      var yes = box.querySelector('[data-ds-ask-yes]');
      if (!input) return;
      input.hidden = !input.hidden;
      var open = !input.hidden;
      if (!open) input.value = input.getAttribute('data-ds-orig') || '';
      button.setAttribute('aria-expanded', open ? 'true' : 'false');
      if (yes) {
        if (!yes.hasAttribute('data-ds-label')) yes.setAttribute('data-ds-label', yes.textContent);
        var tail = yes.childNodes[yes.childNodes.length - 1];
        if (tail && tail.nodeType === 3) tail.data = open ? EDIT_YES : yes.getAttribute('data-ds-label');
      }
      if (open) input.focus();
    }

    return { onAct: function (act, button, box, prop) {
      if (act === 'ask-step') {
        var step = button.getAttribute('data-step');
        var ask = asks[prop.id];
        var q = box.querySelector('[data-ds-ask-q]');
        var row = box.querySelector('[data-ds-ask-row]');
        if (ask && q && row) { q.textContent = questionText(ask, step); fillRow(row, prop, ask, step); }
      } else if (act === 'ask-reason') {
        var rbox = button.closest('[data-ds-reject-box]');
        rbox.querySelector('[data-ds-reject-note]').value = button.getAttribute('data-reason');
        api.sendReject(box, prop, button);
      } else if (act === 'ask-unsure' || act === 'ask-pc') {
        if (act === 'ask-pc') { var holder = box.closest('[data-card-id]'); if (holder) deps.defer(holder.getAttribute('data-card-id')); }
        else unsure(box, prop);
      } else if (act === 'ask-edit') {
        toggleEdit(box, button);
      } else {
        return false;
      }
      return true;
    } };
  }

  window.FOMS_DS_INBOX_ASK = { askOf: askOf, isUnsure: isUnsure, syncUnsure: syncUnsure, laterTitle: laterTitle, question: question,
                               block: block, phone: phone, create: create, actions: actions, rejectBox: rejectBox,
                               rejectReady: rejectReady, pickChip: pickChip };
})();
