/* 생산 도면 펜 기록 — 돋보기 쓰기 칸(12-16 시안 docs/design/mockups/tablet-pen-magnifier.html 2안 '오른쪽에 크게 쓰기').
 * 도면 위 점선 틀 자리를 오른쪽 칸에 2 · 3 · 4배로 크게 보이고, 칸에 크게 쓴 획은 도면에 작게 들어간다 — 굵기도 배율만큼 가늘게(사장님 답).
 * 화면을 열 때마다 꺼진 채로 열고 켤 때마다 3배 — 이 기기에 아무것도 적어 두지 않는다(사장님 답). pen-ink.js create 를 감싸 판마다 붙는다.
 * 칸에서 펜 · 형광펜 · 화이트 붓 · 지우개는 칸에서 바로, 화살표 · 텍스트 · 화이트 네모는 같은 그림 자리의 도면 쪽 펜 사건으로 넘긴다(칸에도 보이게는 pen-mag-fwd.js). 손가락은 칸에서 긋지 않는다.
 * 점선 틀은 손가락 · 펜 · 마우스로 끈다(놓은 자리 = 줄 바꿈의 왼쪽 시작). 틀은 화면에만 — 저장 기록 · PNG 에 안 들어간다.
 * 태블릿 앱(pen-native.js)은 view() 로 칸 자리를 받아 칸 안에서 펜을 받고, width() 로 가늘게 한 굵기를 쓴다. */
(function () {
  'use strict';
  if (window.FomsPenMag) { return; }
  var NS = 'http://www.w3.org/2000/svg';
  var ZOOM = 3; // 켤 때마다 3배(사장님 답)
  var FWD_ID = 9002; // 칸 → 도면으로 넘기는 사건(앱 feed 9001 과 안 겹치게)
  var PTR = ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'];
  var TOUCH = ['touchstart', 'touchmove', 'touchend', 'touchcancel'];
  var cur = null; // 지금 판 하나
  var bound = []; // 클릭을 건 보기 창

  function r1(v) { return Math.round(v * 10) / 10; }
  function fn(o, k) { return !!o && typeof o[k] === 'function'; }
  function svgEl(tag, attrs) { var n = document.createElementNS(NS, tag); Object.keys(attrs).forEach(function (k) { n.setAttribute(k, String(attrs[k])); }); return n; }
  function thin(w) { var c = cur; return c && c.on ? Math.max(0.2, Math.round(w / c.zoom * 20) / 20) : w; } // 기록 굵기 = 고른 굵기 ÷ 배율(0.05 칸 · 최소 0.2 — 서버 약속)
  function gate(k, e, a) { var t = window.FomsPenTouch; return t ? t[k](e, a) : 'ok'; }
  function rub(e) { var t = window.FomsPenTouch; return !!(t && t.rub && t.rub(e)); }
  function stop(e) { if (fn(e, 'stopImmediatePropagation')) { e.stopImmediatePropagation(); } if (fn(e, 'stopPropagation')) { e.stopPropagation(); } }
  function viewerOf(n) { while (n && !(fn(n, 'hasAttribute') && n.hasAttribute('data-pp-viewer'))) { n = n.parentNode; } return n || null; }
  function rect(n) { return fn(n, 'getBoundingClientRect') ? n.getBoundingClientRect() : { left: 0, top: 0, width: 0, height: 0 }; }
  function grab(n, id) { try { n.setPointerCapture(id); } catch (err) { /* 잡기를 못 해도 쓰기 · 끌기는 된다 */ } }

  // ── 지금 판 모습 ──
  function locked(c) { // 저장 중(enabled false) · 묻는 줄(버릴까요?)이 떠 있으면 칸도 잠근다
    var s = c.s, ask = c.v.querySelector('[data-pp-pask]');
    return !s.svg || !s.enabled || s.dead || !!(ask && !ask.hidden);
  }
  function clamp(c) { var b = c.s.base; c.fx = Math.max(0, Math.min(b.w - c.fw, c.fx)); c.fy = Math.max(0, Math.min(b.h - c.fh, c.fy)); }
  // 칸 1px = 그림 1/k 단위. k = 돋보기를 껐을 때 그림 1단위의 화면 크기 × 배율(시안 baseScale × zoom)
  function layout(c) {
    var s = c.s, bar = c.v.querySelector('[data-pp-pbar]');
    var aw = c.v.clientWidth || 0, ah = (c.v.clientHeight || 0) - (bar ? bar.offsetHeight || 0 : 0);
    var nw = s.natural.w || s.base.w, nh = s.natural.h || s.base.h;
    var k = Math.min(aw, ah * nw / (nh || 1), nw) / s.base.w * c.zoom; // 그림 칸 img 는 맞춤(contain) · 원래 크기보다 키우지 않는다(parts.css)
    if (!(k > 0)) { return; }
    c.fw = Math.min(s.base.w, (c.svg.clientWidth || 0) / k);
    c.fh = Math.min(s.base.h, (c.svg.clientHeight || 0) / k);
    clamp(c); draw(c);
  }
  function draw(c) { // 틀 자리 · 칸 보는 자리
    var vb = [c.fx, c.fy, c.fw, c.fh].map(function (v) { return Math.round(v * 100) / 100; });
    c.svg.setAttribute('viewBox', vb.join(' '));
    if (c.frame) { ['x', 'y', 'width', 'height'].forEach(function (k, i) { c.frame.setAttribute(k, String(vb[i])); }); }
  }
  function paintPad(c) { // 칸 = 도면 그림 + 지금 기록(쓰는 층 그대로 복사) — 켜진 동안만(꺼지면 비운다)
    if (!c.on || !c.s.svg) { return; }
    var src = c.img.currentSrc || c.img.src || '';
    if (c.art.getAttribute('href') !== src) { c.art.setAttribute('href', src); }
    c.art.setAttribute('width', String(c.s.base.w)); c.art.setAttribute('height', String(c.s.base.h));
    c.layer.textContent = '';
    var list = c.s.svg.children || [];
    for (var i = 0; i < list.length; i += 1) { if (list[i].cloneNode) { c.layer.appendChild(list[i].cloneNode(true)); } }
  }
  function follow(c) { // 틀 층 = 쓰는 층과 같은 자리 · 같은 확대(값이 달라질 때만 쓴다)
    var a = c.s.svg && c.s.svg.style, b = c.over && c.over.style;
    if (a && b) { ['left', 'top', 'width', 'height', 'transform'].forEach(function (k) { if (b[k] !== a[k]) { b[k] = a[k]; } }); }
  }
  function shut(c) { // 칸 단추 잠금
    var lk = locked(c);
    if (lk !== c.lk) { c.lk = lk; [].slice.call(c.pad.querySelectorAll('button')).forEach(function (b) { b.disabled = lk; }); }
  }
  function loop() { // 켜진 동안만 — 칸 크기 · 창 크기 · 확대 · 잠금을 프레임마다 견줘 바뀔 때만
    var c = cur;
    if (!c || (c.raf = 0) || !c.on) { return; }
    var key = [c.v.clientWidth, c.v.clientHeight, c.svg.clientWidth, c.svg.clientHeight].join(',');
    if (key !== c.key) { c.key = key; layout(c); }
    follow(c); shut(c);
    if (typeof window.requestAnimationFrame === 'function') { c.raf = window.requestAnimationFrame(loop); }
  }

  // ── 켜고 끄기 · 다음 칸 · 줄 바꿈 · 배율 ──
  function setZoom(c, z) {
    c.zoom = z;
    [].slice.call(c.pad.querySelectorAll('[data-pp-mag-zoom]')).forEach(function (b) { b.setAttribute('aria-pressed', String(Number(b.getAttribute('data-pp-mag-zoom')) === z)); });
  }
  function setOn(c, on) {
    if (on && locked(c)) { return; }
    c.on = on; c.pad.hidden = !on;
    c.tog.setAttribute('aria-pressed', String(on));
    c.v.classList.toggle('is-mag', on);
    if (on) {
      setZoom(c, ZOOM);
      if (!c.over) {
        c.over = svgEl('svg', { 'class': 'pp-ink pp-mag-over', viewBox: '0 0 ' + c.s.base.w + ' ' + c.s.base.h, preserveAspectRatio: 'none', 'aria-hidden': 'true', focusable: 'false' });
        c.frame = c.over.appendChild(svgEl('rect', { 'class': 'pp-mag-frame', x: 0, y: 0, width: 0, height: 0 }));
        c.wetB = c.over.appendChild(svgEl('path', { 'class': 'pp-mag-wet', d: '' }));
      }
      c.stage.appendChild(c.over);
    } else {
      if (c.over && c.over.parentNode) { c.over.parentNode.removeChild(c.over); }
      c.layer.textContent = '';
    }
    var z = window.FomsPartsZoom; // 그림 칸 크기가 바뀌었다 — 맞춤 · 확대를 새 크기에 다시
    if (z && fn(z, 'refit')) { z.refit(); }
    c.ink.fit(); c.key = ''; c.lk = null;
    if (on) { layout(c); if (!c.placed) { start(c); } paintPad(c); follow(c); if (!c.raf) { loop(); } }
    if (c.change) { c.change(); }
  }
  function start(c) { // 처음 켤 때 틀 = 지금 보이는 그림의 왼쪽 위(확대해 둔 자리 그대로)
    var a = rect(c.s.svg), b = rect(c.stage);
    if (a.width > 0 && a.height > 0) {
      c.fx = (Math.max(a.left, b.left) - a.left) / a.width * c.s.base.w;
      c.fy = (Math.max(a.top, b.top) - a.top) / a.height * c.s.base.h;
    }
    clamp(c); draw(c);
    c.lineX = c.fx; c.placed = true;
  }
  function onClick(e) {
    var c = cur, t = e.target;
    if (!c || !t || !fn(t, 'closest') || viewerOf(t) !== c.v) { return; }
    if (t.closest('[data-pp-mag-toggle]')) { setOn(c, !c.on); return; }
    if (!c.on || locked(c) || c.drag) { return; }
    var z = t.closest('[data-pp-mag-zoom]');
    if (z) { setZoom(c, Number(z.getAttribute('data-pp-mag-zoom'))); layout(c); } else if (t.closest('[data-pp-mag-next]')) {
      c.fx += c.fw * 0.8; clamp(c); draw(c); // 다음 칸 = 틀 너비의 80% 오른쪽(시안)
    } else if (t.closest('[data-pp-mag-line]')) {
      c.fx = c.lineX; c.fy += c.fh; clamp(c); draw(c); // 줄 바꿈 = 왼쪽 시작 자리 · 한 줄 아래
    } else { return; }
    if (c.change) { c.change(); }
  }

  // ── 도면 위 틀 끌기 — 무대 capture 에서 먼저 잡아 쓰기 · 손가락 확대로 새지 않게 ──
  function toBase(c, e) {
    var r = rect(c.s.svg);
    return [(e.clientX - r.left) / (r.width || 1) * c.s.base.w, (e.clientY - r.top) / (r.height || 1) * c.s.base.h];
  }
  function onStage(e) {
    var c = cur, d = c && c.drag;
    if (!c || !c.on || c.fwd) { return; }
    if (e.type === 'pointerdown') {
      if (d || locked(c) || (e.button > 0 && !rub(e))) { return; }
      var p = toBase(c, e);
      if (p[0] < c.fx || p[0] > c.fx + c.fw || p[1] < c.fy || p[1] > c.fy + c.fh) { return; }
      c.drag = { id: e.pointerId, dx: p[0] - c.fx, dy: p[1] - c.fy };
      c.eat = e.pointerType === 'touch';
      stop(e); grab(c.stage, e.pointerId); c.frame.classList.add('is-drag');
      if (fn(e, 'preventDefault')) { e.preventDefault(); } // 호환 mouse 사건(확대 파일의 끌기)도 막는다
      return;
    }
    if (!d || d.id !== e.pointerId) { return; }
    stop(e);
    if (e.type === 'pointermove') { var q = toBase(c, e); c.fx = q[0] - d.dx; c.fy = q[1] - d.dy; clamp(c); draw(c); return; }
    c.drag = null; c.lineX = c.fx; // 놓음 — 놓은 자리가 줄 바꿈의 왼쪽 시작
    c.frame.classList.remove('is-drag');
    if (c.change) { c.change(); }
  }
  function onTouch(e) { // 틀을 손가락으로 끄는 동안 손 사건은 확대 파일로 안 간다
    var c = cur;
    if (!c || !c.eat) { return; } stop(e);
    if ((e.type === 'touchend' || e.type === 'touchcancel') && !(e.touches && e.touches.length)) { c.eat = false; }
  }

  // ── 칸에서 쓰기 ──
  function padPt(c, e) {
    var r = rect(c.svg), b = c.s.base;
    var x = c.fx + (e.clientX - r.left) / (r.width || 1) * c.fw, y = c.fy + (e.clientY - r.top) / (r.height || 1) * c.fh;
    return [r1(Math.max(0, Math.min(b.w, x))), r1(Math.max(0, Math.min(b.h, y)))];
  }
  function forward(c, e, type) { // 화살표 · 텍스트 — 같은 그림 자리의 도면 쪽 펜 사건으로(굵기는 ÷배율)
    var p = padPt(c, e), r = rect(c.s.svg), E = window.PointerEvent, keep = c.s.width;
    if (typeof E !== 'function' || !fn(c.stage, 'dispatchEvent')) { return; }
    var init = { bubbles: true, cancelable: true, pointerId: FWD_ID, pointerType: e.pointerType === 'mouse' ? 'mouse' : 'pen', isPrimary: true,
      clientX: r.left + p[0] / c.s.base.w * r.width, clientY: r.top + p[1] / c.s.base.h * r.height, button: e.button, buttons: e.buttons, pressure: e.pressure };
    c.s.width = thin(keep); c.fwd = true;
    try { c.stage.dispatchEvent(new E(type || e.type, init)); } catch (err) { /* 한 사건을 못 넘겨도 다음은 받는다 */ } finally { c.fwd = false; c.s.width = keep; if (c.change) { c.change(); } } // 얇게 바꾼 사이 돈 sync 가 밀대를 작게 둔 것을 되돌린다
    var F = window.FomsPenMagFwd; if (F) { F.after(c, e, type || e.type, FWD_ID); } // 긋는 화살표 · 글 칸 자리를 칸에서도(pen-mag-fwd.js)
  }
  function wet(c, d, o) { // 쓰는 동안 칸 · 도면 틀 층에 같은 젖은 선
    [c.wetA, c.wetB].forEach(function (n) {
      if (!n) { return; }
      n.setAttribute('d', d);
      if (o) { n.setAttribute('stroke', o.stroke); n.setAttribute('stroke-width', String(o.strokeWidth)); n.setAttribute('opacity', String(o.opacity || 1)); }
    });
  }
  function erase(c, e, a) { // 닿은 것 판정은 pen-erase.js 한 곳(도면 쪽과 같은 함수) — 칸 1px 이 기록 좌표로 얼마인지만 칸 기준으로 준다
    var p = padPt(c, e), hit = window.FomsPenErase.at(c.s.objs, p[0], p[1], c.s.eraser, c.fw / (rect(c.svg).width || 1));
    if (!hit.length) { return; }
    if (!a.pushed) { c.x.push(); a.pushed = true; }
    hit.forEach(function (i) { c.s.objs.splice(i, 1); });
    c.x.paint();
  }
  function padDown(e) {
    var c = cur, s = c && c.s;
    if (!c || !c.on || locked(c) || s.active || e.pointerType === 'touch' || (e.button > 0 && !rub(e))) { return; } // 손가락은 칸에서 긋지 않는다
    var tool = rub(e) ? 'erase' : s.tool;
    if (tool === 'arrow' || tool === 'text' || (tool === 'white' && s.wmode === 'rect')) { c.pass = e.pointerId; grab(c.box, e.pointerId); forward(c, e); return; }
    if (!e.magStart && gate('down', e) !== 'ok') { return; } // magStart = 살살 대고 시작해 move 에서 선을 여는 길(padMove)
    e.preventDefault(); c.ink.commitText(); grab(c.box, e.pointerId);
    s.active = { id: e.pointerId, tool: tool, pushed: false, mag: true };
    if (tool === 'erase') { erase(c, e, s.active); return; }
    if (c.x.full()) { s.active = null; return; }
    c.x.push();
    var o = c.x.startObj(padPt(c, e));
    o.strokeWidth = thin(o.strokeWidth);
    s.active.obj = s.active.first = o; s.active.from = s.objs.length; s.objs.push(o);
    wet(c, window.FomsPenLive ? window.FomsPenLive.trace(o.points, 1) : '', o);
  }
  function padMove(e) {
    var c = cur, s = c && c.s, a = s && s.active;
    if (!c) { return; }
    if (c.pass === e.pointerId) { forward(c, e); return; }
    if (!a && c.on && e.pointerType !== 'touch' && gate('move', e, null) === 'start') { e.magStart = true; padDown(e); return; } if (!a || !a.mag || a.id !== e.pointerId) { return; } // 살살 대고 시작 = 필압이 문턱을 넘는 move 에서 선을 연다(도면 쪽 pen-ink 와 같이)
    if (gate('move', e, a) === 'end') { padUp({ type: 'pointerup', pointerId: e.pointerId }); return; } // 펜이 떨어짐 = 선 끝
    e.preventDefault();
    if (a.tool === 'erase') { erase(c, e, a); return; }
    var px = s.px, L = window.FomsPenLive, d = '';
    s.px = c.fw / (rect(c.svg).width || 1); // 칸 1px 안쪽 점만 거른다(칸이 크게 보이니 도면 쪽보다 촘촘히)
    var list = fn(e, 'getCoalescedEvents') ? e.getCoalescedEvents() : [];
    (list.length ? list : [e]).forEach(function (ev) { c.x.addPoint(a, padPt(c, ev)); });
    s.px = px;
    for (var i = a.from; L && i < s.objs.length; i += 1) { d += L.trace(s.objs[i].points, 1); }
    wet(c, d);
  }
  function padUp(e) {
    var c = cur, s = c && c.s, a = s && s.active;
    if (!c) { return; }
    if (c.pass === e.pointerId) { c.pass = null; forward(c, e, e.type === 'pointerup' ? 'pointerup' : 'pointercancel'); return; }
    if (!a && c.on && e.pointerType !== 'touch' && gate('move', e, null) === 'start') { e.magStart = true; padDown(e); return; } if (!a || !a.mag || a.id !== e.pointerId) { return; } // 살살 대고 시작 = 필압이 문턱을 넘는 move 에서 선을 연다(도면 쪽 pen-ink 와 같이)
    s.active = null; wet(c, '');
    var o = a.obj;
    if (!o) { return; }
    if (o.points.length === 2) { o.points.push(r1(o.points[0] + 0.5), r1(o.points[1] + 0.5)); } // 콕 찍은 점
    if (s.svg && s.objs[a.from] === a.first && s.svg.children.length === a.from) { // 그 앞이 그대로면 새 것만 붙인다(pen-live.js end 와 같은 길)
      for (var k = a.from; k < s.objs.length; k += 1) { s.lastG = s.svg.appendChild(c.x.draw(s.objs[k], k)); }
      c.x.changed();
    } else { c.x.paint(); }
  }

  // ── 판마다 붙기 ──
  function attach(ink, img, change) {
    var x = ink.native(), v = viewerOf(x.stage);
    var pad = v && v.querySelector('[data-pp-mag]'), tog = v && v.querySelector('[data-pp-mag-toggle]');
    var svg = pad && pad.querySelector('[data-pp-mag-svg]'), box = pad && pad.querySelector('[data-pp-mag-box]');
    if (!pad || !tog || !svg || !box || !fn(document, 'createElementNS')) { return null; }
    var c = { ink: ink, x: x, s: x.s, v: v, stage: x.stage, img: img, pad: pad, tog: tog, svg: svg, box: box, change: change, on: false, zoom: ZOOM,
      fx: 0, fy: 0, fw: 0, fh: 0, lineX: 0, placed: false, drag: null, eat: false, fwd: false, pass: null, over: null, frame: null, raf: 0, key: '', lk: null };
    svg.textContent = ''; c.art = svg.appendChild(svgEl('image', { x: 0, y: 0, width: 1, height: 1, preserveAspectRatio: 'none' }));
    c.layer = svg.appendChild(svgEl('g', {}));
    c.wetA = svg.appendChild(svgEl('path', { 'class': 'pp-mag-wet', d: '' }));
    var pads = { pointerdown: padDown, pointermove: padMove, pointerup: padUp, pointercancel: padUp, lostpointercapture: padUp };
    PTR.forEach(function (k) { x.stage.addEventListener(k, onStage, true); });
    TOUCH.forEach(function (k) { x.stage.addEventListener(k, onTouch, { capture: true, passive: false }); });
    Object.keys(pads).forEach(function (k) { box.addEventListener(k, pads[k]); });
    if (bound.indexOf(v) < 0) { bound.push(v); v.addEventListener('click', onClick); }
    pad.hidden = true; tog.setAttribute('aria-pressed', 'false'); // 화면을 열 때마다 꺼진 채로(사장님 답)
    var des = ink.destroy;
    ink.destroy = function () {
      if (c.on) { setOn(c, false); } v.classList.remove('is-mag');
      if (c.raf && typeof window.cancelAnimationFrame === 'function') { window.cancelAnimationFrame(c.raf); }
      if (fn(x.stage, 'removeEventListener')) {
        PTR.forEach(function (k) { x.stage.removeEventListener(k, onStage, true); });
        TOUCH.forEach(function (k) { x.stage.removeEventListener(k, onTouch, { capture: true, passive: false }); });
      }
      if (fn(box, 'removeEventListener')) { Object.keys(pads).forEach(function (k) { box.removeEventListener(k, pads[k]); }); }
      svg.textContent = ''; if (cur === c) { cur = null; }
      return des.apply(ink, arguments);
    };
    return c;
  }
  function hook(lib) { // pen-ink.js create 를 감싼다(앱 다리가 먼저 감쌌으면 그 바깥에 한 겹)
    var make = lib && lib.create;
    if (typeof make !== 'function' || make.mag) { return lib; }
    lib.create = function (opts) {
      var c = null, o = {};
      Object.keys(opts || {}).forEach(function (k) { o[k] = opts[k]; });
      o.onChange = function () { if (opts && opts.onChange) { opts.onChange(); } if (c) { paintPad(c); } }; // 기록이 바뀌면 칸도(되돌리기 · 지우기 · 새 획)
      var ink = make(o);
      if (ink && fn(ink, 'native')) { c = attach(ink, o.img, opts && opts.onChange); if (c) { cur = c; } }
      return ink;
    };
    lib.create.mag = true; lib.create.native = make.native; // 앱 다리가 두 번 감싸지 않게
    return lib;
  }
  hook(window.FomsPenInk);

  window.FomsPenMag = {
    // 앱 다리가 보는 칸 자리 — 꺼져 있으면 null. 틀을 끄는 동안은 놓을 때까지 그대로(앱에 open 을 프레임마다 보내지 않게)
    view: function () {
      var c = cur;
      if (!c || !c.on || !c.s.svg) { return null; } if (c.drag && c.seen) { return c.seen; }
      var r = rect(c.svg);
      c.seen = { rect: { x: r1(r.left), y: r1(r.top), w: r1(r.width), h: r1(r.height) }, fx: r1(c.fx), fy: r1(c.fy), fw: r1(c.fw), fh: r1(c.fh), zoom: c.zoom };
      return c.seen;
    },
    width: thin,
    // 앱 feed(화살표 · 지우개 · 글 — 칸 화면 좌표) → 칸에 웹 사건처럼(지우개는 칸에서 바로 · 화살표 · 글은 도면 쪽으로 넘긴다)
    feed: function (type, init) {
      var c = cur, E = window.PointerEvent;
      if (c && c.on && typeof E === 'function' && fn(c.box, 'dispatchEvent')) { c.box.dispatchEvent(new E(type, init)); }
    }
  };
})();
