/* 생산 도면 펜 기록 — 쓰는 동안 그리기(살아 있는 선) · 지연 숫자. 설계서 docs/specs/2026-11-28-production-pen-record_SPEC.md §7.
 * 사장님 말(11-29 운영 태블릿): "펜으로 쓸때 딜레이가 있다". 잰 까닭(크롬 CPU 4배 늦춤 트레이스 · 원장 'pen-latency'):
 *   옛 길은 펜 사건마다 그 선의 SVG polyline 둘(굵은 투명 손잡이 · 보이는 선) points 를 통째로 다시 지었다 — 브라우저가 사건마다
 *   그 손잡이 선을 적중 검사하고(선이 길수록 늘어 사건당 수 ms), 선 상자 아래 큰 도면 그림 칸까지 다시 래스터했다.
 *   닿는 순간에는 되돌리기 사본(JSON 전체) · 모든 선 다시 그리기 · 단추 상태(JSON 전체 비교)라 선이 많으면 첫 점이 늦었다.
 * 새 길: 쓰는 동안은 쓰는 층 위 캔버스 한 장(화면 px — 확대 transform 을 안 따라간다)에 새 조각만 덧그린다(되면 저지연
 *   desynchronized). SVG 는 펜을 뗄 때 한 번, 새로 생긴 것만 붙인다(기록 값 · 저장 PNG · 되돌리기는 pen-ink.js 가 옛 길 그대로).
 *   예측 점(getPredictedEvents)은 화면에만 — 다음 사건에 지운다(값에 안 들어간다). 캔버스가 맨 위 적중 대상이라 아래 손잡이 선
 *   적중 검사를 건너뛰고, 저지연 캔버스면 크롬이 펜을 뗄 때까지 프레임 맞춤을 푼다. 지우개 획일 때만 적중에서 빠진다(선을 찾게).
 * pen-ink.js create() 가 판마다 create(stage, s, fn) — s = 판 상태(objs · svg · base · active), fn = {draw, paint, changed, head}.
 * window.FomsPenStat.line() = ?pendebug=1 진단 띠 한 줄(띠는 다른 파일 몫 — 서버로 안 보낸다). */
(function () {
  'use strict';
  if (window.FomsPenLive) { return; }
  var W = window;
  var LONG = 33.4; // 이 ms 보다 긴 프레임 사이 = 한 프레임 이상 놓침
  var proto = W.PointerEvent && W.PointerEvent.prototype;
  var stat = { cur: null, last: null, desync: null, why: '', gpu: null, pred: proto && 'getPredictedEvents' in proto ? 0 : -1, raw: 'onpointerrawupdate' in W };

  function now() { return W.performance && W.performance.now ? W.performance.now() : Date.now(); }
  function fix(v) { return (Math.round(v * 10) / 10).toFixed(1); }
  function gpu() { // 저지연 캔버스는 GPU 로 그릴 때만 — 소프트웨어 GL(SwiftShader 등)에서는 사건마다 수십 ms 라 더 늦다(로컬 실측). 문서에 한 번
    if (stat.gpu !== null) { return stat.gpu; }
    try {
      var gl = document.createElement('canvas').getContext('webgl');
      var ext = gl && gl.getExtension('WEBGL_debug_renderer_info');
      var name = gl ? String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER) || '') : 'none';
      var lose = gl && gl.getExtension('WEBGL_lose_context');
      if (lose) { lose.loseContext(); }
      stat.gpu = !!gl && !/swiftshader|llvmpipe|software|basic render/i.test(name);
    } catch (e) { stat.gpu = false; }
    if (!stat.gpu) { stat.why = 'GPU 없음'; }
    return stat.gpu;
  }
  function line() { // 지금 쓰는 획(없으면 마지막 획) — 사건 수 · 점 · 처리 · 대기 · 긴 프레임 · 길
    var t = stat.cur || stat.last;
    var head = '펜 지연';
    if (!t || !t.n) { head += ' · 아직 안 씀'; } else {
      var sec = Math.max(100, t.at - t.start) / 1000;
      head += ' · 사건 ' + Math.round(t.n / sec) + '/초 · 점 ' + fix(t.pts / t.n) + '/사건 · 처리 평균 ' + fix(t.sum / t.n) + ' · 최대 ' + fix(t.max) +
        'ms · 대기 평균 ' + fix(t.wait / t.n) + 'ms · 긴 프레임 ' + t.long + ' · 닿는 순간 ' + fix(t.down) + 'ms';
    }
    return head + ' · 저지연 캔버스 ' + (stat.desync === null ? '?' : stat.desync ? '됨' : '안 됨' + (stat.why ? '(' + stat.why + ')' : '')) + ' · 예측 점 ' +
      (stat.pred > 0 ? '됨' : stat.pred === 0 ? '안 옴' : '없음') + ' · rawupdate ' + (stat.raw ? '있음' : '없음');
  }

  function create(stage, s, fn) {
    var c = null;
    var g = null;
    var off = null; // 예측 점을 지울 때 되살릴 진짜 선(화면 밖 같은 크기)
    var og = null;
    var cur = null; // {obj, done(그린 값 개수), map, w, tail(예측 점 상자)}
    var raf = 0;
    var lastT = 0;
    var t0 = 0;
    var td = 0;
    var on = {};

    function ctx2d(el, fast) {
      var x = null;
      try { x = fast ? el.getContext('2d', { desynchronized: true }) : null; } catch (e) { x = null; }
      return x || (el.getContext ? el.getContext('2d') : null);
    }
    function place() { // 쓰는 층(SVG) 바로 위 맨 끝 — paint() 마다 불린다(판을 열 때 첫 획 전에 있게)
      if (c) { if (c.parentNode !== stage || c.nextSibling) { stage.appendChild(c); } return; }
      c = document.createElement('canvas');
      c.setAttribute('data-pp-live', '');
      c.setAttribute('aria-hidden', 'true');
      stage.appendChild(c);
      var st = c.style;
      if (st) {
        st.position = 'absolute'; st.left = '0'; st.top = '0'; st.width = '100%'; st.height = '100%'; st.opacity = '0';
        st.touchAction = 'none'; st.webkitTouchCallout = 'none'; st.userSelect = 'none';
      }
      g = ctx2d(c, !stat.why && gpu());
      var at = g && typeof g.getContextAttributes === 'function' ? g.getContextAttributes() : null;
      stat.desync = !!(at && at.desynchronized === true);
      fitSize(); // 판을 열 때 크기까지(닿는 순간 큰 캔버스를 새로 잡지 않게)
    }
    function fitSize() { // 캔버스 px = 보이는 px × 기기 배율(또렷하게) — 크기가 같으면 그대로(바꾸면 지워진다)
      var r = c.getBoundingClientRect();
      var k = W.devicePixelRatio || 1;
      sized(c, Math.max(1, Math.round(r.width * k)), Math.max(1, Math.round(r.height * k)));
      if (off) { sized(off, c.width, c.height); }
      return r;
    }
    function sized(el, w, h) { if (el.width !== w || el.height !== h) { el.width = w; el.height = h; } }
    function pen(x, o, w) { x.lineCap = 'round'; x.lineJoin = 'round'; x.strokeStyle = o.stroke; x.fillStyle = o.stroke; x.lineWidth = w; }
    function seg(x, pts, from) { // 값 from 부터 끝까지(앞 점 하나에서 이어서) — 점 하나면 콕 찍은 점
      var p = cur.map(pts[from - 2], pts[from - 1]);
      x.beginPath();
      x.moveTo(p[0], p[1]);
      if (from >= pts.length) { x.lineTo(p[0] + 0.01, p[1]); }
      for (var i = from; i + 1 < pts.length; i += 2) { p = cur.map(pts[i], pts[i + 1]); x.lineTo(p[0], p[1]); }
      x.stroke();
    }
    function both(pts, from) { seg(g, pts, from); if (cur.off) { seg(og, pts, from); } }
    function arrow(o) { // 화살표는 짧아서 프레임마다 통째로(캔버스만)
      g.clearRect(0, 0, c.width, c.height);
      seg(g, o.points.slice(0, 4), 2);
      var h = fn.head(o.points, o.strokeWidth);
      g.beginPath();
      for (var i = 0; i + 1 < h.length; i += 2) { var p = cur.map(h[i], h[i + 1]); g[i ? 'lineTo' : 'moveTo'](p[0], p[1]); }
      g.closePath();
      g.fill();
    }
    function untail() { // 지난 예측 점 자리를 진짜 선으로 되살린다
      var t = cur.tail;
      cur.tail = null;
      if (!t) { return; }
      g.clearRect(t[0], t[1], t[2], t[3]);
      g.drawImage(off, t[0], t[1], t[2], t[3], t[0], t[1], t[2], t[3]);
    }
    function predict(e, pts) { // 예측 점 — 화면에만(값 · SVG 에 안 들어간다). 처음 온 기기는 다음 획부터(진짜 선 사본이 획 처음부터 있어야 지운다)
      var list = e && typeof e.getPredictedEvents === 'function' ? e.getPredictedEvents() : [];
      if (list.length) { stat.pred = 1; }
      if (!list.length || !cur.off) { return; }
      var r = cur.rect;
      var p = cur.map(pts[pts.length - 2], pts[pts.length - 1]);
      var box = [p[0], p[1], p[0], p[1]];
      g.beginPath();
      g.moveTo(p[0], p[1]);
      for (var i = 0; i < list.length; i += 1) {
        var q = [(list[i].clientX - r.left) * cur.k, (list[i].clientY - r.top) * cur.k];
        g.lineTo(q[0], q[1]);
        box = [Math.min(box[0], q[0]), Math.min(box[1], q[1]), Math.max(box[2], q[0]), Math.max(box[3], q[1])];
      }
      g.stroke();
      var pad = cur.w / 2 + 2;
      var x0 = Math.max(0, Math.floor(box[0] - pad));
      var y0 = Math.max(0, Math.floor(box[1] - pad));
      cur.tail = [x0, y0, Math.max(1, Math.min(c.width, Math.ceil(box[2] + pad)) - x0), Math.max(1, Math.min(c.height, Math.ceil(box[3] + pad)) - y0)];
    }
    function tick(t) { // 쓰는 동안만 — 프레임 사이가 길면 긴 프레임
      if (!stat.cur) { raf = 0; return; }
      if (lastT && t - lastT > LONG) { stat.cur.long += 1; }
      lastT = t;
      raf = W.requestAnimationFrame(tick);
    }

    // 닿는 순간(pen-ink down — 새 기록 하나를 objs 에 넣은 뒤): 캔버스 크기 · 좌표 맞춤, 첫 점
    function begin(a) {
      var t = now();
      place();
      var r = fitSize();
      var k = c.width / (r.width || 1);
      var sv = s.svg.getBoundingClientRect();
      var sx = sv.width / s.base.w * k;
      var sy = sv.height / s.base.h * k;
      var ox = (sv.left - r.left) * k;
      var oy = (sv.top - r.top) * k;
      var o = a.obj;
      a.from = s.objs.length - 1;
      a.first = o;
      cur = { obj: o, done: 2, rect: r, k: k, w: o.strokeWidth * sx, tail: null, off: !!og && o.type === 'pen', map: function (x, y) { return [ox + x * sx, oy + y * sy]; } };
      [g, cur.off ? og : null].forEach(function (x) { if (x) { x.clearRect(0, 0, c.width, c.height); pen(x, o, cur.w); } });
      if (c.style) { c.style.opacity = String(o.opacity || 1); }
      if (o.type === 'arrow') { arrow(o); } else { both(o.points, 2); }
      stat.cur = { start: t, at: t, n: 0, sum: 0, max: 0, pts: 0, wait: 0, long: 0, down: 0 };
      lastT = 0;
      if (!raf && typeof W.requestAnimationFrame === 'function') { raf = W.requestAnimationFrame(tick); }
    }
    // 점을 더한 뒤(pen-ink move): 새 조각만. 한 선 한도로 이어 새 선이 생겼으면 앞 선 남은 조각부터
    function move(a, e) {
      if (!cur || !g) { return; }
      var o = a.obj;
      if (o.type === 'arrow') { arrow(o); return; }
      untail();
      if (o !== cur.obj) {
        if (cur.obj.points.length > cur.done) { both(cur.obj.points, cur.done); }
        cur.obj = o;
        cur.done = 2;
      }
      if (o.points.length > cur.done) { both(o.points, cur.done); cur.done = o.points.length; }
      predict(e, o.points);
    }
    // 뗀 순간(pen-ink up): 캔버스는 투명으로 숨기고(SVG 와 같은 프레임) 다음 닿을 때 지운다. 이번 획에 생긴 기록만 SVG 에 붙인다 —
    // 그 앞 SVG 가 그대로일 때만(짧은 화살표 버림 · 지우개 획은 옛 길 paint()).
    function end(a) {
      var t = stat.cur;
      if (t) { stat.last = t; stat.cur = null; }
      if (raf && typeof W.cancelAnimationFrame === 'function') { W.cancelAnimationFrame(raf); }
      raf = 0;
      if (cur && c && c.style) { c.style.opacity = '0'; } // 지우기는 다음 닿을 때(저지연 캔버스는 바로 지우면 SVG 가 뜨기 전 한 프레임 빈다)
      cur = null;
      var o = s.objs;
      if (a && a.first && o[a.from] === a.first && s.svg && s.svg.children.length === a.from) {
        for (var i = a.from; i < o.length; i += 1) { s.lastG = s.svg.appendChild(fn.draw(o[i], i)); }
        fn.changed();
      } else { fn.paint(); }
      if (stat.pred > 0 && !og && c) { off = document.createElement('canvas'); og = off.getContext ? off.getContext('2d') : null; fitSize(); } // 예측 점이 오는 기기 — 다음 획부터
      if (stat.desync && t && t.n >= 8 && (t.wait / t.n > 20 || t.long >= 3)) { // 저지연이 오히려 밀리면 다음 획부터 보통 캔버스(기기 확인 전 안전판)
        stat.why = '느려서 끔';
        if (c && c.parentNode) { c.parentNode.removeChild(c); }
        c = null;
        place();
      }
    }
    function destroy() {
      Object.keys(on).forEach(function (k) { stage.removeEventListener(k.split(':')[0], on[k], k.indexOf(':c') > 0); });
      cur = null;
      stat.cur = null;
      if (raf && typeof W.cancelAnimationFrame === 'function') { W.cancelAnimationFrame(raf); }
      raf = 0;
      if (c && c.parentNode) { c.parentNode.removeChild(c); }
      c = null;
      g = null;
      off = null;
      og = null;
    }

    // 재기 · 적중 — pen-ink 듣는 이보다 앞(capture) · 뒤(늦게 붙인 bubble). 지우개 획이면 캔버스를 적중에서 뺀다(elementFromPoint 가 선을 찾게)
    on['pointerdown:c'] = function () { td = now(); if (c && c.style) { c.style.pointerEvents = s.tool === 'erase' ? 'none' : ''; } };
    on.pointerdown = function () { if (stat.cur && stat.cur.start >= td) { stat.cur.down = now() - td; } };
    on['pointermove:c'] = function (e) { t0 = s.active && s.active.id === e.pointerId && cur ? now() : 0; };
    on.pointermove = function (e) {
      var t = stat.cur;
      if (!t0 || !t) { return; }
      var co = typeof e.getCoalescedEvents === 'function' ? e.getCoalescedEvents() : [];
      var h = now() - t0;
      t.n += 1;
      t.at = now();
      t.sum += h;
      t.max = Math.max(t.max, h);
      t.pts += co.length || 1;
      t.wait += Math.max(0, t0 - (co.length ? co[0].timeStamp : e.timeStamp || t0));
      t0 = 0;
    };
    on.pointerup = function () { if (c && c.style) { c.style.pointerEvents = ''; } };
    on.pointercancel = on.pointerup;
    Object.keys(on).forEach(function (k) { stage.addEventListener(k.split(':')[0], on[k], k.indexOf(':c') > 0); });
    return { place: place, begin: begin, move: move, end: end, destroy: destroy };
  }

  window.FomsPenLive = { create: create };
  window.FomsPenStat = { line: line };
})();
