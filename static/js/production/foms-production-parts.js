/* 생산 파트 도면 카드 — 카드 고치기 + 쓰는 쪽. 설계서 §15.6 '확인 창'(D53 · D54) · §15.4 API, P15-5 · P15-7, 2026-11-23 §4-4 · §4-5 · §8-1.
 * 카드 · 칸 숫자 고치기(applyMark)는 window.FomsPartsCards 하나로 내보내 30초 받아 오기(foms-production-parts-sync.js)와 같이 쓴다.
 * 쓰기는 확인 창(#foms-part-confirm-modal)이 있는 사람(D55)에게만 묶이고, 요청은 창의 실행 단추(관리자 고르기 셋 포함)에서만 나간다. 성공이면 그 카드와
 * 칸 숫자만 그 자리에서 고친다. 거절(409 · 403)은 창 안에 서버 글 + 서버 모습. 검수 마지막 장이면 같은 창이 "제작 완료할까요?"(이미 고른 장은 안 묻는다 — finish).
 * 나눠 맡은 파일(foms-production-parts-*.js): 창 글 · 창 목록 줄 = modal, 카드 칸(손 체크 · 막힘 · 내 작업) = claim, 여러 명 칸 · 말풍선 = crew,
 * "누구에게 줄까요?" · 시작 창 사람 고르기 = give, 보기 = viewer(FomsPartsBoard). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var board = window.FomsPartsBoard;
  var modal = root && root.querySelector('[data-pp-modal]');
  if (!root || !board) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.write === root || board.root !== root) { return; } // 셸 조각 교체로 다시 돌면 새 화면에만 한 번 묶는다
  bound.write = root;

  var cfg = board.cfg || {};
  var OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.', SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
  var BASIC = cfg.basic || {}; // 재단 '기본' · 조립 '조립 없음' 글 한 벌(서버 part_constants.basic_view — 그 처리가 없는 파트는 없음)
  var IS_CUT = !!cfg.basic; // 이름은 옛 것 — 뜻은 "기본이 되는 파트"(재단 · 조립, 2026-11-28)
  var MINE = cfg.mode === 'part';
  var WRITABLE = !!(modal && cfg.writable); // 읽기 전용(D55) = 배지만, 단추 없음
  var claim = window.FomsPartsClaim || {};
  var crew = window.FomsPartsCrew || {};
  var M = window.FomsPartsModal || {};
  var give = window.FomsPartsGive || {};
  var pending = null;
  function toArr(list) { return [].slice.call(list || []); }
  function attr(card, name) { return card.getAttribute(name) || ''; }
  function setStatus(text, bad) {
    var box = root.querySelector('[data-foms-home-status]'), L = window.FomsProdLang; // 영어 보기: 띄우기 전에 바꾼다(parts-near 가 띄운 글과 견주어 6초 숨김 · 자리) · 누른 카드 가까이(D7 — parts-near.js)
    if (box) { box.textContent = L && L.text ? L.text(text || '') : text || ''; box.classList.toggle('is-bad', !!bad); if (window.FomsPartsNear) { window.FomsPartsNear(box); } }
  }
  function el(tag, cls, text, act) {
    var node = document.createElement(tag);
    node.className = cls || '';
    node.textContent = text || '';
    if (act) { node.type = 'button'; node.setAttribute('data-pp-act', act); }
    return node;
  }
  // 파트가 섞인 화면('내 공정' · '작업 중', 2026-11-28 흐름)의 카드는 그 카드 파트로 — claim · give 는 cfg.part 를 그때그때 읽는다(날짜 판 카드는 data-part 없음 = 그대로)
  function asPart(card, fn) {
    var part = card ? attr(card, 'data-part') : '', keep = cfg.part;
    if (!part || part === keep) { return fn(); }
    cfg.part = part;
    try { return fn(); } finally { cfg.part = keep; }
  }

  function openModal(action, cards, opener, seat) { // give = "누구에게 줄까요?"(seat = 자리를 내줄 사람) — 쓰는 누름은 takeover
    if (!cards.length) { return; }
    var p = action === 'bulk' ? M.bulkPlan(cards) : action === 'give' ? give.plan(cards[0], seat) : M.plan(action, cards[0]);
    var note = action === 'bulk' || action === 'held' || p.note ? (p.note || '') : M.ownerNote(cards[0]); // 고르기 창은 제목이 이미 말한다
    p.note = note;
    p.body = M.firstLine(action, cards);
    pending = { action: action === 'held' ? '' : action === 'give' ? 'takeover' : action, cards: cards, busy: false, run: p.run, locked: !!p.locked,
      target: p.target, next: p.next };
    M.open(p, cards.map(function (card) { return M.listItem(card, p.line, p.tone); }), opener, cards[0]);
    if (give.load && (action === 'give' || p.direct)) { asPart(cards[0], function () { give.load(pending, cards[0], !!p.direct); }); } // 받을 사람 목록(읽기 한 번) — give 는 고르기 전 실행 잠김, 반장 시작 창(direct)은 안 골라도 실행(11-28)
    M.cancelLine(pending, p, function (act, target) { return requestFor({ action: act, cards: cards, target: target }).body; }); // 시작 취소 창 한 줄(11-27)
    if (window.FomsPartsFinish) { window.FomsPartsFinish.offer(pending, action, cards[0]); } // 검수 마지막 장 [제작 완료도 같이](D14 — parts-finish.js)
  }
  function closeModal() {
    if (!pending || pending.busy) { return; }
    pending = null; M.close();
  }
  function setBusy(busy) { pending.busy = busy; M.busy(busy, pending.run); }

  // ── 카드 · 칸 숫자 고치기(그 자리에서) ──
  // unseen = [남은 N장 모두 기본] 숫자(막힌 안 본 장은 뺀다 — 창 목록 bulkCards 와 같은 기준), look = '안 본 도면 N장' 글(같은 기준, 11-26)
  // 주문 카드('도면 없음', data-order-card — 2026-11-28 흐름 §3-5)는 일괄 기본 밖(서버 bulk_count 와 같은 기준)
  function bulkable(card) { return attr(card, 'data-state') === 'none' && !attr(card, 'data-pp-block') && attr(card, 'data-order-card') !== '1'; }
  function membership(card) {
    if (card.hasAttribute('data-pp-away')) { return { need: 0, done: 0, left: 0, unseen: 0, look: 0 }; } // '내 공정'으로 간 장은 칸 숫자 밖
    // left = 파트 계정 '남은 도면' — 그 파트 일이 끝난 장(완료 · 기본 · 손 체크, 누가 했든)은 뺀다(답 100, 서버 counts.left)
    var st = attr(card, 'data-state');
    return { need: attr(card, 'data-in-need') === '1' ? 1 : 0, done: attr(card, 'data-in-done') === '1' ? 1 : 0, left: /^(done|basic|hand)$/.test(st) ? 0 : 1,
      unseen: bulkable(card) ? 1 : 0, look: bulkable(card) ? 1 : 0 };
  }
  function bumpCounts(pane, before, after) {
    ['need', 'done', 'unseen', 'left'].forEach(function (k) {
      var delta = after[k] - before[k];
      if (!delta) { return; }
      toArr(pane.querySelectorAll('[data-pp-count="' + k + '"]')).forEach(function (n) { n.textContent = String(Math.max(0, Number(n.textContent || 0) + delta)); });
    });
    var unseen = pane.querySelector('[data-pp-act="bulk"] [data-pp-count="unseen"]');
    var left = unseen ? Number(unseen.textContent || 0) : 0;
    var text = pane.querySelector('[data-pp-unseen-text]');
    if (text) {
      var look = Math.max(0, Number(text.getAttribute('data-pp-unseen-text') || 0) + after.look - before.look);
      text.setAttribute('data-pp-unseen-text', String(look));
      text.textContent = BASIC.unseen + (look ? ' ' : ' 없어요'); // 재단 "안 본 도면" · 조립 "미정 도면"
      if (look) { text.appendChild(el('b', '', String(look))); text.appendChild(document.createTextNode('장')); }
    }
    var bulk = pane.querySelector('[data-pp-act="bulk"]');
    if (bulk) { bulk.hidden = !left; var all = bulk.querySelector('[data-pp-all]'); if (all) { all.hidden = left === 1; } } // 한 장이면 "미정 1장 기본"(D6 ①)
  }
  // 카드 단추 칸 — 템플릿(home_parts.html pp_act)과 같은 규칙. 새 칸(손 체크 · 막힘 · 내 작업 한 층)은 claim, 안 봄 · 작업 필요 · 완료 칸은
  // crew(여러 명 — 이름 줄은 서버 글, 안 봄 = [기본][작업 시작] + 반장 · 관리자 [<파트> 완료] 11-27)가 그린다.
  function renderAct(card) {
    var box = card.querySelector('[data-pp-actbox]');
    // '내 공정' 오늘 끝낸 것(data-flow-done)은 쓰기 없이 — 파트 직원에게 [완료 취소] 없음(2026-11-28 흐름 §3-4, 서버 조각과 같다)
    var opts = { writable: WRITABLE && !card.closest('[data-flow-done]'), mine: MINE, label: attr(card, 'data-part-label') || cfg.label || '', cut: IS_CUT };
    toArr(box.children).forEach(function (n) { if (!n.classList.contains('pp-why')) { box.removeChild(n); } });
    if (cfg.view_only) { return; } // 보기만 하는 파트(엣지) = 단추 · 상태 글 없음(서버 pp_act 와 같다)
    asPart(card, function () {
      if (claim.renderTag) { claim.renderTag(card, opts.writable); }
      if (!(claim.special && claim.special(card, box, opts)) && crew.render) { crew.render(card, box, opts); }
    });
  }
  // 받은 표시 → 카드. 내 몫(작업 중 · 완료)은 서버가 준 mark.crew.me — 내 몫만 완료("재단 1/2 완료")는 파트 계정 '완료' 칸(Q12)
  function applyMark(card, mark) {
    if (!card || !mark) { return; }
    var pane = board.paneOf(card);
    var before = membership(card), me = String(cfg.me_id);
    var st = mark.state || 'none';
    var cr = crew.setAttrs ? crew.setAttrs(card, mark) : {};
    var share = cr.me || 'none';
    var pickedMe = share === 'held';
    var doneMe = share === 'done' || (!cr.n && mark.done_by_user_id != null && String(mark.done_by_user_id) === me);
    var finished = st === 'done' || st === 'basic', myBasic = mark.basic_by_user_id != null && String(mark.basic_by_user_id) === me; // 내가 [기본]을 누른 장은 남이 완료해도 내 '완료' 칸
    var inNeed = st === 'need' && (pickedMe || !MINE);
    card.setAttribute('data-state', st);
    card.setAttribute('data-picked-me', pickedMe ? '1' : '0');
    card.setAttribute('data-done-me', doneMe ? '1' : '0');
    card.setAttribute('data-picked-name', mark.picked_by_name || '');
    card.setAttribute('data-done-name', mark.done_by_name || '');
    card.setAttribute('data-in-need', inNeed ? '1' : '0');
    card.setAttribute('data-in-done', (finished && (doneMe || myBasic || !MINE)) || (st === 'need' && share === 'done') ? '1' : '0'); // 반장 자기 몫 완료도
    if (claim.setMarkAttrs) { claim.setMarkAttrs(card, mark); }
    card.classList.toggle('is-mine', inNeed);
    card.classList.toggle('is-done', finished);
    card.classList.toggle('is-other', st === 'need' && MINE && share === 'none');
    renderAct(card);
    bumpCounts(pane, before, membership(card));
    board.applyView(pane);
    document.dispatchEvent(new CustomEvent('foms:part-card-updated', { detail: { key: attr(card, 'data-key') } }));
  }
  function findCard(orderId, key) {
    return toArr(root.querySelectorAll('[data-pp-card], [data-pp-away]')).filter(function (c) { return attr(c, 'data-order-id') === String(orderId) && (key == null || attr(c, 'data-key') === key); });
  }
  // 주문 막힘 칸(서버 sync_blocks — 보류 · 도면 고치는 중 · 생산 단계 아님, 글은 서버 글) → 카드 단추 칸 · 칸 숫자. 받아 오기 · 제작 완료 응답(C06 · C09)
  var BLOCK_ATTR = { kind: 'data-pp-block', text: 'data-pp-block-text', why: 'data-pp-block-why', code: 'data-pp-block-code' };
  var SAID = { '담당 바꾸기': '담당 바꿨어요' }; // [<파트> 같이 작업] = "엣지 같이 작업 시작했어요"(아래 handle, 11-27) · [기본] · [조립 없음] = "<글>으로 처리했어요"
  var STOP_CODES = ['HOLD_ACTIVE', 'DRAWING_REVISING', 'NOT_IN_PRODUCTION', 'CANCEL_NOTICE_STALE']; // 이 거절이면 그 주문 카드를 바로 다시 받는다
  function setBlock(card, b) {
    var keys = Object.keys(BLOCK_ATTR);
    if (keys.every(function (k) { return k === 'code' || attr(card, BLOCK_ATTR[k]) === ((b && b[k]) || ''); })) { return; }
    var before = membership(card);
    keys.forEach(function (k) { if (b && b[k]) { card.setAttribute(BLOCK_ATTR[k], b[k]); } else { card.removeAttribute(BLOCK_ATTR[k]); } });
    var req = card.querySelector('[data-pp-req]'); // [도면 수정 요청] — 고치는 중 · 생산 단계 아님이면 숨김(판이 그릴 때와 같은 규칙)
    if (req) { req.hidden = !!b && (b.kind === 'revise' || b.code === 'NOT_IN_PRODUCTION'); }
    renderAct(card);
    bumpCounts(board.paneOf(card), before, membership(card));
  }

  // ── 쓰기 — 확인 창의 실행 단추에서만 부른다 ──
  // 제작 완료(once)는 답을 받을 때까지 같은 열쇠로 다시 보낸다 — 답만 끊긴 저장이 두 번 처리되지 않게. 20초 안에 답(본문까지)이 없으면 단추를 푼다
  var keys = {};
  function newKey() { var c = window.crypto; return c && typeof c.randomUUID === 'function' ? c.randomUUID() : 'done-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10); }
  function post(url, body, once) {
    var text = JSON.stringify(body), job = url + ' ' + text, stop = window.AbortController ? new window.AbortController() : null, clock = 0, answer;
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: text };
    if (once) { opts.headers['Idempotency-Key'] = keys[job] = keys[job] || newKey(); }
    if (stop) { opts.signal = stop.signal; }
    var offline = { ok: false, kind: 'network', status: 0, data: {}, message: OFFLINE };
    var call = window.fomsMutationFetch || function (u, o) {
      return fetch(u, o).then(function (res) { return res.json().then(function (d) {
        return { ok: res.ok, status: res.status, data: d || {}, message: (d && (d.error || d.message)) || '' };
      }); });
    };
    var slow = new Promise(function (resolve) { clock = setTimeout(function () { resolve({ ok: false, kind: 'timeout', status: 0, data: {} }); if (stop) { stop.abort(); } }, 20000); });
    try { answer = call(url, opts).catch(function () { return offline; }); } catch (e) { answer = offline; }
    return Promise.race([answer, slow]).then(function (result) {
      clearTimeout(clock);
      if (result && result.data && 'success' in result.data) { delete keys[job]; }
      return result || {};
    });
  }
  function requestFor(p) {
    if (p.action === 'bulk') {
      return { url: '/api/production/part-marks/basic', body: { part: cfg.part, seen: 'none',
        items: p.cards.map(function (c) { return { order_id: Number(attr(c, 'data-order-id')), drawing_key: attr(c, 'data-key') }; }) } };
    }
    var card = p.cards[0];
    var base = '/api/orders/' + encodeURIComponent(attr(card, 'data-order-id'));
    if (p.action === 'complete') { return { url: base + '/production/complete', body: {}, once: true }; }
    if (p.action === 'factory') { return { url: base + '/production/factory-done', body: { factory: p.factory, done: true }, once: true }; } // 2공장(§4-14)
    var hand = p.action === 'take' && p.to != null && String(p.to) !== String(cfg.me_id); // 반장 시작 창에서 남을 고름 = 미정 → 그 사람(takeover, 11-28)
    var body = { order_id: Number(attr(card, 'data-order-id')), drawing_key: attr(card, 'data-key'), part: attr(card, 'data-part') || cfg.part, action: hand ? 'takeover' : p.action,
      seen: attr(card, 'data-state'), seen_me: (crew.of ? crew.of(card).me : '') || 'none' }; // 본 내 몫까지 견준다(multi-holder §7-1)
    if (body.seen === 'need' || hand) { body.seen_by = attr(card, 'data-picked-id') ? Number(attr(card, 'data-picked-id')) : null; } // 본 담당까지 견준다(§4-5 — 미정은 null)
    if (p.target != null) { body.target_user_id = p.target; } // 담당 바꾸기 · 시작 취소 대상
    if (p.to != null && body.action === 'takeover') { body.to_user_id = p.to; } // 담당 바꾸기에서 받는 사람(반장 · 관리자가 고름 — 안 실으면 누른 사람)
    if (M.seenCancel) { M.seenCancel(p, body); } // 취소 창이 그 단추에 대해 보여 준 것(seen_cancel — 11-27 "창에 보인 대로만 된다", parts-cancel.js)
    return { url: '/api/production/part-marks', body: body };
  }
  function bulkDone(data, again) { // again = 답이 끊겨 다시 누름 — 앞서 처리된 장도 센다
    var changed = 0;
    (data.applied || []).forEach(function (m) {
      if (m.changed || again) { changed += 1; }
      findCard(m.order_id, m.drawing_key).forEach(function (c) { applyMark(c, m); });
    });
    var skipped = data.skipped || [];
    skipped.forEach(function (s) { findCard(s.order_id, s.drawing_key).forEach(function (c) { applyMark(c, s.mark); }); });
    var text = changed ? changed + '장 ' + BASIC.toward + ' 했어요' : ''; // "3장 기본으로 했어요" · "3장 조립 없음으로 했어요" — 0장이면 안 띄운다(사장님 2026-11-26)
    if (skipped.length === 1) { text += (text ? ' · ' : '') + '1장은 ' + (skipped[0].error || '그사이 다른 사람이 바꿨어요'); }
    if (skipped.length > 1) { text += (text ? ' · ' : '') + skipped.length + '장은 그사이 다른 사람이 바꿨어요'; }
    return { text: text, bad: skipped.length > 0 };
  }
  function started(data) { // 첫 카드 = 제작 시작(§4-8) — 그 집 카드의 첫 카드 표지를 뗀다. 표시가 모두 미정이 돼 그 시작이 되돌려지면(11-27) 다시 붙인다
    var ids = Array.isArray(data.run_started) ? data.run_started : (data.run_started && data.mark ? [data.mark.order_id] : []);
    ids.forEach(function (id) { findCard(id).forEach(function (c) { c.removeAttribute('data-pp-first'); }); });
    if (data.run_cancelled && data.mark) { findCard(data.mark.order_id).forEach(function (c) { c.setAttribute('data-pp-first', '1'); }); }
    return ids.length ? ' · 제작 시작도 같이 됐어요' : data.run_cancelled ? ' · 제작 시작도 같이 취소됐어요' : '';
  }
  function reload(p) { if (p.unsure && bound.syncTick) { bound.syncTick(true); } p.unsure = false; } // 답이 끊겼다가 다시 눌러 저장됨 — 그사이 바뀐 다른 카드까지 새로 받는다
  function handle(p, result) {
    var body = result.data || {}, data = body.data || {};
    var asks = p.action === 'complete' || p.action === 'factory'; // 제작 완료 물음의 실행(카드 쓰기가 아님)
    if (result.ok && body.success === true) {
      var finished = p.action === 'complete' || (p.action === 'factory' && data.final);
      var done = p.action === 'bulk' ? bulkDone(data, p.unsure) : { text: finished ? '제작 완료했어요 — 시공 대기로 넘어갔어요'
        : (p.action === 'factory' || /(완료|시작|취소)$/.test(p.run || '')) ? p.run + '했어요' : / 같이 작업$/.test(p.run || '') ? p.run + ' 시작했어요' : p.action === 'basic' ? BASIC.toward + ' 처리했어요' : (SAID[p.run] || '저장했어요'), bad: false }; // 누른 단추 말 그대로
      if (data.gave && !data.gave.self) { done.text = data.gave.to.name + '에게 줬어요'; } // 남에게 준 담당 바꾸기(나에게는 "담당 바꿨어요" 그대로)
      if (finished) { findCard(attr(p.cards[0], 'data-order-id')).forEach(function (c) { setBlock(c, cfg.done_block); }); } // [되돌리기] 대신 '제작 완료'(C09)
      if (p.action !== 'bulk' && !asks) { p.cards.forEach(function (c) { applyMark(c, data.mark); }); }
      done.text += asks ? '' : (bound.flowWrote ? bound.flowWrote(p.action, p.cards, data) : '') + started(data); // ' · 내 공정에 담았어요'(flow.js — 담은 카드는 판에서 빠진다)
      document.dispatchEvent(new CustomEvent('foms:prod-parts-written', { detail: { action: p.action, data: data } })); // 위 탭 숫자 · 탭 사본(parts-fresh)
      setBusy(false);
      var fac = data.factory_ready;
      // 검수 마지막 장 → 같은 창에서 "제작 완료할까요?"(섞인 주문은 공장마다). 시작 취소로 남은 사람이 모두 완료돼 저절로 완료된
      // 누름도 그 누른 사람에게 묻는다(multi-holder §5 풀이 Q6 — 서버가 줄이 DONE 이 된 누름에만 준다)
      if ((data.order_ready || fac || (data.date_ready && p.date)) && p.action !== 'bulk' && !(p.offered && !p.finish)) { // 마지막 장 창에서 [검수 완료]만 고름 = 다시 안 묻는다(D14)
        p.action = fac ? 'factory' : 'complete';
        p.factory = fac ? fac.factory : null;
        p.run = fac ? fac.label + ' 제작 완료' : '제작 완료';
        if (fac) { M.complete(p.cards[0], fac, p); } else { M.complete(p.cards[0], (attr(p.cards[0], 'data-part') ? 0 : findCard(attr(p.cards[0], 'data-order-id')).length) || attr(p.cards[0], 'data-of'), p); }
        setStatus(done.text, false);
        reload(p);
        return;
      }
      closeModal();
      reload(p);
      setStatus(done.text + (p.finish && !asks ? ' · 제작 완료는 못 했어요' : ''), done.bad); // [제작 완료도 같이]인데 서버가 제작 완료할 수 없다고 함(D14)
      if (data.notice && crew.notice) { crew.notice(p.cards[0], data.notice); } // 거의 같이 [작업 시작] — 서버 글 그대로(Q16)
      return;
    }
    setBusy(false);
    if (!('success' in body)) { p.unsure = true; }
    if (result.status === 0 || result.kind === 'network' || result.kind === 'timeout') { M.error(result.kind === 'timeout' ? SLOW : OFFLINE); return; }
    var text = body.error || body.message || result.message || OFFLINE;
    if (result.status === 409 || result.status === 403) {
      if (data.mark && p.action !== 'bulk' && !asks) { applyMark(p.cards[0], data.mark); }
      if (STOP_CODES.indexOf(data.code) >= 0 && bound.syncTick) { bound.syncTick(true); } // 그 주문 카드를 모두 막힘 칸으로(C06)
      if (M.staleCancel && M.staleCancel(p, data.code, text)) { return; } // 창에 보인 것과 달라 멈춤 — 창 그대로 · 서버 글 · 줄을 다시 묻는다
      M.lost(text, M.nowLine(data.mark));
      return;
    }
    M.error(text);
  }
  function send() {
    if (!pending || pending.busy || !pending.action) { return; }
    var asking = pending.locked && pending.cancel; // 취소 안내를 묻는 중에 누름 — 기억했다가 답이 오면 잇는다(parts-cancel.js)
    if (asking && asking.waiting) { asking.go = send; setBusy(true); return; }
    if (pending.locked) { return; }
    if (pending.next) { openModal(pending.next, pending.cards, null, pending.target); return; } // [다음] — 자리를 고른 뒤 "누구에게 줄까요?"
    var p = pending, req = requestFor(p);
    setBusy(true);
    post(req.url, req.body, req.once).then(function (result) { handle(p, result); });
  }

  // 받아 오기가 쓴다: 고치기 · 카드 찾기 · 이 카드가 내 확인 창에 있거나 저장 중 · 말풍선이 열린 카드인지(그러면 건너뛴다) · 다시 그리기 · 막힘 칸
  window.FomsPartsCards = { apply: applyMark, find: findCard, held: function (card) {
    return (!!pending && pending.cards.indexOf(card) >= 0) || !!(claim.busy && claim.busy(card));
  }, render: renderAct, block: setBlock };
  if (!modal) { return; } // 읽기 전용 — 누름 · 쓰기를 묶지 않는다
  root.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    if (t === modal || t.closest('[data-pp-modal-close]')) { closeModal(); return; }
    var choice = t.closest('[data-pp-choice]'); // 관리자 고르기 — 누른 것이 곧 실행(같은 실행 길), [담당 바꾸기 ›]는 다음 창
    if (choice && pending && !pending.busy && choice.hasAttribute('data-pp-next')) { openModal(choice.getAttribute('data-pp-choice'), pending.cards, choice, choice.getAttribute('data-pp-target')); return; }
    if (choice && pending && !pending.busy) {
      pending.action = choice.getAttribute('data-pp-choice');
      pending.run = choice.textContent;
      pending.target = choice.hasAttribute('data-pp-target') ? Number(choice.getAttribute('data-pp-target')) : null;
    }
    var who = t.closest('[data-pp-who]'); // [담당 바꾸기] 누구와(target) · 누구에게(to — data-pp-give) — 고르면 실행 단추가 열린다
    if (who && pending && !pending.busy) { pending[who.hasAttribute('data-pp-give') ? 'to' : 'target'] = Number(who.getAttribute('data-pp-who')); pending.locked = false; M.pick(who); return; }
    if (t.closest('[data-pp-modal-run]')) { send(); return; }
    var btn = t.closest('[data-pp-act]');
    if (!btn || modal.contains(btn)) { return; }
    var action = btn.getAttribute('data-pp-act'), pane = board.paneOf(btn);
    if (action === 'bulk') { openModal('bulk', board.cardsOf(pane).filter(bulkable), btn); return; }
    openModal(action === 'held' && MINE ? 'takeover' : action, [btn.closest('[data-pp-card], [data-pp-away]')], btn);
  });
  window.FomsPartsCards.onEscape = function () { if (pending && !modal.hidden) { closeModal(); } }; // Esc 는 viewer 의 문서 리스너 한 번이 부른다
})();
