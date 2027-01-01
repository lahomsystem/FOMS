/* 생산 도면 크게 보기 — 사람마다 펜 기록 이름 단추 · [도면팀에 수정 요청] · 수정 요청 창의 내 펜 기록 줄(설계서 2026-12-19 태블릿 펜 §6-3 · §6-4,
 * 시안 tablet-pen-final-multi-3 · 4 · 5). 스위치(FOMS_PRODUCTION_PEN_RECORD) 켬일 때만 싣는다(home_scripts.html).
 * 카드의 data-notes(그 장 기록 목록 — 늦게 저장한 순, {id, owner_id, version, by, at, view_url})로 머리 줄 [원본 · 이름…]을 그린다.
 * 보기 JS(foms-production-parts-viewer.js)는 고르기 · 그림 주소 · 다시 그리기를 window.FomsPenOwners 에 묻는다(없으면 옛 [생산 기록 | 원본]).
 * 바뀌기 전 도면에 쓴 기록(카드 data-notes-old — 같은 꼴)은 그 옆 [이전 이름] 단추 — 합친 그림만 보여 주고, 쓴 사람 칸이 "바뀌기 전 도면 · 이름 시각"(2026-12-31).
 * 고름(state.show) = 'orig' · 기록 주인 번호(owner_id 글) · 'old:기록 번호'. 처음 고름: '생산 기록 먼저 보기' 켠 사람은 내 기록, 없으면 가장 늦은 기록 · 끈 사람은 원본.
 * [내 기록 쓰기]/[내 기록 고치기]는 내 기록이 있는지로 글만 바꾼다(여는 길은 보기 JS 그대로). [도면팀에 수정 요청]은 내 기록을 골랐고
 * 그 장 카드에 수정 요청 표(data-pp-req)가 숨지 않았을 때만 — 누르면 수정 요청 창(foms-production-drawing-request.js)을 열고, 창에 내 펜 기록 줄을 보인다.
 * 보낼 때 몸에 pen_note: {note_id} 를 더한다(drawing-request.js body() 가 penNote 를 부른다). 아래 줄 [도면 수정 요청]으로 열면 펜 기록 줄은 늘 숨긴다.
 * 셸 조각 교체로 다시 실행된다: 전역은 한 번만 두고, 화면(root)마다 한 번 묶는다(window.__FOMS_PROD_PARTS_BOUND.owners). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.owners === root) { return; }
  bound.owners = root;

  var TEXT = { write: '내 기록 쓰기', edit: '내 기록 고치기', orig: '원본', tag: '생산 기록', attached: '펜 기록 붙음',
    old: '이전', oldAt: '바뀌기 전 도면', oldHint: '도면이 바뀌었어요 · 앞 기록은 [이전] 단추로 보세요' };
  var KEYS = ['data-note-id', 'data-note-v', 'data-note-by', 'data-note-at', 'data-note-url'];

  var FILE = '/api/files/view/';

  function toArr(list) { return [].slice.call(list || []); }
  function attr(el, name) { return (el && el.getAttribute(name)) || ''; }
  function safeJsonParse(value, fallback) {
    try { var text = String(value || '').trim(); return text ? JSON.parse(text) : fallback; } catch (e) { return fallback; }
  }
  function me() { var b = window.FomsPartsBoard; return String(((b && b.cfg) || {}).me_id); }
  function listOf(card, name) { var list = safeJsonParse(attr(card, name), []); return Array.isArray(list) ? list : []; }
  function notes(card) { return listOf(card, 'data-notes'); }
  function seen(card) { return notes(card).filter(function (n) { return n && n.view_url; }); } // 합친 그림이 첨부에서 지워진 기록은 이름 단추 없음
  function owner(list, show) { return list.filter(function (n) { return String(n.owner_id) === String(show); })[0] || null; }
  function oldSeen(card) { return listOf(card, 'data-notes-old').filter(function (n) { return n && n.view_url; }); }
  function oldKey(n) { return 'old:' + n.id; }
  function oldOf(list, show) { return list.filter(function (n) { return oldKey(n) === show; })[0] || null; }
  function sign(n) { return ((n.by || '') + ' ' + (n.at || '')).trim(); }
  function mineOf(card) { return owner(notes(card), me()); }
  function sameCards(card) {
    var c = window.FomsPartsCards;
    var list = c && typeof c.find === 'function' ? c.find(attr(card, 'data-order-id'), attr(card, 'data-key')) : [];
    if (list.indexOf(card) < 0) { list.push(card); }
    return list;
  }

  // ── 보기 JS 가 부르는 것 ──
  function first(card, pen) {
    if (!card || !(pen && pen.first)) { return 'orig'; }
    var list = seen(card);
    var mine = owner(list, me());
    return mine ? me() : list.length ? String(list[0].owner_id) : 'orig';
  }
  // 펜을 합친 그림은 원본 크기라 무겁다 — 같은 그림의 가벼운 주소(긴 변 1,920)로
  function light(card, url) {
    return url.indexOf(FILE) ? url : '/erp/production/parts/thumb/' + attr(card, 'data-order-id') + '?note=' + encodeURIComponent(url.slice(FILE.length));
  }
  function src(card, show) {
    var pick = show === 'orig' ? null : owner(seen(card), show) || oldOf(oldSeen(card), show);
    return pick ? light(card, pick.view_url) : attr(card, 'data-big-url') || attr(card, 'data-view-url');
  }
  function button(show, text, on) {
    var b = document.createElement('button');
    b.type = 'button';
    b.setAttribute('data-pp-show', show);
    b.setAttribute('aria-pressed', String(on));
    if (show !== 'orig') { b.setAttribute('translate', 'no'); } // 영어 화면: 사람 이름은 그대로
    b.textContent = text;
    return b;
  }
  function named(text) { // 영어 화면: 사람 이름은 그대로
    var s = document.createElement('span');
    s.setAttribute('translate', 'no');
    s.textContent = text;
    return s;
  }
  // [이전 이름] — 같은 사람의 이전 기록이 여럿이면 쓴 때까지 적어 가른다
  function oldButton(n, olds, on) {
    var b = button(oldKey(n), TEXT.old, on);
    var many = olds.filter(function (o) { return o.owner_id === n.owner_id; }).length > 1;
    b.removeAttribute('translate');
    b.appendChild(named(' ' + (many ? sign(n) : n.by || '')));
    return b;
  }
  function render(pbar, card, show, isImage) {
    var list = seen(card);
    var pick = show === 'orig' ? null : owner(list, show);
    var olds = isImage ? oldSeen(card) : []; // 지금 도면이 그림이 아니면(PDF) 그림 칸이 없어 못 보인다
    var past = pick ? null : oldOf(olds, show);
    var box = pbar.querySelector('[data-pp-pshow]');
    if (box) {
      var at = box.scrollLeft; // 30초마다 다시 그려도 옆으로 밀어 둔 자리 그대로
      box.textContent = '';
      box.appendChild(button('orig', TEXT.orig, !pick && !past));
      list.forEach(function (n) { box.appendChild(button(String(n.owner_id), n.by || '', !!pick && pick === n)); });
      olds.forEach(function (n) { box.appendChild(oldButton(n, olds, past === n)); });
      box.hidden = !list.length && !olds.length;
      box.scrollLeft = at;
    }
    var meta = pbar.querySelector('[data-pp-pmeta]');
    if (meta && pick) {
      meta.hidden = false;
      meta.classList.remove('is-old');
      meta.setAttribute('translate', 'no');
      meta.textContent = sign(pick);
    } else if (meta && past) { // 지금 도면이 아니라는 것을 굵은 갈색 글로
      meta.hidden = false;
      meta.classList.add('is-old');
      meta.removeAttribute('translate');
      meta.textContent = TEXT.oldAt;
      meta.appendChild(named(' · ' + sign(past)));
    } else if (meta && !list.length && olds.length) { meta.textContent = TEXT.oldHint; } // 칸은 보기 JS 가 이미 보였다(data-note-old)
    else if (meta && list.length) { meta.hidden = true; } // 원본을 고르면 쓴 사람 칸 숨김(기록이 없는 장은 보기 JS 그대로 — 바뀌기 전 기록 글)
    var mine = mineOf(card);
    var write = pbar.querySelector('[data-pp-pen-open]');
    if (write) { write.hidden = !isImage; write.textContent = mine ? TEXT.edit : TEXT.write; }
    var req = pbar.querySelector('[data-pp-note-req]');
    var mark = card.querySelector('[data-pp-req]');
    if (req) { req.hidden = !(isImage && pick && String(pick.owner_id) === me() && mark && !mark.hidden); }
  }
  // 카드의 data-note-* = 장 묶음 점 · 카드 딱지가 보는 '이 장에 기록 있음'(내 기록 또는 가장 늦은 기록)
  function mark(card, note) {
    var box = card.querySelector('[data-pp-open]');
    var tag = box && box.querySelector('[data-pp-ptag]');
    KEYS.forEach(function (k, i) {
      var v = note ? [note.id, note.version, note.by, note.at, note.view_url][i] : null;
      if (note) { card.setAttribute(k, v == null ? '' : String(v)); } else { card.removeAttribute(k); }
    });
    if (!box || !note || tag) { return; }
    box.setAttribute('aria-label', attr(box, 'aria-label').replace(' · ' + TEXT.tag, '') + ' · ' + TEXT.tag);
    tag = document.createElement('span');
    tag.className = 'pp-ptag';
    tag.setAttribute('data-pp-ptag', '');
    tag.textContent = TEXT.tag;
    box.appendChild(tag);
  }
  // 쓰기 화면이 닫힐 때(pen.js leave) — show: 'note' = 저장함 · 'orig' = 다 지움 · null = 취소. 돌려준 값이 새 고름
  function done(card, show, prev) {
    if (!card) { return show || prev; }
    var id = me();
    var rest = notes(card).filter(function (n) { return String(n.owner_id) !== id; });
    if (show === 'note' && card.hasAttribute('data-note-v')) { // pen.js setNote 가 카드에 내 새 기록을 적어 두었다
      var saved = { id: Number(attr(card, 'data-note-id')) || null, owner_id: Number(id), version: Number(attr(card, 'data-note-v')) || 0,
        by: attr(card, 'data-note-by'), at: attr(card, 'data-note-at'), view_url: attr(card, 'data-note-url') };
      sameCards(card).forEach(function (c) { c.setAttribute('data-notes', JSON.stringify([saved].concat(rest))); });
      return id;
    }
    if (show === 'orig' && !card.hasAttribute('data-note-v')) { // 내 기록을 다 지웠다 — 남은 사람 기록이 있으면 점 · 딱지를 되살린다
      sameCards(card).forEach(function (c) {
        c.setAttribute('data-notes', JSON.stringify(rest));
        if (rest.length) { mark(c, rest[0]); }
      });
      return 'orig';
    }
    return mineOf(card) && owner(seen(card), id) ? id : show || prev;
  }

  // ── 수정 요청 창의 내 펜 기록 줄 ──
  // 위쪽 [도면팀에 수정 요청]으로 열었을 때만 — 고른 도면 가운데 지금 장 먼저, 아니면 차례로 내 기록(id · 그림 있는 것)이 있는 첫 장
  // 고른 장의 카드 — 고르기 칸에 key 가 없을 수 있어(sheet_id 만) 같은 주문의 도면 번호(data-no)로도 찾는다
  function cardOf(orderId, opt, now) {
    var hit = function (c) {
      return !!c && attr(c, 'data-order-id') === String(orderId) && (opt.key ? attr(c, 'data-key') === opt.key : attr(c, 'data-no') === String(opt.no));
    };
    return hit(now) ? now : (toArr(root.querySelectorAll('[data-pp-card], [data-pp-away]')).filter(hit)[0] || null);
  }
  function penPick(st) {
    if (!st || !st.opener || !st.opener.hasAttribute || !st.opener.hasAttribute('data-pp-note-req')) { return null; }
    var board = window.FomsPartsBoard;
    var now = board && typeof board.current === 'function' ? board.current() : null;
    var picked = (st.opts || []).filter(function (o) { return st.picked && st.picked[o.no]; });
    picked.sort(function (a, b) { return (String(b.no) === attr(now, 'data-no') ? 1 : 0) - (String(a.no) === attr(now, 'data-no') ? 1 : 0); });
    for (var i = 0; i < picked.length; i += 1) {
      var card = cardOf(st.orderId, picked[i], now);
      var mine = card && owner(seen(card), me());
      if (mine && Number(mine.id) > 0) { return { no: picked[i].no, note: mine }; }
    }
    return null;
  }
  function penNote(st) {
    var got = penPick(st);
    return got ? { pen_note: { note_id: Number(got.note.id) } } : {};
  }
  function renderRq() {
    var box = root.querySelector('[data-pp-rq-pen]');
    var api = window.FomsPartRequest;
    if (!box) { return; }
    var got = api && typeof api.state === 'function' ? penPick(api.state()) : null;
    box.hidden = !got;
    if (!got) { return; }
    var cap = box.querySelector('[data-pp-rq-pen-cap]'); // 그림은 위 큰 칸(rq-image.js) — 여기는 글 한 줄
    if (cap) { cap.textContent = TEXT.attached + ' · 도면 ' + got.no + ' · ' + sign(got.note); }
  }
  // 수정 요청 창의 큰 그림(rq-image.js)이 묻는다 — 위쪽 [도면팀에 수정 요청]으로 열었고 그 도면에 내 기록(그림 있는 것)이 있으면 합친 그림 주소
  function penUrl(st, opt) {
    if (!st || !opt || !st.opener || !st.opener.hasAttribute || !st.opener.hasAttribute('data-pp-note-req')) { return ''; }
    var board = window.FomsPartsBoard;
    var card = cardOf(st.orderId, opt, board && typeof board.current === 'function' ? board.current() : null);
    var mine = card && owner(seen(card), me());
    return mine && Number(mine.id) > 0 ? mine.view_url : '';
  }

  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var btn = t.closest('[data-pp-note-req]');
    if (btn) {
      var board = window.FomsPartsBoard;
      var card = board && typeof board.current === 'function' ? board.current() : null;
      var req = card && card.querySelector('[data-pp-req]');
      var api = window.FomsPartRequest;
      if (req && !req.hidden && api && typeof api.open === 'function') { api.open(req, btn); } else { btn.hidden = true; }
      renderRq();
      return;
    }
    if (t.closest('[data-pp-v-req]') || t.closest('[data-pp-rq-no]')) { Promise.resolve().then(renderRq); } // 수정 요청 JS 가 창을 그린 뒤
  });

  window.FomsPenOwners = { first: first, src: src, render: render, done: done, penNote: penNote, renderRq: renderRq, penUrl: penUrl };
})();
