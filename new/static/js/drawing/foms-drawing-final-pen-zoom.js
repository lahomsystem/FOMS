/* 도면팀 펜 최종 확인 그림 칸 — 그 자리에서 손가락 확대 · 이동(설계서 2026-12-19 태블릿 펜 §5, 시안 ② tablet-pen-final-multi-2-drawing-pen.html 머리 줄 [100%]).
 * 손맛은 생산 펜 화면(static/js/production/foms-production-parts-zoom.js — 생산 DOM 에 묶여 있어 건드리지 않는다)과 같다:
 * 두 손가락 = 1~5배(손가락 가운데 기준) · 확대 뒤 한 손가락 = 이동(그림 가장자리까지만) · 두 번 두드리기 = 2.5배 ↔ 1배(두드린 곳 기준) ·
 * 휠 = 0.9 / 1.1배(마우스 자리 기준) · 확대 뒤 마우스 끌기 = 이동.
 * 펜 · 마우스가 닿아 있는 동안(FomsPen.inking)과 손날 문(FomsPenTouch.refuse — 펜이 가깝거나 손바닥이면 그 손 묶음)은 손짓을 받지 않는다.
 * 쓰는 층(SVG [data-pp-ink])은 그림과 같은 transform 을 따라간다 — 엔진 좌표는 층의 보이는 크기로 재므로 확대해도 펜 끝 자리에 그려진다.
 * 머리 줄 [100%](data-pp-pen="fit") 글 = 지금 배율(예 180%). 누르면 1배(foms-drawing-final-pen.js 가 reset 을 부른다).
 * 좌표: rect · clientX 는 보이는 px — style 에 넣을 때만 화면 크기 배율(window.fomsUiZoom)로 나눈다(생산 · 전역 뷰어와 같은 식).
 * 펜 엔진과 함께 처음 누를 때 받는다(조각 data-js-zoom). 이름은 생산과 같은 window.FomsPartsZoom — pen-mag.js 가 돋보기를 켜고 끌 때 refit() 을 부른다
 * (도면 화면에는 생산 확대 파일이 없다). attach(viewer) = 펜 화면마다 리스너를 한 번 붙이고 그 화면을 지금 대상으로 삼는다. */
(function () {
  'use strict';
  if (window.FomsPartsZoom) { return; }

  var MAX = 5;
  var TAP_ZOOM = 2.5;
  var el = null; // 지금 대상 {viewer, host, stage, img}
  var s = { scale: 1, tx: 0, ty: 0, base: null, mode: '', startDist: 0, startScale: 1,
    panX: 0, panY: 0, baseTx: 0, baseTy: 0, downAt: 0, downX: 0, downY: 0, tapAt: 0, tapX: 0, tapY: 0 };

  function uiZoom() {
    var z = typeof window.fomsUiZoom === 'function' ? Number(window.fomsUiZoom()) || 1 : 1;
    return z > 0 ? z : 1;
  }
  // 펜이 쓰는 중이거나 손날 문이 거른 손이면 받지 않는다 — 손날 문은 사건마다 꼭 묻는다(손 묶음의 시작 · 끝을 센다)
  function inking(e) { var p = window.FomsPen; var t = window.FomsPenTouch; var no = !!(t && t.refuse(e)); return no || !!(p && p.inking && p.inking()); }
  // 펜 화면이 떠 있고 그림이 있을 때만(닫힌 창 · 못 받은 그림은 손짓을 받지 않는다)
  function usable(e) {
    var held = inking(e);
    return !held && !!el && !el.host.hidden && !el.img.hidden && !!el.img.getAttribute('src') && !el.stage.classList.contains('is-broken');
  }
  function label() { return Math.round(s.scale * 100) + '%'; }
  function apply(anim) {
    if (!el) { return; }
    var stage = el.stage, img = el.img;
    stage.classList.toggle('is-anim', !!anim);
    stage.classList.toggle('is-zoomed', s.scale > 1);
    var z = uiZoom();
    img.style.transform = s.scale > 1 ? 'translate(' + (s.tx / z) + 'px, ' + (s.ty / z) + 'px) scale(' + s.scale + ')' : '';
    var ink = stage.querySelector('[data-pp-ink]');
    if (ink && ink.style) { ink.style.transform = img.style.transform; }
    var fit = el.viewer.querySelector('[data-pp-pen="fit"]'); // [100%] = 지금 배율
    if (fit && fit.textContent !== label()) { fit.textContent = label(); }
  }
  // 1배 그림 크기(보이는 px). 움직이는 중(is-anim)이면 끝 값으로 멈춘 뒤 잰다 — rect 는 transform 이 붙은 크기라 배율로 나눈다.
  function measure() {
    el.stage.classList.remove('is-anim');
    var r = el.img.getBoundingClientRect();
    s.base = { w: r.width / s.scale, h: r.height / s.scale };
  }
  function clamp() {
    if (s.scale <= 1) { s.scale = 1; s.tx = 0; s.ty = 0; return; }
    if (!s.base) { measure(); }
    var r = el.stage.getBoundingClientRect();
    var mx = Math.max(0, (s.base.w * s.scale - r.width) / 2);
    var my = Math.max(0, (s.base.h * s.scale - r.height) / 2);
    s.tx = Math.max(-mx, Math.min(mx, s.tx));
    s.ty = Math.max(-my, Math.min(my, s.ty));
  }
  // 손가락 가운데(또는 두드린 곳 · 마우스 자리) 아래 점이 그 자리에 머물게 — transform 기준점이 그림 가운데 = 칸 가운데
  function zoomTo(next, cx, cy, anim) {
    next = Math.max(1, Math.min(MAX, next));
    if (!s.base) { measure(); }
    var r = el.stage.getBoundingClientRect();
    var fx = cx - (r.left + r.width / 2);
    var fy = cy - (r.top + r.height / 2);
    var ratio = next / s.scale;
    s.tx = fx - ratio * (fx - s.tx);
    s.ty = fy - ratio * (fy - s.ty);
    s.scale = next <= 1.01 ? 1 : next;
    clamp();
    apply(anim);
  }
  // 1배로 — [100%] 누름 · 펜 화면 열기 · 장 바꾸기 · 닫기
  function reset() {
    s.scale = 1; s.tx = 0; s.ty = 0; s.base = null; s.mode = ''; s.tapAt = 0; s.downAt = 0;
    apply(false);
  }
  // 창 크기 · 화면 돌림 · 돋보기 칸이 열리고 닫힌 뒤 — 1배 크기를 다시 재고 경계 안으로
  function refit() {
    s.base = null;
    if (s.scale <= 1 || !usable()) { return; }
    measure();
    clamp();
    apply(false);
  }

  function dist(a, b) {
    var dx = a.clientX - b.clientX;
    var dy = a.clientY - b.clientY;
    return Math.sqrt(dx * dx + dy * dy);
  }
  function startPan(x, y, mode) {
    s.mode = mode;
    s.panX = x; s.panY = y; s.baseTx = s.tx; s.baseTy = s.ty;
    el.stage.classList.remove('is-anim');
  }
  function panTo(x, y) {
    s.tx = s.baseTx + (x - s.panX);
    s.ty = s.baseTy + (y - s.panY);
    clamp();
    apply(false);
  }

  function onTouchStart(e) {
    if (!usable(e) || !e.touches || !e.touches.length) { return; }
    measure();
    if (e.touches.length >= 2) {
      s.mode = 'pinch'; s.downAt = 0;
      s.startDist = dist(e.touches[0], e.touches[1]);
      s.startScale = s.scale;
      // 시작 배율 · 위치 · 가운데점에서 매번 새로 셈한다(움직일 때마다 잘라내면 도면이 가운데로 미끄러진다 — 생산 2026-12-18)
      var r0 = el.stage.getBoundingClientRect();
      s.pMidX = (e.touches[0].clientX + e.touches[1].clientX) / 2 - (r0.left + r0.width / 2);
      s.pMidY = (e.touches[0].clientY + e.touches[1].clientY) / 2 - (r0.top + r0.height / 2);
      s.pTx = s.tx; s.pTy = s.ty;
      return;
    }
    var t = e.touches[0];
    s.downAt = Date.now(); s.downX = t.clientX; s.downY = t.clientY;
    if (s.scale > 1.05) { startPan(t.clientX, t.clientY, 'pan'); } else { s.mode = ''; }
  }
  function onTouchMove(e) {
    if (!usable(e) || !e.touches) { return; }
    if (e.cancelable) { e.preventDefault(); } // 그림 칸 손짓은 이 칸 몫 — 화면 전체 확대 · 당겨 새로 고침과 싸우지 않는다
    if (s.mode === 'pinch' && e.touches.length >= 2) {
      var a = e.touches[0];
      var b = e.touches[1];
      if (s.startDist > 0) {
        var next = Math.max(1, Math.min(MAX, s.startScale * (dist(a, b) / s.startDist)));
        var r = el.stage.getBoundingClientRect();
        var ratio = next / s.startScale;
        // 손가락 밑 점이 손가락을 따라옴(두 손가락 옮기기 포함). 칸 끝 맞추기는 손을 뗄 때 한 번.
        s.tx = (a.clientX + b.clientX) / 2 - (r.left + r.width / 2) - ratio * (s.pMidX - s.pTx);
        s.ty = (a.clientY + b.clientY) / 2 - (r.top + r.height / 2) - ratio * (s.pMidY - s.pTy);
        s.scale = next;
        apply(false);
      }
      return;
    }
    if (e.touches.length !== 1) { return; }
    var t = e.touches[0];
    if (s.mode !== 'pan' && s.scale > 1.05) { startPan(t.clientX, t.clientY, 'pan'); }
    if (s.mode === 'pan') { panTo(t.clientX, t.clientY); }
  }
  function isTap(e, left) {
    var ct = e.changedTouches && e.changedTouches[0];
    return !!(ct && left === 0 && s.mode !== 'pinch' && s.downAt && Date.now() - s.downAt < 250 &&
      Math.abs(ct.clientX - s.downX) < 20 && Math.abs(ct.clientY - s.downY) < 20);
  }
  function onTouchEnd(e) {
    if (!usable(e)) { return; }
    var left = e.touches ? e.touches.length : 0;
    if (isTap(e, left)) {
      var ct = e.changedTouches[0];
      var now = Date.now();
      if (now - s.tapAt < 300 && Math.abs(ct.clientX - s.tapX) < 40 && Math.abs(ct.clientY - s.tapY) < 40) {
        s.tapAt = 0; s.mode = '';
        if (e.cancelable) { e.preventDefault(); } // 두 번째 두드림의 click · 브라우저 두 번 두드리기 확대를 막는다
        zoomTo(s.scale > 1.05 ? 1 : TAP_ZOOM, ct.clientX, ct.clientY, true);
        return;
      }
      s.tapAt = now; s.tapX = ct.clientX; s.tapY = ct.clientY;
    }
    if (s.mode === 'pinch') {
      if (left >= 2) { return; }
      if (s.scale <= 1.05) { s.mode = ''; s.scale = 1; s.tx = 0; s.ty = 0; apply(false); return; }
      clamp();
      apply(left === 0);
      if (left === 1) { startPan(e.touches[0].clientX, e.touches[0].clientY, 'pan'); } else { s.mode = ''; }
      return;
    }
    if (left === 0) { s.mode = ''; }
  }
  // 시스템이 손짓을 가져감(전화 · 가장자리 뒤로 가기) — 상태만 되돌리고 확대는 그대로(생산과 같음)
  function onTouchCancel(e) {
    inking(e); // 손날 문이 묶음 끝을 알게
    if (!el) { return; }
    s.mode = ''; s.downAt = 0;
    if (s.scale <= 1.05) { s.scale = 1; s.tx = 0; s.ty = 0; apply(false); } else { clamp(); apply(false); }
  }

  function onWheel(e) {
    if (!usable()) { return; }
    e.preventDefault();
    zoomTo(s.scale * (e.deltaY > 0 ? 0.9 : 1.1), e.clientX, e.clientY, false);
  }
  function onMouseDown(e) {
    if (!usable() || e.button) { return; }
    e.preventDefault(); // 그림 끌어 옮기기(브라우저 기본)를 막는다
    if (s.scale <= 1) { return; }
    measure();
    startPan(e.clientX, e.clientY, 'drag');
  }
  function onMouseMove(e) {
    if (s.mode !== 'drag' || !el) { return; }
    if (e.preventDefault) { e.preventDefault(); }
    panTo(e.clientX, e.clientY);
  }
  function onMouseUp() { if (s.mode === 'drag') { s.mode = ''; } }

  // 펜 화면을 지금 대상으로 — 리스너는 그림 칸마다 한 번, 지난 대상(다른 주문의 펜 화면)의 사건은 받지 않는다
  function attach(viewer) {
    var stage = viewer && viewer.querySelector('[data-pp-v-zoom]');
    var img = stage && stage.querySelector('[data-pp-v-img]');
    if (!img) { return false; }
    el = { viewer: viewer, host: (typeof viewer.closest === 'function' && viewer.closest('[data-dw-final-pen]')) || viewer, stage: stage, img: img };
    if (!stage.__dwFpZoom) {
      stage.__dwFpZoom = true;
      var mine = function (fn) { return function (e) { if (el && el.stage === stage) { fn(e); } }; };
      stage.addEventListener('touchstart', mine(onTouchStart), { passive: true });
      stage.addEventListener('touchmove', mine(onTouchMove), { passive: false });
      stage.addEventListener('touchend', mine(onTouchEnd), { passive: false });
      stage.addEventListener('touchcancel', mine(onTouchCancel), { passive: true });
      stage.addEventListener('wheel', mine(onWheel), { passive: false });
      stage.addEventListener('mousedown', mine(onMouseDown));
    }
    reset();
    return true;
  }

  window.FomsPartsZoom = { attach: attach, reset: reset, refit: refit, onMouseMove: onMouseMove, onMouseUp: onMouseUp, label: label,
    state: function () { return { scale: s.scale, tx: s.tx, ty: s.ty }; } };
  document.addEventListener('mousemove', function (e) { onMouseMove(e); });
  document.addEventListener('mouseup', onMouseUp);
  if (typeof window.addEventListener === 'function') { // 가로 · 세로 돌림도 resize 로 온다
    window.addEventListener('resize', refit);
  }
})();
