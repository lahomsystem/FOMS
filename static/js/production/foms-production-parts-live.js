/* 생산 도면 카드 판 — 도면팀이 도면을 바로 보내면 열려 있는 판이 곧바로 새 도면 카드로 바뀐다 + "방금 도면 바뀜" 표.
 * ① 서버 신호(Socket.IO production_drawing_changed, 주문 번호만): 그 주문 카드가 이 화면에 있으면 30초 받아 오기를 지금 한 번 돌린다(parts-sync.js 의 bound.syncTick).
 * ② 받아 오기 응답의 주문별 지금 도면 목록(blocks[id].dkeys)을 화면 카드 key 와 견준다(bound.liveSeen — parts-sync.js 가 부른다).
 *    신호를 못 받은 태블릿(와이파이 끊김)도 30초 받아 오기에서 같은 길로 맞춘다. 다르면 flow.js 의 bound.flowReload 로 화면을 다시 받는다
 *    (창 · 크게 보기가 열려 있으면 닫힐 때까지 미룬다 — flow.js single). 주문마다 마지막으로 처리한 목록을 기억해 같은 목록으로는 다시 안 받는다
 *    (공장으로 거른 화면은 카드 수가 목록보다 적을 수 있어, 화면 key 가 목록에 없을 때 · 목록이 바뀐 때만 다시 받는다).
 * ③ "방금 도면 바뀜": 새로 생긴 도면 카드에 표를 달고, 그 카드의 [data-pp-open](크게 보기)을 누르면 지운다. 기기마다 따로 —
 *    localStorage(읽기 · 쓰기 모두 try/catch, 며칠 지난 것은 저절로 버린다). 서버가 그리는 "도면 바뀜" 빨간 표(change_tag)와는 따로다.
 * 셸 조각 교체로 다시 실행된다 — 화면마다 한 번(window.__FOMS_PROD_PARTS_BOUND.live = 지금 화면), 소켓 · 문서 리스너는 한 번만 단다. */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.live === root) { return; }
  bound.live = root;
  bound.liveMissed = false; // 화면을 다시 받지 못했다(flow.js) — 다음 받아 오기 때 다시 받는다

  var STORE_KEY = 'foms.prod.drawingFresh.v1';
  var KEEP_MS = 3 * 24 * 3600 * 1000; // 며칠 지난 표는 저절로 버린다
  var ORDER_KEY = '@order'; // '도면 없음' 카드의 약속 key
  var RETRY_MS = 700;
  var RETRY_MAX = 6;
  var SOCKET_WAIT_MS = 1000;
  var SOCKET_WAIT_MAX = 40;
  var seen = {}; // 주문 id → 지금까지 본 도면 key 목록(JSON 글) — 바뀌었는지 가리는 기준
  var handled = {}; // 주문 id → 화면을 다시 받으려고 한 도면 key 목록(JSON 글) — 같은 목록으로 되풀이하지 않는다
  var heldSeen = {}; // 주문 id → 앞서 본 보류 글

  function T(s) { var L = window.FomsProdLang; return L && L.t ? L.t(s) : String(s); }
  function toArr(list) { return [].slice.call(list || []); }
  function attr(n, k) { return (n && n.getAttribute(k)) || ''; }

  // ── 기기 저장(localStorage) — 전부 try/catch, 못 읽으면 빈 값 ──
  function readStore() {
    try {
      var raw = window.localStorage.getItem(STORE_KEY);
      var data = raw ? JSON.parse(raw) : {};
      return data && typeof data === 'object' && !Array.isArray(data) ? data : {};
    } catch (e) { return {}; }
  }
  function writeStore(data) {
    try { window.localStorage.setItem(STORE_KEY, JSON.stringify(data)); } catch (e) { /* 못 쓰면 이번 화면에서만 */ }
  }
  function freshStore() { // 며칠 지난 줄을 버린 표 목록
    var data = readStore();
    var now = Date.now();
    var kept = {};
    var dropped = false;
    Object.keys(data).forEach(function (k) {
      if (typeof data[k] === 'number' && now - data[k] < KEEP_MS) { kept[k] = data[k]; } else { dropped = true; }
    });
    if (dropped) { writeStore(kept); }
    return kept;
  }
  function entryKey(oid, key) { return String(oid) + '|' + String(key); }
  function remember(oid, keys) {
    var data = freshStore();
    var now = Date.now();
    keys.forEach(function (k) { if (k && k !== ORDER_KEY) { data[entryKey(oid, k)] = now; } });
    writeStore(data);
  }

  // ── 화면 카드 ──
  function cardsOf(oid) {
    return toArr(root.querySelectorAll('[data-pp-card], [data-pp-away], [data-pp-elsewhere]')).filter(function (c) { return attr(c, 'data-order-id') === String(oid); });
  }
  function onScreen(oid) {
    return cardsOf(oid).length > 0 || toArr(root.querySelectorAll('[data-pp-orders]')).some(function (n) {
      return attr(n, 'data-pp-orders').split(' ').indexOf(String(oid)) >= 0;
    });
  }
  function sigOf(keys) { return JSON.stringify(keys.slice().sort()); }

  // 표 달기 — 저장된 줄에 맞는 카드(보이는 판 카드만 · 크게 보기가 있는 카드)에. 이미 달린 카드는 건너뛴다(다시 불러도 같은 결과)
  function paint() {
    var data = freshStore();
    Object.keys(data).forEach(function (k) {
      var at = k.indexOf('|');
      var oid = k.slice(0, at);
      var key = k.slice(at + 1);
      cardsOf(oid).forEach(function (card) {
        if (attr(card, 'data-key') !== key || card.hasAttribute('data-pp-elsewhere') || card.querySelector('[data-pp-fresh]')) { return; }
        if (!card.querySelector('[data-pp-open]')) { return; }
        var badge = document.createElement('p');
        badge.className = 'pp-fresh';
        badge.setAttribute('data-pp-fresh', '1');
        badge.textContent = T('방금 도면 바뀜');
        var due = card.querySelector('.pp-duerow');
        if (due) { card.insertBefore(badge, due); } else { card.appendChild(badge); }
      });
    });
  }
  var paintTimer = 0;
  function paintSoon() {
    if (paintTimer) { return; }
    paintTimer = window.setTimeout(function () { paintTimer = 0; paint(); }, 60);
  }

  // ── 받아 온 도면 목록 ↔ 화면 카드 ──
  function check(oid, dkeys) {
    var cards = cardsOf(oid);
    var keys = cards.map(function (c) { return attr(c, 'data-key'); });
    var shown = keys.filter(function (k) { return k && k !== ORDER_KEY; });
    var sig = sigOf(dkeys);
    var before = seen[oid]; // 이 화면이 앞서 본 목록(JSON 글) — 처음이면 없다
    seen[oid] = sig;
    var missing = shown.some(function (k) { return dkeys.indexOf(k) < 0; }); // 화면에 있는데 목록에 없는 장(바뀌어 빠진 도면)
    var noneNow = keys.indexOf(ORDER_KEY) >= 0 && dkeys.length > 0; // '도면 없음' 카드인데 도면이 생겼다
    var listChanged = before !== undefined && before !== sig;
    if (!(missing || noneNow || listChanged) || handled[oid] === sig) { return false; }
    if (!bound.flowReload) { return false; } // 다시 받는 길이 없는 화면(PC · 폰)은 30초 받아 오기가 하던 대로
    handled[oid] = sig;
    var old = before !== undefined ? JSON.parse(before) : shown;
    remember(oid, dkeys.filter(function (k) { return old.indexOf(k) < 0; }));
    return true;
  }
  // 보류를 걸거나 풀면 카드의 표가 달라져야 하니 화면을 다시 받는다. 서버는 주문 보류 스위치가 켜졌을 때만 hold 를 준다.
  function holdChanged(oid, now) {
    var cards = cardsOf(oid);
    if (typeof now !== 'string' || !cards.length || !bound.flowReload || heldSeen[oid] === now) { return false; }
    heldSeen[oid] = now; // 다시 받아도 표가 그대로인 카드(남의 공장 카드)가 되풀이해 받지 않게
    return cards.some(function (c) { return !c.hasAttribute('data-pp-elsewhere') && attr(c, 'data-pp-hold') !== now; });
  }
  // parts-sync.js 가 응답마다 부른다 — blocks: {주문 id: {dkeys: [...], hold: '보류/까닭'}}
  bound.liveSeen = function (blocks) {
    if (bound.live !== root || !document.contains(root)) { return; }
    var reload = bound.liveMissed;
    bound.liveMissed = false;
    Object.keys(blocks || {}).forEach(function (oid) {
      var list = (blocks[oid] || {}).dkeys;
      if (Array.isArray(list) && check(oid, list)) { reload = true; }
      if (holdChanged(oid, (blocks[oid] || {}).hold)) { reload = true; }
    });
    if (reload && bound.flowReload) { bound.flowReload(); }
    paintSoon();
  };

  // ── 서버 신호 → 지금 한 번 받아 오기(돌고 있으면 잠깐 뒤 다시 · 숨은 탭이면 다시 보일 때) ──
  var waiting = false;
  function kick(tries) {
    if (!bound.syncTick) { return; }
    if (bound.syncTick() !== false) { waiting = false; return; }
    if (document.visibilityState !== 'visible') { waiting = true; return; }
    if (tries < RETRY_MAX) { window.setTimeout(function () { kick(tries + 1); }, RETRY_MS); }
  }
  bound.liveSignal = function (oid) {
    if (bound.live !== root || !document.contains(root) || !onScreen(oid)) { return; }
    kick(0);
  };

  function bindSocket(tries) {
    var sock = typeof window.getAppSocket === 'function' ? window.getAppSocket() : window.__appSocket;
    if (!sock || typeof sock.on !== 'function') {
      if (tries < SOCKET_WAIT_MAX) { window.setTimeout(function () { bindSocket(tries + 1); }, SOCKET_WAIT_MS); }
      return;
    }
    if (sock.__fomsProdLive) { if (sock.connected) { joinFloor(sock); } return; }
    sock.__fomsProdLive = true;
    sock.on('connect', function () { joinFloor(sock); }); // 다시 연결될 때마다 방에 다시 든다
    sock.on('production_drawing_changed', function (msg) {
      var oid = msg && Number(msg.order_id);
      if (oid > 0 && bound.liveSignal) { bound.liveSignal(String(oid)); }
    });
    if (sock.connected) { joinFloor(sock); }
  }
  function joinFloor(sock) {
    try { sock.emit('join_production_floor'); } catch (e) { /* 못 들면 30초 받아 오기가 맞춘다 */ }
  }
  if (!bound.liveSocketBound) { bound.liveSocketBound = true; bindSocket(0); }
  else if (typeof window.getAppSocket === 'function') { bindSocket(SOCKET_WAIT_MAX); } // 셸 교체로 다시 실행 — 이미 달았으면 방만 다시 확인

  // ── 문서에 한 번만: 크게 보기를 누르면 그 카드 표를 지운다 · 다시 보일 때 못 받은 신호 따라잡기 ──
  if (!bound.liveDocBound) {
    bound.liveDocBound = true;
    document.addEventListener('foms:prod-flow-missed', function () { bound.liveMissed = true; });
    document.addEventListener('click', function (e) {
      var t = e.target;
      var open = t && typeof t.closest === 'function' ? t.closest('[data-pp-open]') : null;
      var card = open ? open.closest('[data-pp-card]') : null;
      if (!card || !card.querySelector('[data-pp-fresh]')) { return; }
      var data = freshStore();
      delete data[entryKey(attr(card, 'data-order-id'), attr(card, 'data-key'))];
      writeStore(data);
      toArr(card.querySelectorAll('[data-pp-fresh]')).forEach(function (b) { b.parentNode.removeChild(b); });
    }, true);
    document.addEventListener('visibilitychange', function () {
      if (document.visibilityState === 'visible' && waiting && bound.syncTick) { waiting = false; bound.syncTick(); }
    });
  }

  // 화면이 다시 그려질 때마다(다시 받은 판 · 카드 고치기) 표를 다시 단다 — 이미 단 카드는 건드리지 않아 되돌아 불리지 않는다
  if (typeof MutationObserver === 'function') {
    new MutationObserver(paintSoon).observe(root, { childList: true, subtree: true });
  }
  paint();
})();
