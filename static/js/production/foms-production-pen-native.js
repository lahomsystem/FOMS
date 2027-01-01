/* 공장 태블릿 앱 다리(proto 1) — 앱이 펜을 받아 그린 획을 웹 기록으로 넣는다. 약속 정본 android/foms-tablet/BRIDGE.md(바꿀 때는 앱과 한 PR).
 * 보기 JS(foms-production-parts-viewer.js)가 window.FomsTabletApp.proto === 1 일 때만 화면을 열 때 받는다(앱 진단 요약을 쓰기 화면 전에도 받게) — 크롬은 이 파일을 안 받는다.
 * pen-ink.js create 를 감싸 판마다 붙는다: 쓰는 판이 열리면 open · 자리가 바뀌면 rect · 도구 tool · 저장 중이나 묻는 줄 lock · 닫으면 close.
 * 앱이 ready 로 답하기 전에는 hello 말고 아무것도 보내지 않는다(지금 웹 펜 그대로).
 * stroke = 지금 펜 길(startObj → addPoint(화면 1px 거르기 · 한 선 한도) → 콕 찍은 점)과 똑같은 기록을 넣고 SVG 를 붙여 화면에 그려진 다음 프레임에 ack.
 * feed = 화살표 · 지우개 · 글은 지금 down · move · up 그대로(무대에 펜 사건으로 보낸다 — pen-live.js 의 적중 끄기도 같이 돈다).
 * 앱이 펜을 맡은 동안(ready · open · lock 아님) 웹에 오는 펜 사건(쓰는 층 밖에서 닿은 펜)은 닿음 문에서 버린다 — 앱과 웹이 따로 긋지 않게.
 * 돋보기 칸(pen-mag.js, 12-16)이 켜지면 open 을 다시 보낸다: rect = clip = 칸 상자 · base = 틀 크기 · 굵기 ÷배율. 앱 점에는 틀 자리(fx, fy)를 더하고,
 * feed 는 칸으로 보낸다. 칸이 켜진 동안 웹 펜은 버리지 않는다(칸 밖 도면 쪽에서는 틀을 끈다). 끄면 원래 open 으로 돌아간다. */
(function () {
  'use strict';
  var app = window.FomsTabletApp;
  if (!app || app.proto !== 1 || window.FomsPenNative) { return; }

  var PROTO = 1;
  var FEED_ID = 9001; // feed 사건의 pointerId(진짜 펜 번호와 안 겹치게)
  var KEEP_IDS = 64; // 받은 stroke 번호 — 같은 번호가 다시 오면 넣지 않고 ack 만
  var KEY_RE = /^[a-z]{1,8}$/;
  var STR_RE = /^[a-z0-9_.-]{1,24}$/; // pen_log.py 와 같은 규칙(키 40 · 수 목록 64 · 한 번에 1~20획)
  // 앱 펜 문턱(앱 0.3.8+ 가 open 의 gate 로 받는다, 옛 앱은 모르는 칸이라 무시). 값을 바꾸면 앱을 다시 깔지 않아도 된다.
  // revive_px = 힘이 빠졌다 다시 누를 때 이 칸 안이면 잇고, 넘으면 끊는다(12-17 0). 12-19 10: 손날 반만 댄 끊김은 3~5칸, 12-17 엉뚱한 선은 수백 칸.
  // stitch_ms · stitch_px = 기기가 끊은 펜 조각 이어 붙이기(앱 0.4.0+, 0=끔). 12-19 올도큐브에서 잼: 끊긴 조각 100ms·55px 안, 따로 쓴 획 145ms 이상.
  // 12-19 밤 끔: 0.1초·60px 안에 다시 댄 보통 글씨(뗀 시간 11~100ms, 거리 7~45px)까지 한 획으로 붙였다. 펜 HOVER(앱 0.4.1)로 진짜 뗌을 가른 뒤 다시 켠다.
  var GATE = { on: 0.09, off: 0.09, confirm: 0.2, revive_px: 10, stitch_ms: 0, stitch_px: 0 };
  var st = { ready: false, app: '', cur: null, feeding: false, raf: 0 };

  function r1(v) { return Math.round(v * 10) / 10; }
  function post(m) {
    var n = window.FomsTabletNative;
    if (!n || typeof n.postMessage !== 'function') { return; }
    try { n.postMessage(JSON.stringify(m)); } catch (e) { /* 앱이 없어도 웹은 그대로 */ }
  }

  // ── 지금 판 모습 ──
  function locked(c) {
    var s = c.x.s;
    if (!s.enabled || s.dead) { return true; }
    var v = c.x.stage;
    while (v && !(v.hasAttribute && v.hasAttribute('data-pp-viewer'))) { v = v.parentNode; }
    var ask = v && v.querySelector ? v.querySelector('[data-pp-pask]') : null;
    return !!(ask && !ask.hidden); // 묻는 줄(저장 안 하고 닫을까요?)
  }
  // 긴급 알림이나 '이동할까요?' 창이 도면을 덮으면 앱이 펜을 놓아야 그 단추가 눌린다. 창이 뜰 때 쓰던 획은 버리지 않는다(stroke 는 locked 만 본다)
  function covered() { return !!document.querySelector('#foms-urgent-alert, .foms-floor-leave'); }
  function rectOf(c) {
    var r = c.x.s.svg.getBoundingClientRect();
    return { x: r1(r.left), y: r1(r.top), w: r1(r.width), h: r1(r.height) };
  }
  function clipOf(c) { // 12-16 확대하면 svg 가 그림 칸(overflow 숨김) 밖 위 메뉴까지 덮는다 — 펜은 보이는 칸 안에서만(앱 0.3.7+, 옛 앱은 무시)
    var a = c.x.s.svg.getBoundingClientRect(), b = c.x.stage.getBoundingClientRect();
    var x = Math.max(a.left, b.left), y = Math.max(a.top, b.top);
    return { x: r1(x), y: r1(y), w: r1(Math.max(0, Math.min(a.right, b.right) - x)), h: r1(Math.max(0, Math.min(a.bottom, b.bottom) - y)) };
  }
  function dpr() { return Number(window.devicePixelRatio) || 1; }
  function mag() { var M = window.FomsPenMag; return M && typeof M.view === 'function' ? M.view() : null; } // 돋보기 칸 자리(꺼져 있으면 null)
  function toolOf(c) { // 앱 젖은 선 모양 — 형광펜 · 화이트는 pen-ink.js 꼴 그대로(startObj). 화이트 붓 = 흰 펜, 네모 = 화살표처럼 feed(앱은 두 이름을 모른다)
    var s = c.x.s;
    var o = s.tool === 'marker' || s.tool === 'white' ? c.x.startObj([0, 0]) : null;
    var w = o && o.strokeWidth ? o.strokeWidth : s.width;
    if (mag()) { w = window.FomsPenMag.width(w); } // 칸에서 쓰면 굵기 ÷배율
    var t = s.tool === 'white' ? (o.type === 'rect' ? 'arrow' : 'pen') : s.tool;
    return { tool: t === 'erase' ? 'eraser' : t, color: o ? o.stroke || o.fill : s.color, width: w, alpha: o ? o.opacity || 1 : 1 };
  }
  function opened(c) {
    var s = c.x.s;
    var m = toolOf(c);
    var v = mag();
    c.open = true;
    c.lock = false;
    c.rect = JSON.stringify([rectOf(c), clipOf(c)]);
    c.tool = JSON.stringify(m);
    c.mk = v ? JSON.stringify(v) : '';
    var r = v ? v.rect : rectOf(c);
    post({ t: 'open', rect: r, clip: v ? v.rect : clipOf(c), dpr: dpr(), base_w: v ? v.fw : s.base.w, base_h: v ? v.fh : s.base.h, tool: m.tool, color: m.color, width: m.width, alpha: m.alpha, gate: GATE });
  }
  function sync(c) { // 바뀐 것만 보낸다
    var s = c.x.s;
    if (!st.ready || st.cur !== c || s.dead || !s.svg) { return; }
    if (!c.open) { if (!s.enabled) { return; } opened(c); }
    var v = mag();
    if ((v ? JSON.stringify(v) : '') !== c.mk) { opened(c); } // 돋보기 켜고 끄기 · 틀 · 배율 · 칸 크기가 바뀜 — 앱이 받는 자리를 통째로 다시
    var lk = locked(c) || covered();
    if (lk !== c.lock) { c.lock = lk; post({ t: 'lock', on: lk }); }
    var r = JSON.stringify([rectOf(c), clipOf(c)]);
    if (!v && r !== c.rect) { c.rect = r; post({ t: 'rect', rect: rectOf(c), clip: clipOf(c), dpr: dpr() }); }
    var m = toolOf(c);
    var tk = JSON.stringify(m);
    if (tk !== c.tool) { c.tool = tk; post({ t: 'tool', tool: m.tool, color: m.color, width: m.width, alpha: m.alpha }); }
  }
  function loop() { // 확대 · 이동 · 창 크기 · 묻는 줄 — 프레임마다 견줘 바뀔 때만
    st.raf = 0;
    if (!st.ready || !st.cur) { return; }
    sync(st.cur);
    if (typeof window.requestAnimationFrame === 'function') { st.raf = window.requestAnimationFrame(loop); }
  }
  function run() { if (!st.raf) { loop(); } }

  // ── 앱 → 웹 ──
  function cleanPts(list, base) {
    var out = [];
    for (var i = 0; i < list.length; i += 1) {
      var p = list[i];
      if (!p || !isFinite(p[0]) || !isFinite(p[1])) { continue; }
      out.push([r1(Math.max(0, Math.min(base.w, Number(p[0])))), r1(Math.max(0, Math.min(base.h, Number(p[1]))))]);
    }
    return out;
  }
  function stroke(c, m) {
    var x = c.x;
    var s = x.s;
    if (typeof m.id !== 'number' || m.id % 1 !== 0 || !Array.isArray(m.pts)) { return; }
    if (c.seen.indexOf(m.id) >= 0) { post({ t: 'ack', id: m.id }); return; }
    if (!c.open || !s.svg || locked(c)) { return; } // 저장 중 · 묻는 줄 — 넣지 않고 ack 도 안 한다(앱이 1초 뒤 지우고 diag 에 적는다)
    var v = mag();
    var pts = v ? cleanPts(m.pts, { w: v.fw, h: v.fh }).map(function (p) { return [r1(p[0] + v.fx), r1(p[1] + v.fy)]; }) : cleanPts(m.pts, s.base); // 칸 좌표 → 그림 좌표
    if (!pts.length) { return; }
    c.ink.commitText();
    if (x.full()) { return; } // 300개 — 한도 글은 pen.js onLimit
    x.push();
    var keep = s.tool;
    if (keep !== 'marker' && !(keep === 'white' && s.wmode !== 'rect')) { s.tool = 'pen'; } // 형광펜 · 화이트 붓은 그 꼴 그대로
    var a = { obj: x.startObj(pts[0]) };
    s.tool = keep;
    if (v) { a.obj.strokeWidth = window.FomsPenMag.width(a.obj.strokeWidth); }
    var r = s.svg.getBoundingClientRect();
    // 앱 점은 이미 다듬어 왔다 — 화면 1px 로 거르면 작은 글자 점이 열에 아홉 빠져 뗄 때 모양이 바뀐다(12-15). 기기 1/4px 안쪽만 거른다
    var webPx = s.base.w / (r.width || 1);
    var penPx = v ? v.fw / (v.rect.w || 1) : webPx; // 칸에서 쓴 점은 칸 1px 기준
    s.px = penPx / ((window.devicePixelRatio || 1) * 4);
    var from = s.objs.length;
    s.objs.push(a.obj);
    for (var i = 1; i < pts.length; i += 1) { x.addPoint(a, pts[i]); }
    s.px = webPx; // 웹 펜 거르기 값은 그대로 둔다
    var o = a.obj;
    if (o.points.length === 2) { o.points.push(r1(o.points[0] + 0.5), r1(o.points[1] + 0.5)); } // 콕 찍은 점
    if (s.svg.children.length === from) { // 그 앞 SVG 가 그대로면 새 것만 붙인다(pen-live.js end 와 같은 길)
      for (var k = from; k < s.objs.length; k += 1) { s.lastG = s.svg.appendChild(x.draw(s.objs[k], k)); }
      x.changed();
    } else { x.paint(); }
    c.seen.push(m.id);
    if (c.seen.length > KEEP_IDS) { c.seen.shift(); }
    ackAfterPaint(m.id);
  }
  // 붙인 SVG 가 화면에 실제로 그려진 다음 프레임에 ack — 바로 보내면 앱이 젖은 선을 먼저 지워 글자가 한 번 깜빡였다(12-14 운영 태블릿)
  function ackAfterPaint(id) {
    var raf = window.requestAnimationFrame;
    if (typeof raf !== 'function') { post({ t: 'ack', id: id }); return; }
    raf(function () { raf(function () { post({ t: 'ack', id: id }); }); });
  }
  function feed(c, m) {
    var type = { down: 'pointerdown', move: 'pointermove', up: 'pointerup' }[m.kind];
    if (!type || !isFinite(m.x) || !isFinite(m.y)) { return; }
    var on = type !== 'pointerup';
    var init = { bubbles: true, cancelable: true, pointerId: FEED_ID, pointerType: 'pen', isPrimary: true, clientX: Number(m.x), clientY: Number(m.y),
      button: type === 'pointermove' ? -1 : 0, buttons: on ? 1 : 0, pressure: on ? 0.5 : 0 };
    var E = window.PointerEvent;
    st.feeding = true;
    try {
      if (mag()) { window.FomsPenMag.feed(type, init); } else if (typeof E === 'function' && c.x.stage.dispatchEvent) { c.x.stage.dispatchEvent(new E(type, init)); } // 칸이 켜져 있으면 칸 화면 좌표
    } catch (e) { /* 한 사건을 못 넘겨도 다음 사건은 받는다 */ } finally { st.feeding = false; }
  }
  function cleanVal(v) {
    if (typeof v === 'boolean') { return v ? 1 : 0; }
    if (typeof v === 'number') { return isFinite(v) && Math.abs(v) <= 1e6 ? v : null; }
    if (typeof v === 'string') { return STR_RE.test(v) ? v : null; }
    if (!Array.isArray(v) || v.length > 64) { return null; }
    for (var i = 0; i < v.length; i += 1) { if (typeof v[i] !== 'number' || !isFinite(v[i]) || Math.abs(v[i]) > 1e6) { return null; } }
    return v;
  }
  function cleanMap(o) { // 규칙에 안 맞는 칸은 뺀다(서버는 한 칸만 틀려도 통째로 400)
    if (!o || typeof o !== 'object' || Array.isArray(o)) { return null; }
    var out = {};
    var n = 0;
    Object.keys(o).forEach(function (k) {
      var v = KEY_RE.test(k) && n < 40 ? cleanVal(o[k]) : null;
      if (v !== null) { out[k] = v; n += 1; }
    });
    return n ? out : null;
  }
  function diag(m) { // 앱 진단 요약 → 펜 진단 로그. 사장님이 직접 받기로 한 것이라 pen-touch.js LOG 날짜 창과 상관없이 보낸다(앱일 때만). 20획씩, 400 이어도 조용히 버린다
    if (!Array.isArray(m.strokes)) { return; }
    var list = m.strokes.map(cleanMap).filter(Boolean);
    var dev = { src: 'app' };
    if (typeof st.app === 'string' && STR_RE.test(st.app)) { dev.app = st.app; }
    var h = { 'Content-Type': 'application/json', Accept: 'application/json' };
    if (typeof window.fomsCsrfToken === 'function') { h['X-CSRFToken'] = window.fomsCsrfToken(); }
    var call = window.fomsMutationFetch || window.fetch;
    for (var i = 0; i < list.length; i += 20) {
      var body = JSON.stringify({ dev: dev, strokes: list.slice(i, i + 20) });
      try { Promise.resolve(call('/api/production/pen-log', { method: 'POST', credentials: 'same-origin', headers: h, body: body })).catch(function () {}); } catch (e) { /* 진단일 뿐 */ }
    }
  }
  function rec(m) { // 펜 녹화 띠(pen-rec.js, 12-20) — 앱이 rec 를 알릴 때 처음 한 번 받아 오고, rec 글은 post 와 함께 넘긴다
    var R = window.FomsPenRec;
    var b = document.querySelector('[data-pp-pen-rec]');
    if (R) { R.recv(m, post); return; }
    if (st.recLoad || !b) { return; }
    st.recLoad = document.createElement('script');
    st.recLoad.src = b.getAttribute('data-pp-pen-rec');
    st.recLoad.onload = function () { if (window.FomsPenRec) { window.FomsPenRec.recv(m, post); } };
    document.head.appendChild(st.recLoad);
  }
  function recv(m) {
    if (typeof m === 'string') { try { m = JSON.parse(m); } catch (e) { return; } }
    if (!m || typeof m !== 'object') { return; }
    if (m.t === 'ready') {
      if (m.proto !== PROTO) { return; }
      st.ready = true;
      st.app = m.app;
      if (m.rec) { rec(m); }
      if (st.cur) { sync(st.cur); run(); }
      return;
    }
    if (m.t === 'rec') { rec(m); return; } // 쓰기 화면이 안 열려 있어도(close 뒤에도)
    if (m.t === 'diag') { diag(m); return; } // 쓰기 화면이 안 열려 있어도(앱 진단 화면)
    if (!st.ready) { return; }
    var c = st.cur;
    if (!c) { return; }
    if (m.t === 'stroke') { stroke(c, m); } else if (m.t === 'feed' && c.open) { feed(c, m); }
  }

  // ── 앱이 펜을 맡은 동안 웹 펜 사건은 닿음 문에서 버린다(feed 로 보낸 사건만 통과) ──
  function taken(e) { var c = st.cur; return !!(e && e.pointerType === 'pen' && !st.feeding && st.ready && c && c.open && !locked(c) && !mag()); }
  function gate(T) {
    if (!T || typeof T.down !== 'function' || typeof T.move !== 'function' || T.down.native) { return T; }
    var tDown = T.down;
    var tMove = T.move;
    T.down = function (e, a) { return taken(e) ? 'no' : tDown(e, a); };
    T.move = function (e, a) { return taken(e) && !(a && a.id === e.pointerId) ? 'ok' : tMove(e, a); };
    T.down.native = true;
    return T;
  }

  // ── 판마다 붙기 ──
  function attach(ink) {
    var c = { ink: ink, x: ink.native(), open: false, lock: false, rect: '', tool: '', mk: '', seen: [] };
    var en = ink.enable;
    var set = ink.set;
    var des = ink.destroy;
    ink.enable = function (yes) { en(yes); sync(c); run(); };
    ink.set = function (k, v) { set(k, v); sync(c); };
    ink.destroy = function () {
      if (c.open && st.ready) { post({ t: 'close' }); }
      c.open = false;
      if (st.cur === c) { st.cur = null; }
      des();
    };
    st.cur = c;
    run();
    return ink;
  }
  function hook(lib) { // pen-ink.js create 를 감싼다
    var make = lib && lib.create;
    if (typeof make === 'function' && !make.native) {
      lib.create = function (opts) { var ink = make(opts); return ink && typeof ink.native === 'function' ? attach(ink) : ink; };
      lib.create.native = true;
    }
    return lib;
  }
  function when(name, wrap) { // 화면을 열 때 받으면 쓰기 JS 는 [기록 쓰기] 때 온다 — 들어오는 순간 감싼다
    var v = wrap(window[name]);
    if (v) { return; }
    try { Object.defineProperty(window, name, { configurable: true, enumerable: true, get: function () { return v; }, set: function (n) { v = wrap(n); } }); } catch (e) { /* 못 걸면 앱 획만 못 받는다 */ }
  }
  when('FomsPenInk', hook);
  when('FomsPenTouch', gate);
  app.recv = function (m) { try { recv(m); } catch (e) { /* 앱이 부른 자리로 오류를 던지지 않는다 */ } };
  window.FomsPenNative = {
    state: function () { var c = st.cur; return { ready: st.ready, open: !!(c && c.open), lock: !!(c && c.lock), objs: c ? c.ink.objects() : null }; }
  };
  post({ t: 'hello', proto: PROTO });
})();
