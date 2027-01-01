/* 생산 파트 도면 카드 — 검수 마지막 장 [검수 완료] 창 안 [제작 완료도 같이](UI 평가 D14, 2026-11-29 "마지막 장 완료 창 안에 '제작 완료도 같이'").
 * 예전: 검수 완료 확인 바로 뒤 같은 창이 "제작 완료할까요?"를 한 번 더 물었다(2장 주문 끝까지 9번). 이제 마지막 장 완료 창에 단추가 둘 —
 *   [검수 완료](검수만 — 제작 완료를 다시 묻지 않는다, parts.js p.offered) · [제작 완료도 같이](사람이 고른 때만 — 말없이 하지 않는다).
 * [제작 완료도 같이] = 검수 완료 저장이 성공하고 서버 답이 order_ready(제작 완료할 수 있음)일 때만 이어서 지금 쓰는 제작 완료
 *   (/api/orders/<id>/production/complete — parts.js send() 하나). 이어 보내기는 "제작 완료할까요?" 창의 실행 단추를 대신 눌러 같은
 *   실행 길로 한 번(바로 완료 글 단추와 같은 꼴 — 실패하면 그 창에 서버 글, [제작 완료]를 다시 누르거나 [나중에]). 서버가 order_ready 를
 *   안 주면 제작 완료는 안 보내고 알림 끝에 "제작 완료는 못 했어요"(parts.js).
 * 보이기(offer — parts.js openModal 이 창을 열 때마다 부른다): 검수 카드의 [검수 완료](done — 이 누름으로 줄이 완료가 될 때, 같이 작업하는
 *   남이 아직이면 아님) · 반장 [검수 완료](check)이고, 같은 주문 검수 카드가 이 화면에 다 있고(장 수 = data-of, '도면 없음' 카드는 한 장 —
 *   2공장 · 다른 화면에서 빠진 장이 있으면 안 보임 = 지금처럼 묻는다) 다른 장은 모두 완료, 어느 장에도 막힘(보류 · 도면 고치는 중 · 생산 단계
 *   아님 data-pp-block)이 없을 때. 그 밖은 지금 창 그대로. 단추 자리 · 꼴은 home_parts_overlays.html(실행 단추 뒤), 숨김 · 저장 중 잠금은 modal.js.
 * 요청은 나눠 시공 날짜 완료(date-done) 하나뿐(그 밖 fetch 0). 창 글 · 창 그리기(modal.js) · 여러 명 칸(crew.js) 뒤, 쓰기(parts.js) 앞에 싣는다. 화면마다 한 번(.finish). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var board = window.FomsPartsBoard;
  var M = window.FomsPartsModal;
  var modal = root && root.querySelector('[data-pp-modal]');
  var btn = modal && modal.querySelector('[data-pp-finish]');
  if (!root || !board || !M || !btn) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.finish === root || board.root !== root) { return; }
  bound.finish = root;

  var cfg = board.cfg || {};
  var INSPECT = 'inspect';
  var LINE = '마지막 도면이에요. 제작 완료하면 시공 대기로 넘어가요.'; // 예전 "제작 완료할까요?" 창 글 그대로
  var pend = null;
  function attr(card, name) { return card.getAttribute(name) || ''; }
  function partOf(card) { return attr(card, 'data-part') || cfg.part || ''; } // '내 공정' · '작업 중' 카드는 제 파트(data-part)

  // 이 누름으로 그 주문 검수가 모두 완료되는지 — 보이기만 정한다(실제 제작 완료는 서버 답 order_ready 가 정한다)
  function last(action, card) {
    if (!card || partOf(card) !== INSPECT || (action !== 'done' && action !== 'check')) { return false; }
    var crew = window.FomsPartsCrew;
    if (action === 'done' && crew && crew.of(card).others_left) { return false; } // 같이 작업하는 남이 아직 — 검수 1/2 완료로
    var id = attr(card, 'data-order-id');
    var key = attr(card, 'data-key');
    var keys = {};
    var same = [].slice.call(root.querySelectorAll('[data-pp-card], [data-pp-away]')).filter(function (c) {
      return attr(c, 'data-order-id') === id && partOf(c) === INSPECT;
    });
    var ready = same.every(function (c) {
      keys[attr(c, 'data-key')] = true;
      return !attr(c, 'data-pp-block') && (attr(c, 'data-key') === key || attr(c, 'data-state') === 'done');
    });
    return ready && Object.keys(keys).length === (Number(attr(card, 'data-of')) || 1);
  }

  // 창을 열 때마다(parts.js openModal) — 마지막 장이면 단추와 몸 글 한 줄, 아니면 지금 창 그대로(숨김은 modal.js 가 창 글마다)
  function offer(pending, action, card) {
    var on = last(action, card);
    pend = pending;
    pending.offered = on;
    pending.finish = false;
    btn.hidden = !on;
    if (on && modal.querySelector('[data-pp-modal-body]').hidden) { M.setText('[data-pp-modal-body]', LINE); }
    if (action === 'finish') { askFinish(card, pending); }
    if (window.FomsInspectPhotos) { window.FomsInspectPhotos.offer(pending, action, card); } // 검수 사진 칸(2026-12-23)
  }

  // ── 완료 검수 카드 [제작 완료] · [N공장 제작 완료](검수 파트 계정, 사장님 2026-11-29 답 63 "두 곳 다") ──
  // 카드 data-pp-finish = 서버 재료(finish_offer.card_finish — 공정 넷이 다 끝난 생산 주문만). 누르면 마지막 장 뒤 물음과 같은 창 · 같은 실행 길
  // (parts.js send — 제작 완료 API · 공장 완료 API). [검수 완료]만 · [나중에]를 고른 뒤에도 그 자리에서 단추가 생긴다(쓰기 응답 order_ready ·
  // factory_ready), 제작 완료 · 공장 완료가 되면 지운다. 막힌 뒤(다른 장 완료 취소 등)는 서버 글이 창에 뜬다.
  function finOf(card) { try { return JSON.parse(attr(card, 'data-pp-finish') || 'null'); } catch (e) { return null; } }
  // 나눠 시공 주문(설계서 2026-12-17 §8-2): 재료에 date 가 있으면 "12/16 제품 제작 완료할까요?" · [12/16 제작 완료] → 날짜 완료 API(아래 dateRun)
  function dayLabel(day) { var m = /^\d{4}-(\d{2})-(\d{2})/.exec(day || ''); return m ? Number(m[1]) + '/' + Number(m[2]) : day; }
  function daySheet(day, fin) { return { label: day + ' 제품', message: (fin && fin.message) || day + ' 제품 도면이 모두 완료됐어요.' }; } // 창 글 "12/16 제품 제작 완료할까요?"
  function askFinish(card, pending) {
    var fin = finOf(card) || {};
    pending.date = fin.date || null;
    if (fin.date) {
      var day = dayLabel(fin.date);
      pending.action = 'complete';
      pending.run = fin.run || day + ' 제작 완료';
      M.complete(card, daySheet(day, fin), pending);
      return;
    }
    pending.action = fin.factory ? 'factory' : 'complete';
    pending.factory = fin.factory || null;
    pending.run = fin.run || '제작 완료';
    M.complete(card, fin.factory ? fin : (Number(fin.sheets) || Number(attr(card, 'data-of')) || 1), pending);
  }
  function setFinish(id, fin) {
    var cards = window.FomsPartsCards;
    [].slice.call(root.querySelectorAll('[data-pp-card], [data-pp-away]')).forEach(function (c) {
      if (attr(c, 'data-order-id') !== String(id) || partOf(c) !== INSPECT) { return; }
      var own = !fin || !fin.date || !attr(c, 'data-pp-gday') || attr(c, 'data-pp-gday') === fin.date; // 날짜 완료 단추는 그 날 줄 카드에만(date_groups.row_finish 와 같은 판정)
      if (fin && own) { c.setAttribute('data-pp-finish', JSON.stringify(fin)); } else { c.removeAttribute('data-pp-finish'); }
      if (cards && cards.render) { cards.render(c); }
    });
  }
  // 카드 칸(crew.js render 가 완료 칸에서 부른다 — 템플릿 home_parts.html pp_act 와 같은 꼴): [검수 완료 취소][제작 완료] 한 층(내 작업
  // [시작 취소][완료]와 같은 꼴 · 같은 키), 되돌릴 수 없는 카드('오늘 끝낸 것' · 남이 끝낸 장)는 [완료 글][제작 완료]
  function row(card, box, canUndo, word, label, el) {
    if (canUndo) { box.appendChild(el('span', 'fph-wi pp-act pp-st-done pp-not-done', word)); }
    var two = el('div', 'pp-two is-mine pp-mkdone' + (canUndo ? ' pp-only-done' : ''));
    two.appendChild(canUndo ? el('button', 'foms-prod-home__btn pp-release', label + ' 완료\u00a0취소', 'undo') : el('span', 'fph-wi pp-act pp-st-done', word));
    two.appendChild(el('button', 'fph-qr__done pp-act pp-fin is-pair', (finOf(card) || {}).run || '제작 완료', 'finish'));
    box.appendChild(two);
    return true;
  }
  // 화면 조각을 갈아 끼울 때마다 이 파일이 다시 실행된다 — document 리스너는 한 번만 붙이고, 지금 화면 몫(bound.onWritten)을 부른다.
  bound.onWritten = function (e) {
    var d = (e && e.detail) || {};
    var data = d.data || {};
    var id = pend && pend.cards && pend.cards[0] ? attr(pend.cards[0], 'data-order-id') : '';
    if (!id || !document.contains(root)) { return; }
    if (d.action === 'complete' || d.action === 'factory' || d.action === 'undo') { setFinish(id, null); return; } // 검수 완료 취소 = 이제 못 끝냄
    var fac = data.factory_ready;
    var dr = data.date_ready;
    pend.date = dr && dr.date && !data.order_ready && !fac ? dr.date : null; // parts.js 가 이어서 묻는 창(아래 M.complete)이 날짜 완료로 가게 // 나눠 시공: 그 날 몫 마지막 검수 → 카드에 [12/16 제작 완료](서버가 date_ready {date} 를 줄 때만)
    if (cfg.mode === 'part' && dr && dr.date && !data.order_ready && !fac) { setFinish(id, { date: dr.date, run: dayLabel(dr.date) + ' 제작 완료' }); return; }
    if (cfg.mode !== 'part' || (!data.order_ready && !fac)) { return; }
    setFinish(id, fac ? Object.assign({}, fac, { run: fac.label + ' 제작 완료' })
      : { factory: null, run: '제작 완료', sheets: Number(attr(pend.cards[0], 'data-of')) || 1 });
  };
  if (!bound.writtenListener) {
    bound.writtenListener = true;
    document.addEventListener('foms:prod-parts-written', function (e) {
      var b = window.__FOMS_PROD_PARTS_BOUND;
      if (b && b.onWritten) { b.onWritten(e); }
    });
  }
  // 날짜 완료 실행 — 창의 실행 단추를 parts.js(root 클릭)보다 먼저 받아 날짜 완료 API 로 한 번(성공하면 다시 받기 — 날짜 줄 · 단계가 서버 값으로)
  // 답을 20초 안에 다 못 받으면 끊는다. 답을 못 받은 일은 처리됐을 수도 있어, 답을 받을 때까지 같은 열쇠로 다시 보낸다(서버가 한 번만 처리)
  var keys = {};
  function dateRun(p) {
    var id = encodeURIComponent(attr(p.cards[0], 'data-order-id'));
    var url = '/api/orders/' + id + '/production/date-done', text = JSON.stringify({ date: p.date, done: true }), job = url + text, c = window.crypto;
    var key = (keys[job] = keys[job] || (c && c.randomUUID ? c.randomUUID() : 'sheet-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10)));
    var stop = window.AbortController ? new window.AbortController() : null;
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: text };
    if (stop) { opts.signal = stop.signal; }
    p.busy = true;
    M.busy(true, p.run);
    var ended = false;
    var clock = window.setTimeout(function () { fail('응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.'); if (stop) { stop.abort(); } }, 20000);
    function fail(text) { if (ended) { return; } ended = true; window.clearTimeout(clock); p.busy = false; M.busy(false, p.run); M.error(text || '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.'); }
    fetch(url, opts).then(function (res) { return res.json().catch(function () { return null; }).then(function (data) {
      if (data) { delete keys[job]; }
      var why = data && (data.error || data.message), moved = !!data && !data.success && (data.data || {}).code === 'INVALID_STAGE'; // 이미 다른 단계로 넘어간 주문
      if (moved) { window.alert(why); }
      if (moved || (res.ok && data && data.success === true)) { window.clearTimeout(clock); window.location.reload(); return; }
      fail(why);
    }); }).catch(function () { fail(''); });
  }
  modal.addEventListener('click', function (e) {
    var t = e.target;
    var run = t && typeof t.closest === 'function' ? t.closest('[data-pp-modal-run]') : null;
    if (!run || run !== M.runBtn() || !pend || !pend.date || pend.action !== 'complete') { return; }
    e.preventDefault();
    e.stopPropagation();
    if (!pend.busy && !pend.locked && run.getAttribute('aria-disabled') !== 'true') { dateRun(pend); }
  }, true);
  // 누름 — 이 단추면 이어서 제작 완료, 창의 다른 실행 단추([검수 완료] · 이어 누름)면 아님. 실행은 parts.js 의 같은 길(data-pp-modal-run)
  modal.addEventListener('click', function (e) {
    var t = e.target;
    var run = t && typeof t.closest === 'function' ? t.closest('[data-pp-modal-run]') : null;
    if (run && pend && !pend.busy && !pend.locked) { pend.finish = run === btn; }
  });
  // 검수 완료 저장 성공 + order_ready → parts.js 가 "제작 완료할까요?"로 창을 바꾼다(M.complete). [제작 완료도 같이]를 고른 창이면
  // 잠금(0.8초)을 풀고 그 창의 [제작 완료]를 대신 눌러 같은 실행 길로 한 번. 섞인 주문(2공장 factory_ready)은 지금처럼 묻는다
  var ask = M.complete;
  M.complete = function (card, sheets, pending) {
    if (pending && pending.date && !(sheets && typeof sheets === 'object')) { // 나눠 시공 앞 날 몫(date_ready) — "12/16 제품 제작 완료할까요?" · 날짜 완료 API
      pending.run = dayLabel(pending.date) + ' 제작 완료';
      sheets = daySheet(dayLabel(pending.date));
    }
    ask(card, sheets, pending);
    if (!pending || !pending.finish || (sheets && typeof sheets === 'object')) { return; }
    var run = M.runBtn();
    pending.locked = false;
    run.removeAttribute('aria-disabled');
    run.click();
  };

  window.FomsPartsFinish = { offer: offer, last: last, row: row, set: setFinish }; // set = 30초 받아 오기(sync.js)가 받은 서버 재료로(답 78)
})();
