/* 최종 검수 사진 — 검수 카드의 사진 줄 · 올리기 창 · [검수 완료] 창 안 사진 칸 · 관리자 지우기(설계서 2026-12-23 검수 사진, 시안 production-inspect-photos.html).
 * 카드: [data-pp-insp] = 서버가 준 {photos, made, can_add, admin}. 카드 상태 · 막힘 · 자료가 바뀌면(MutationObserver) 그 줄만 다시 그린다.
 * 올리기: 고른 사진은 창에 먼저 모으고 저장할 때 한 장씩 올린다. 올라간 사진은 바로 저장된 것으로 바꿔 두어, 중간에 끊겨도 다시 누르면 남은 것만 올린다.
 *   서버 주고받기 · 사진 칸 그리기는 foms-production-inspect-upload.js.
 * [검수 완료] 창: 확인 창(parts-modal)의 실행 단추를 먼저 받아 사진을 다 올린 뒤 같은 단추를 다시 누른다 — 사진이 없으면 지금 그대로 완료. */
(function () {
  'use strict';
  var root = document.querySelector('[data-foms-prod-home]');
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (!root || bound.inspect === root) { return; }
  bound.inspect = root;

  var U = window.FomsInspectUpload, el = U.el, btn = U.btn, attr = U.attr, dirty = U.dirty; // 서버 · 사진 칸 그리기(foms-production-inspect-upload.js)
  var M = window.FomsPartsModal || null;
  var confirmBox = document.getElementById('foms-part-confirm-modal');
  var upBox = root.querySelector('[data-pp-insp-up]');
  var delBox = root.querySelector('[data-pp-insp-del]');
  var draft = null; // {card, box, fin, pending, items, removed, busy, sent, opener} — items 는 서버 사진이거나 {file, url, fresh}
  var gone = null; // 지우기 창이 묻는 사진 {card, at, id, busy}

  function textOf(card, sel) { return ((card.querySelector(sel) || {}).textContent || '').trim(); }
  function read(card) { try { return JSON.parse(attr(card && card.querySelector('[data-pp-insp]'), 'data-pp-insp') || 'null'); } catch (e) { return null; } }
  function sheets(card) { // 같은 도면 카드가 화면에 둘이면(칸 둘) 모두
    var c = window.FomsPartsCards, list = c && c.find ? c.find(attr(card, 'data-order-id'), attr(card, 'data-key')) : [];
    return list.length ? list : [card];
  }
  function store(card, photos) {
    sheets(card).forEach(function (c) {
      var box = c.querySelector('[data-pp-insp]'), data = read(c);
      if (box && data) { data.photos = photos; box.setAttribute('data-pp-insp', JSON.stringify(data)); }
    });
  }
  function made(card, data) { return !!data.made || attr(card, 'data-pp-block') === 'done'; }
  function say(text) {
    var box = root.querySelector('[data-foms-home-status]'), L = window.FomsProdLang;
    if (!box) { return; }
    box.textContent = L && L.text ? L.text(text) : text;
    box.classList.remove('is-bad');
    if (window.FomsPartsNear) { window.FomsPartsNear(box); }
  }

  // ── 카드 사진 줄(시안 613~617줄) ──
  function line(card, box, data) {
    var photos = data.photos || [], n = photos.length, end = made(card, data), add = !end && data.can_add;
    box.textContent = '';
    box.hidden = attr(card, 'data-state') === 'none' || (!n && !add);
    if (box.hidden) { return; }
    var show = !add ? 4 : n > 2 ? 2 : n;
    photos.slice(0, show).forEach(function (p, i) {
      var b = btn('pp-insp__th', '검수 사진 ' + (i + 1) + ' 크게 보기'), img = el('img');
      img.src = p.thumb || p.url;
      img.alt = '';
      b.setAttribute('data-pp-insp-see', i);
      b.appendChild(img);
      if (i === show - 1 && n > show) { b.appendChild(el('span', 'pp-insp__more', '+' + (n - show + 1))); }
      box.appendChild(b);
    });
    if (!add) { return; }
    var up = btn('foms-prod-home__btn pp-insp__add');
    up.setAttribute('data-pp-insp-add', '');
    up.innerHTML = U.CAM;
    up.appendChild(el('span', '', n ? '사진 올리기' : '검수 사진 올리기'));
    box.appendChild(up);
  }
  function paint() {
    [].slice.call(root.querySelectorAll('[data-pp-card] [data-pp-insp]')).forEach(function (box) {
      var card = box.closest('[data-pp-card]');
      var sign = [attr(card, 'data-state'), attr(card, 'data-pp-block'), attr(box, 'data-pp-insp')].join('|');
      if (box.fomsInspSign === sign) { return; }
      box.fomsInspSign = sign;
      var data = read(card);
      if (data) { line(card, box, data); }
    });
  }

  // ── 사진 칸 ──
  function draw() { U.draw(draft, draft.fin ? null : upBox.querySelector('[data-pp-insp-save]')); }
  function begin(card, box, more) {
    drop();
    var data = read(card) || {}, d = draft = Object.assign({ card: card, box: box, items: (data.photos || []).slice(), removed: [], busy: false }, more);
    draw();
    U.list(card) // 다른 태블릿이 그사이 올린 사진까지
      .then(function (now) {
        if (draft !== d || d.sent) { return; } // 저장을 누른 뒤에 온 목록은 옛것이다
        var photos = now.photos || [];
        function among(list) { return function (p) { return list.some(function (q) { return q.id === p.id; }); }; }
        d.removed = photos.filter(among(d.removed));
        d.items = photos.filter(function (p) { return !among(d.removed)(p); }).concat(d.items.filter(function (p) { return p.fresh; }));
        store(card, photos);
        draw();
      }).catch(function (e) { console.warn('[inspect-photos] list', e); });
  }
  function drop() {
    if (!draft) { return; }
    draft.items.forEach(function (p) { if (p.fresh) { URL.revokeObjectURL(p.url); } });
    draft.box.hidden = true;
    draft.box.textContent = '';
    draft = null;
    if (confirmBox) { confirmBox.classList.remove('is-insp'); }
  }
  function look(card, photos, at, opener, onDelete) {
    if (!window.FomsInspectViewer) { return; }
    var title = textOf(card, '.fph-dr__nm b') + ' #' + attr(card, 'data-order-id'), sub = [textOf(card, '.pp-no'), textOf(card, '.pp-item')].filter(Boolean).join(' · ');
    window.FomsInspectViewer.open({ host: root, at: at, opener: opener, onDelete: onDelete,
      photos: photos.map(function (p) { return Object.assign({}, p, { title: title, sub: sub }); }) });
  }

  // ── 창 여닫기 ──
  function fail(box, text) { var n = box.querySelector('[data-pp-insp-err]'); n.textContent = text || ''; n.hidden = !text; }
  function show(box, on) {
    box.hidden = !on;
    box.classList.toggle('is-open', on);
    if (on) { fail(box, ''); box.querySelector('[data-pp-insp-close]').focus(); }
  }
  function lock(box, on) { [].slice.call(box.querySelectorAll('button, input')).forEach(function (b) { b.disabled = on; }); }
  function openUp(card, opener) {
    if (!upBox || !M) { return; }
    var list = upBox.querySelector('[data-pp-insp-item]');
    list.textContent = '';
    list.appendChild(M.listItem(card, '', 'need'));
    begin(card, upBox.querySelector('[data-pp-insw]'), { fin: false });
    show(upBox, true);
    draft.opener = opener;
  }
  // 고른 사진을 저장하지 않고 닫으려 하면 먼저 묻는다(창 바깥을 잘못 건드려도 사라지지 않게). 닫아도 되면 true
  function leaves() {
    var L = window.FomsProdLang, text = '저장하지 않은 사진이 있어요. 저장하지 않고 닫을까요?';
    return !draft || draft.busy || !dirty(draft) || window.confirm(L && L.text ? L.text(text) : text);
  }
  function closeUp() {
    if (!draft || draft.fin || draft.busy) { return; }
    var card = draft.card;
    show(upBox, false);
    drop();
    var next = card.querySelector('[data-pp-insp-add]'); // 사진 줄을 다시 그려 연 단추가 바뀌었을 수 있다
    if (next) { next.focus(); }
  }
  function save() {
    var d = draft, run = upBox.querySelector('[data-pp-insp-save]');
    if (!d || d.busy || !dirty(d)) { return; }
    d.busy = true;
    fail(upBox, '');
    lock(upBox, true);
    run.textContent = '저장하는 중…';
    U.flush(d, store).then(function () { d.busy = false; lock(upBox, false); paint(); closeUp(); say('검수 사진을 저장했습니다'); },
      function (e) { d.busy = false; lock(upBox, false); draw(); fail(upBox, e.message); });
  }
  // [검수 완료] 창(시안 635줄 fin) — 확인 창이 열릴 때마다 parts-finish.js 가 부른다
  function offer(pending, action, card) {
    drop();
    var box = confirmBox && confirmBox.querySelector('[data-pp-insw]'), data = card && read(card);
    if (!box || !data || !data.can_add || made(card, data) || attr(card, 'data-state') === 'none' || pending.run !== '검수 완료') { return; }
    if (action !== 'done' && action !== 'check') { return; }
    confirmBox.classList.add('is-insp');
    M.setText('[data-pp-modal-title]', '검수를 완료할까요?');
    begin(card, box, { fin: true, pending: pending });
  }
  function finish(e) {
    var run = e.target.closest ? e.target.closest('[data-pp-modal-run]') : null, d = draft;
    if (!run || !d || !d.fin || !dirty(d)) { return; }
    e.preventDefault();
    e.stopImmediatePropagation();
    var p = d.pending;
    if (d.busy || p.busy || p.locked) { return; }
    d.busy = p.busy = true;
    M.setText('[data-pp-modal-err]', '');
    lock(d.box, true);
    M.busy(true, p.run);
    function end() { d.busy = p.busy = false; M.busy(false, p.run); lock(d.box, false); if (draft === d) { draw(); } }
    U.flush(d, store).then(function () { end(); run.click(); }, function (err) { end(); M.error(err.message); });
  }

  // ── 관리자 사진 지우기(제작 완료 뒤, 시안 660~664줄) ──
  function see(card, at, opener) {
    var data = read(card), viewer = window.FomsInspectViewer;
    if (!data || !data.photos.length || !viewer) { return; }
    look(card, data.photos, at, opener, delBox && data.admin && made(card, data) ? function (i) {
      gone = { card: card, at: i, id: data.photos[i].id, opener: opener };
      viewer.box().inert = true;
      show(delBox, true);
    } : null);
  }
  function closeDel() {
    if (!gone || gone.busy) { return; }
    var box = window.FomsInspectViewer.box();
    gone = null;
    show(delBox, false);
    if (box) { box.inert = false; box.querySelector('.insp-v__del').focus(); }
  }
  function remove() {
    var g = gone;
    if (!g || g.busy) { return; }
    g.busy = true;
    lock(delBox, true);
    U.erase(g.id).then(function () {
      var left = read(g.card).photos.filter(function (p) { return p.id !== g.id; });
      g.busy = false;
      lock(delBox, false);
      closeDel();
      window.FomsInspectViewer.close(true);
      store(g.card, left);
      paint();
      say('검수 사진을 지웠습니다');
      if (left.length) { see(g.card, Math.min(g.at, left.length - 1), g.card.querySelector('[data-pp-insp-see]')); }
    }, function (e) { g.busy = false; lock(delBox, false); fail(delBox, e.message); });
  }

  // ── 누름 ──
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || !t.closest) { return; }
    var card = t.closest('[data-pp-card]'), hit = t.closest('[data-pp-insp-see], [data-pp-insp-add], [data-pp-insp-dsee], [data-pp-insp-rm]');
    if (hit && card && hit.hasAttribute('data-pp-insp-see')) { see(card, Number(attr(hit, 'data-pp-insp-see')), hit); return; }
    if (hit && card && hit.hasAttribute('data-pp-insp-add')) { openUp(card, hit); return; }
    if (hit && draft && !draft.busy && hit.hasAttribute('data-pp-insp-dsee')) { look(draft.card, draft.items, Number(attr(hit, 'data-pp-insp-dsee')), hit); return; }
    if (hit && draft && !draft.busy && hit.hasAttribute('data-pp-insp-rm')) {
      var out = draft.items.splice(Number(attr(hit, 'data-pp-insp-rm')), 1)[0];
      if (out.fresh) { URL.revokeObjectURL(out.url); } else { draft.removed.push(out); }
      draw();
      return;
    }
    if (upBox && upBox.contains(t)) { if (t === upBox || t.closest('[data-pp-insp-close]')) { if (leaves()) { closeUp(); } } else if (t.closest('[data-pp-insp-save]')) { save(); } return; }
    if (delBox && delBox.contains(t)) { if (t === delBox || t.closest('[data-pp-insp-close]')) { closeDel(); } else if (t.closest('[data-pp-insp-delok]')) { remove(); } }
  });
  root.addEventListener('change', function (e) {
    var input = e.target;
    if (!draft || draft.busy || !input.hasAttribute || !input.hasAttribute('data-pp-insp-file')) { return; }
    [].slice.call(input.files || []).forEach(function (f) { draft.items.push({ file: f, url: URL.createObjectURL(f), fresh: true }); });
    input.value = ''; // 칸을 계속 쓰므로 비워야 같은 사진을 다시 고를 수 있다
    draw();
  });
  if (confirmBox && M) {
    confirmBox.addEventListener('click', finish, true);
    confirmBox.addEventListener('click', function (e) {
      var away = e.target === confirmBox || (e.target.closest && e.target.closest('[data-pp-modal-close]'));
      if (away && draft && draft.fin && !leaves()) { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    var ask = M.complete, shut = M.close; // 창이 "제작 완료할까요?"로 바뀌거나 닫히면 사진 칸을 비운다
    M.complete = function () { drop(); return ask.apply(this, arguments); };
    M.close = function () { drop(); return shut.apply(this, arguments); };
  }
  bound.inspectWritten = function (e) { // 알림 글을 시안대로 바꾼다 — parts.js 가 알림을 띄운 바로 뒤에
    if (!draft || !draft.fin || ['done', 'check'].indexOf((e.detail || {}).action) < 0) { return; }
    window.setTimeout(function () {
      var box = root.querySelector('[data-foms-home-status]');
      if (box && box.textContent.indexOf('검수 완료했어요') === 0) { say(box.textContent.replace('검수 완료했어요', '검수를 완료했습니다')); }
    }, 0);
  };
  bound.inspectKey = function (e) { // Esc = 지우기 창 → 크게 보기(그 파일이 받는다) → 올리기 창. Tab 은 열린 창 안에서만
    var box = gone ? delBox : window.FomsInspectViewer && window.FomsInspectViewer.box() ? null : draft && !draft.fin ? upBox : null;
    if (!box) {
      if (e.key === 'Escape' && draft && draft.fin && !(window.FomsInspectViewer && window.FomsInspectViewer.box()) && !leaves()) { e.preventDefault(); e.stopImmediatePropagation(); }
      return;
    }
    if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); if (gone) { closeDel(); } else if (leaves()) { closeUp(); } return; }
    if (e.key !== 'Tab') { return; }
    var list = [].slice.call(box.querySelectorAll('button:not([disabled]), input:not([disabled])')), at = document.activeElement;
    var edge = e.shiftKey ? list[0] : list[list.length - 1];
    if (list.length && (at === edge || !box.contains(at))) { e.preventDefault(); (e.shiftKey ? list[list.length - 1] : list[0]).focus(); }
  };
  if (!bound.inspectDoc) { // 문서 리스너는 한 번 — 셸이 화면을 갈아 끼워도 지금 화면 것을 부른다
    bound.inspectDoc = true;
    document.addEventListener('keydown', function (e) { bound.inspectKey(e); }, true);
    document.addEventListener('foms:prod-parts-written', function (e) { bound.inspectWritten(e); });
  }

  (window.fomsUnsaved = window.fomsUnsaved || {}).photos = function () { return root.isConnected && !!draft && dirty(draft); }; // 화면을 떠나기 전에 묻는 쪽이 본다
  window.FomsInspectPhotos = { offer: offer, paint: paint };
  new MutationObserver(paint).observe(root, { childList: true, subtree: true, attributes: true, attributeFilter: ['data-state', 'data-pp-block', 'data-pp-insp'] });
  paint();
})();
