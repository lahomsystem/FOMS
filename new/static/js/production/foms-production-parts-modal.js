/* 생산 파트 도면 카드 — 확인 창 글 · 창 그리기(설계서 §15.6 '확인 창' 표 9줄 + 2026-11-23 §8-1 · §9 창 글). 쓰기 없음.
 * 취소 창 미리 안내(cancelLine — GET cancel-preview, 11-27) · "창에 보인 대로만 된다"(seenCancel · staleCancel)는 foms-production-parts-cancel.js 가
 *   이 창 위에 붙인다(turn · runBtn · setText 를 내준다). 이 파일에는 요청이 없다.
 * 쓰기(요청 · 응답 처리)는 foms-production-parts.js 의 send() 하나 — 이 파일은 글을 짓고 창(#foms-part-confirm-modal)을 그린다.
 * 2026-11-25 multi-holder §8-2: [작업 시작] · [시작 취소] · '작업 중' · '완료'로 낱말을 바꿨다. 여러 명이 같이 작업하는 창 글([같이 작업] ·
 *   [담당 바꾸기] 사람 고르기 · 반장 고르기 [{이름} 시작 취소] · 남은 사람이 있는 [완료])은 foms-production-parts-crew.js 가 먼저 짓는다(plan).
 *   이름 줄("이시영 · 김재단 외 1")은 서버가 준 글(카드 data-pp-crew · 응답 mark.crew)만 쓴다. 그 밖 창 글:
 *   시작 취소 · 담당 바꾸기(시작한 때 한 줄) · 관리자 고르기 · 첫 카드 한 줄(제작 시작) ·
 *   진 경합 · 거절(창 안 빨간 글 + 계획 줄을 서버 모습으로 + [닫기] 하나, .pp-modal.is-lost) · "제작 완료할까요?"(검수 마지막 장).
 * 창이 열린 동안: 판(창의 형제)은 inert, Tab 은 창 안에서만 돈다, 닫으면 연 단추로(다시 그려졌으면 같은 카드의 같은 단추로) 초점.
 * 이어 뜨는 창(제작 완료할까요?)은 내용이 바뀐 뒤 0.8초 동안 실행 단추가 aria-disabled(장갑 손 두 번 누름 막기, §4-4). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var modal = root && root.querySelector('[data-pp-modal]');
  var board = window.FomsPartsBoard;
  if (!root || !board || !modal) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.modal === root) { return; }
  bound.modal = root;

  var cfg = board.cfg || {};
  var LABEL = cfg.label || '';
  var NAME = cfg.me || '';
  var LOCK_MS = 800;
  var BASIC = cfg.basic || {}; // 재단 '기본' · 조립 '조립 없음' 글 한 벌(서버 part_constants.basic_view — 창 글이 여기서 읽는다)
  var LEAD = cfg.mode === 'admin' || cfg.mode === 'sub'; // 반장 · 관리자(ownerNote 와 같은 판정 — 서버도 check 는 이 둘만, part_marks.py)
  var claim = window.FomsPartsClaim || {};
  function q(sel) { return modal.querySelector(sel); }
  function attr(card, name) { return card.getAttribute(name) || ''; }
  function josa(name) { return claim.josa ? claim.josa(name, '가', '이') : name; }
  function crewOf(card) { var c = window.FomsPartsCrew; return (c && card && c.of(card)) || {}; }
  function who(card) { return crewOf(card).who || attr(card, 'data-picked-name'); }
  // 문장 속 이름 + 이/가 — 같이 작업하는 줄은 서버가 준 완성 조각("이시영 · 김재단 외 2명이"), 사람 없는 옛 줄만 한 이름에 토씨
  function subj(card) { var name = attr(card, 'data-picked-name'); return crewOf(card).who_subj || (name ? josa(name) : ''); }
  function toward(name) {
    var code = name.charCodeAt(name.length - 1) - 0xAC00;
    var fin = code >= 0 && code < 11172 ? code % 28 : -1;
    return name + (fin === 0 || fin === 8 ? '로' : '으로');
  }

  // ── 누름 문구(설계서 §15.6 확인 창 표 9줄 + multi-holder §8-2 1 · 2 · 32 · 33) — 여러 명 창은 crew.plan 이 먼저 ──
  function plan(action, card) {
    var crew = window.FomsPartsCrew;
    var many = crew && card ? crew.plan(action, card) : null;
    if (many) { return many; }
    if (action === 'take') { // 카드 단추 [재단 시작]과 같은 낱말(11-27) · direct = 반장 · 관리자 미정 칸이면 창 안 "이미 끝난 작업이면 바로 완료"(11-28 흐름 §3-7)
      return { title: LABEL + ' 시작할까요?', line: '미정 → 작업 중 · ' + NAME, run: LABEL + ' 시작', tone: 'need', direct: LEAD && !!card && attr(card, 'data-state') === 'none' };
    }
    if (action === 'basic') { return { title: BASIC.ask, line: '미정 → ' + BASIC.word + ' · ' + NAME, run: BASIC.word, tone: 'basic' }; } // "기본으로 처리할까요?" · "조립할 것이 없는 도면인가요?"
    if (action === 'done' || action === 'check') { // check = 반장 · 관리자 칸의 [재단 완료](대신 완료 — 남은 사람 몫 모두 · 미정 도면은 바로 완료 11-27)
      var from = card && attr(card, 'data-state') === 'none' ? '미정 ' : '작업 중 '; // 미정 = [<파트> 시작] 창처럼 네 파트 모두 "미정"(사장님 11-27)
      return { title: LABEL + ' 완료할까요?', line: from + '→ ' + LABEL + ' 완료 · ' + NAME, run: LABEL + ' 완료', tone: 'done' };
    }
    if (action === 'release' || action === 'takeover' || action === 'held') { return newPlan(action, card); }
    if (card && attr(card, 'data-state') === 'basic') { return { title: BASIC.undo_ask, line: BASIC.word + ' → 미정', run: BASIC.undo, tone: 'unbasic' }; }
    return { title: LABEL + ' 완료를 취소할까요?', line: LABEL + ' 완료 → 작업 중 · ' + NAME, run: LABEL + ' 완료 취소', tone: 'need' };
  }
  function bulkPlan(cards) {
    return { title: cards.length + '장을 ' + BASIC.toward + ' 할까요?', line: '미정 → ' + BASIC.word + ' · ' + NAME, run: cards.length + '장 ' + BASIC.toward, tone: 'basic' };
  }
  // ── 새 누름 문구(§9 — 미정 · 작업 중 · 시작 취소 · 담당 바꾸기, multi-holder §8-2 4 · 5 · 12 · 13) ──
  function heldSince(card, subject, iso) {
    var holder = subject || (card ? subj(card) : '');
    var at = claim.sinceAt ? claim.sinceAt(iso || (card ? attr(card, 'data-picked-at') : '')) : '';
    return holder ? holder + ' ' + (at ? at + '부터 ' : '') + '작업 중인 도면이에요.' : '';
  }
  function heldTitle(card, names) { // 반장 고르기 창 제목 한 줄 "박엣지 08:10부터 작업 중"(사장님 2026-11-26 — 같은 말 세 번이던 것)
    var at = claim.sinceAt ? claim.sinceAt(card ? attr(card, 'data-picked-at') : '') : '';
    return names + ' ' + (at ? at + '부터 ' : '') + '작업 중';
  }
  function newPlan(action, card) {
    var holder = who(card) || '다른 사람';
    var mine = attr(card, 'data-picked-me') === '1';
    if (action === 'release') {
      var back = crewOf(card).basic ? BASIC.word + ' · ' + crewOf(card).basic : '미정'; // 기본도 같이 있던 장은 기본으로 돌아간다
      return mine ? { title: LABEL + ' 시작을 취소할까요?', line: '담당 ' + NAME + ' → ' + back, run: LABEL + ' 시작 취소', tone: 'release' }
        : { title: holder + ' ' + LABEL + ' 시작을 취소할까요?', line: '담당 ' + holder + ' → ' + back, run: LABEL + ' 시작 취소', tone: 'release', note: heldSince(card) };
    }
    if (action === 'takeover') {
      return { title: '담당을 ' + holder + '에서 ' + toward(NAME) + ' 바꿀까요?', line: '담당 ' + holder + ' → 담당 ' + NAME,
        run: '담당 바꾸기', tone: 'taken',
        note: heldSince(card) + (attr(card, 'data-picked-name') ? ' 바꾸기 전에 ' + holder + '에게 말해 주세요.' : '') };
    }
    return { title: heldTitle(card, holder), line: '', run: '', tone: 'taken',
      choices: [['release', '시작 취소', 'release'], ['give', '담당 바꾸기 ›', 'taken', null, true], ['done', '대신 완료', 'done']] }; // 되돌리는 쪽 왼쪽 · 끝내는 쪽 오른쪽(C59) · [담당 바꾸기 ›] = "누구에게 줄까요?"(11-28)
  }
  // 관리자 · 대신(파트 없는 생산팀, 2026-11-23 §4-12)이 남이 작업 중이거나 완료한 장을 누를 때 한 줄 더(D55, §8-2 14 · 34)
  function ownerNote(card) {
    if ((cfg.mode !== 'admin' && cfg.mode !== 'sub') || !card) { return ''; }
    var st = attr(card, 'data-state');
    var picked = subj(card);
    var name = attr(card, 'data-done-name');
    var done = (st === 'done' && crewOf(card).done_subj) || (name ? josa(name) : '');
    if (st === 'need' && picked && attr(card, 'data-picked-me') !== '1') { return picked + ' 작업 중인 도면이에요'; }
    if ((st === 'done' || st === 'basic') && done && attr(card, 'data-done-me') !== '1') {
      return done + (st === 'basic' ? ' ' + BASIC.toward + ' 한 도면이에요' : ' 완료한 도면이에요');
    }
    return '';
  }
  function firstLine(action, cards) {
    var first = cards.some(function (c) { return attr(c, 'data-pp-first') === '1'; });
    return first && ['take', 'basic', 'bulk', 'check'].indexOf(action) >= 0 ? '이 주문 첫 도면이라 제작 시작도 같이 돼요.' : ''; // check = 반장 미정 바로 완료(11-27)
  }

  // ── 확인 창 목록 줄(카드 그림 · 이름 · 도면 n/m · 품목 · 바뀔 상태 한 줄 — 2026-11-28 parts.js 에서 옮김, 동작 그대로) ──
  function el(tag, cls, text) { var n = document.createElement(tag); n.className = cls || ''; n.textContent = text || ''; return n; }
  function raw(n) { var L = window.FomsProdLang; return L && L.raw ? L.raw(n) : n; } // 영어: 사람 글 칸 표지(글 조각 바꾸기가 건너뛴다) · 한글은 그대로
  function listItem(card, line, tone) {
    var li = el('li', 'foms-prod-change-modal__item pp-mitem');
    var pic = el('div', 'pp-mimg');
    var img = card.querySelector('.pp-thumb');
    pic.appendChild(img && !img.hidden ? Object.assign(img.cloneNode(false), { loading: 'eager', decoding: 'sync' }) : img ? el('span', 'pp-broken', '그림을 못 불러왔어요') : el('b', '', (card.querySelector('.pp-file b, .pp-none') || {}).textContent || '파일'));
    var body = el('div', 'foms-prod-change-modal__item-body');
    var head = el('div', 'foms-prod-change-modal__item-head');
    var who = raw(el('span', 'foms-prod-change-modal__item-customer', ((card.querySelector('.fph-dr__nm b') || {}).textContent || '') + ' '));
    who.appendChild(el('small', '', '#' + attr(card, 'data-order-id')));
    head.appendChild(who);
    head.appendChild(el('span', 'foms-prod-change-modal__item-id', (card.querySelector('.pp-no') || {}).textContent || '도면 ' + attr(card, 'data-no') + '/' + attr(card, 'data-of'))); // '도면 없음' 카드도 카드 글 그대로
    body.appendChild(head);
    body.appendChild(raw(el('span', 'foms-prod-change-modal__alert-detail', (card.querySelector('.pp-item') || {}).textContent || '')));
    var alert = el('div', 'foms-prod-change-modal__alert pp-al--' + tone);
    alert.appendChild(el('span', 'foms-prod-change-modal__alert-label', line));
    body.appendChild(alert); alert.hidden = !line; // 줄 글이 없으면(반장 고르기 창) 빈 띠를 안 남긴다
    li.appendChild(pic);
    li.appendChild(body);
    return li;
  }

  // ── 창 그리기 ──
  var opened = null; // {opener, key, act, siblings}
  var turn = 0; // 창 글이 바뀌거나 닫힐 때마다 +1 — 취소 창 미리 안내(parts-cancel.js)가 늦은 답을 버릴 때 본다
  function setText(sel, text) { var n = q(sel); n.textContent = text || ''; n.hidden = !text; }
  // 아래 단추 줄의 실행 단추 — 고르기 칸의 단추(관리자 고르기도 data-pp-modal-run)를 잘못 집지 않게 아래 줄에서만 찾는다
  function runBtn() { return q('.foms-prod-change-modal__foot [data-pp-modal-run]'); }
  // 바로 완료(2026-11-28 흐름 §3-7, 답 8 · 14) — 반장 · 관리자 [<파트> 시작] 창 실행 단추 아래 작은 글(home_parts_overlays.html, 파트 계정 창엔 없음).
  var direct = q('[data-pp-direct]');
  var finish = q('[data-pp-finish]'); // 검수 마지막 장 [제작 완료도 같이](UI 평가 D14) — 창 글이 바뀌면 닫고, 그 창에서만 parts-finish.js 가 연다
  function setDirect(on) { if (direct) { direct.hidden = !on; } if (finish) { finish.hidden = true; } }
  if (direct) { direct.addEventListener('click', function () { // 숨은 [<파트> 완료] 고르기(check)를 대신 눌러 parts.js 같은 실행 길로 한 번 — 둘째 창 없음 · 알림 "재단 완료했어요" · 검수 마지막 장은 complete 그대로
    var go = Object.assign(el('button', 'pp-mproxy', LABEL + ' 완료'), { type: 'button', hidden: true });
    if (!direct.disabled) { go.setAttribute('data-pp-choice', 'check'); go.setAttribute('data-pp-modal-run', ''); direct.parentNode.appendChild(go); go.click(); direct.parentNode.removeChild(go); }
  }); }
  // 고르기 — 관리자 고르기([action, 글, 색, 고른 사람 id, 다음 창]) 또는 [담당 바꾸기] 사람 고르기(people — 누르면 고름만, 실행은 아래 단추)
  function renderChoices(choices, people) {
    var box = q('[data-pp-modal-choices]');
    var list = people || choices || [];
    box.textContent = '';
    box.className = 'pp-mchoices' + (people ? ' pp-mchoices--who' : list.length === 4 ? ' pp-mchoices--two' : ''); // 넷 = 2 × 2
    box.setAttribute('aria-label', people ? '누구와 바꿀지' : '고르기');
    list.forEach(function (c) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'foms-prod-change-modal__btn pp-mbtn ' + (people ? 'pp-mwho' : 'pp-mgo pp-mgo--' + c[2]);
      if (people) { b.setAttribute('data-pp-who', String(c.uid)); b.setAttribute('data-pp-line', c.line); b.setAttribute('aria-pressed', 'false'); }
      else { b.setAttribute(c[4] ? 'data-pp-next' : 'data-pp-modal-run', ''); b.setAttribute('data-pp-choice', c[0]); }
      if (!people && c[3] != null) { b.setAttribute('data-pp-target', String(c[3])); }
      b.textContent = people ? c.text : c[1];
      box.appendChild(b);
    });
    box.hidden = !list.length;
  }
  // [담당 바꾸기] 사람 고르기 — 고른 칸만 켜고 계획 줄을 "담당 이시영 · 김재단 → 담당 이시영 · 박재단"으로, 실행 단추를 연다
  function pick(btn) {
    [].slice.call(modal.querySelectorAll('[data-pp-who]')).forEach(function (b) {
      b.classList.toggle('is-on', b === btn);
      b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
    });
    var label = modal.querySelector('.foms-prod-change-modal__alert-label');
    if (label) { label.textContent = btn.getAttribute('data-pp-line') || ''; label.parentNode.hidden = !label.textContent; }
    runBtn().removeAttribute('aria-disabled');
  }
  function fill(p, items, body) {
    turn += 1;
    modal.classList.remove('is-lost');
    q('[data-pp-modal-title]').textContent = p.title;
    q('[data-pp-modal-count]').textContent = items.length ? items.length + '장' : '';
    setText('[data-pp-modal-note]', p.note);
    setText('[data-pp-modal-body]', body);
    q('[data-pp-modal-err]').hidden = true;
    var list = q('[data-pp-modal-list]');
    list.textContent = '';
    items.forEach(function (li) { list.appendChild(li); });
    list.hidden = !items.length; // 제작 완료 물음처럼 목록이 없으면 빈 줄을 안 남긴다
    var run = runBtn();
    run.className = 'foms-prod-change-modal__btn pp-mbtn pp-mgo pp-mgo--' + p.tone;
    run.textContent = p.run || '';
    run.hidden = !p.run;
    if (p.locked) { run.setAttribute('aria-disabled', 'true'); } else { run.removeAttribute('aria-disabled'); }
    q('[data-pp-modal-close]').textContent = p.closeText || '닫기'; // 확인 창도 [닫기](사장님 2026-11-26 — '취소'가 둘이던 것)
    setDirect(!!p.direct);
    renderChoices(p.choices, p.who);
    modal.classList.toggle('is-many', items.length > 1);
  }
  function setInert(on) {
    if (on) {
      opened.siblings = [].slice.call(modal.parentNode.children).filter(function (n) { return n !== modal && !n.inert; });
      opened.siblings.forEach(function (n) { n.inert = true; });
    } else if (opened && opened.siblings) {
      opened.siblings.forEach(function (n) { n.inert = false; });
    }
  }
  function open(p, items, opener, card) {
    if (!opened) {
      opened = { opener: opener, key: card ? [attr(card, 'data-order-id'), attr(card, 'data-key')] : null,
        act: opener && opener.getAttribute('data-pp-act') };
      setInert(true);
    }
    fill(p, items, p.body);
    modal.hidden = false;
    modal.classList.add('is-open');
    q('[data-pp-modal-close]').focus();
  }
  // 보이는 칸인지 — 문서에 있어도 숨었으면(카드가 칸 단추로 숨음 · hidden · 보이는 크기 0) 초점을 주지 않는다
  function shown(n) { return !!n && document.contains(n) && n.offsetParent !== null && !n.closest('[hidden]'); }
  function refocus() {
    var o = opened;
    if (!o) { return; }
    var cards = window.FomsPartsCards;
    var card = o.key && cards ? cards.find(o.key[0], o.key[1])[0] : null;
    var pick = [o.opener, card && card.querySelector('[data-pp-act="' + o.act + '"]'), card && card.querySelector('[data-pp-actbox] button'),
      card && card.querySelector('.pp-sheetlink'), root.querySelector('.fph-parts:not([hidden]) [data-pp-view].is-on')];
    var next = pick.filter(shown)[0]; // 다 숨었으면 늘 보이는 판 머리 거르개(고른 칸)
    if (next && typeof next.focus === 'function') { next.focus(); }
  }
  function close() {
    turn += 1;
    modal.classList.remove('is-open', 'is-lost');
    modal.hidden = true;
    setInert(false);
    refocus();
    opened = null;
  }
  function busy(on, runText) {
    var run = runBtn();
    run.disabled = on;
    q('[data-pp-modal-close]').disabled = on;
    [].slice.call(modal.querySelectorAll('[data-pp-choice], [data-pp-direct], [data-pp-finish]')).forEach(function (b) { b.disabled = on; });
    run.textContent = on ? '저장하는 중…' : runText;
  }
  function error(text) { var err = q('[data-pp-modal-err]'); err.textContent = text; err.hidden = false; }
  // 진 경합 · 거절: 빨간 글(서버 글) + 계획 줄을 서버 모습으로("지금: 박엣지 작업 중") + [닫기] 하나
  function lost(text, nowLine) {
    modal.classList.add('is-lost');
    error(text);
    var alertBox = modal.querySelector('.foms-prod-change-modal__alert');
    if (alertBox && nowLine) {
      alertBox.className = 'foms-prod-change-modal__alert pp-al--now';
      alertBox.textContent = '';
      var label = document.createElement('span');
      label.className = 'foms-prod-change-modal__alert-label';
      label.textContent = nowLine;
      alertBox.appendChild(label);
    }
    runBtn().hidden = true;
    setDirect(false);
    renderChoices(null);
    setText('[data-pp-modal-body]', '');
    q('[data-pp-modal-close]').textContent = '닫기';
    q('[data-pp-modal-close]').focus();
  }
  function nowLine(mark) {
    if (!mark) { return ''; }
    var cr = mark.crew || {};
    if (mark.state === 'need') { return '지금: ' + (cr.who || mark.picked_by_name || '다른 사람') + ' 작업 중'; }
    var done = cr.done || mark.done_by_name;
    if (mark.state === 'done') { return '지금: ' + LABEL + ' 완료' + (done ? ' · ' + done : ''); }
    if (mark.state === 'basic') { return '지금: ' + BASIC.word + (mark.done_by_name ? ' · ' + mark.done_by_name : ''); }
    return '지금: 담당 미정';
  }
  // 검수 마지막 장 완료 뒤 같은 창이 이어서 묻는다(§4-4) — 실행 단추 0.8초 잠금, 초점은 [나중에].
  // 섞인 주문(2공장)은 sheets 자리에 서버가 준 factory_ready({label, message}) — "2공장 제작 완료할까요?" · [2공장 제작 완료]
  function complete(card, sheets, pending) {
    var who = ((card.querySelector('.fph-dr__nm b') || {}).textContent || '') + ' #' + attr(card, 'data-order-id');
    var fac = sheets && typeof sheets === 'object' ? sheets : null;
    fill({ title: (fac ? fac.label + ' ' : '') + '제작 완료할까요?', run: pending.run, tone: 'done', closeText: '나중에' }, [],
      who + ' · ' + (fac ? fac.message : (attr(card, 'data-order-card') === '1' ? '' : '도면 ' + sheets + '장이 ') + '모두 완료됐어요. 제작 완료하면 시공 대기로 넘어가요.')); // '도면 없음' 카드는 장수 없이(11-28)
    var run = runBtn();
    run.setAttribute('aria-disabled', 'true');
    pending.locked = true;
    window.setTimeout(function () { pending.locked = false; run.removeAttribute('aria-disabled'); }, LOCK_MS);
    q('[data-pp-modal-close]').focus();
  }
  // Tab 은 창 안에서만(초점 가두기)
  modal.addEventListener('keydown', function (e) {
    if (e.key !== 'Tab' || modal.hidden) { return; }
    var list = [].slice.call(modal.querySelectorAll('button, a[href]')).filter(function (n) { return !n.hidden && !n.disabled && n.offsetParent !== null; });
    if (!list.length) { return; }
    var first = list[0];
    var last = list[list.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  window.FomsPartsModal = { plan: plan, bulkPlan: bulkPlan, ownerNote: ownerNote, firstLine: firstLine, listItem: listItem, open: open, close: close,
    busy: busy, error: error, lost: lost, nowLine: nowLine, complete: complete, pick: pick, heldSince: heldSince, heldTitle: heldTitle, toward: toward,
    turn: function () { return turn; }, runBtn: runBtn, setText: setText }; // 뒤 셋 = parts-cancel.js 가 쓴다(cancelLine · seenCancel · staleCancel 을 여기에 붙인다)
})();
