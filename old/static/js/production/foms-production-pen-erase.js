/* 생산 도면 펜 기록 — 지우개 크기(작게 · 보통 · 크게)와 "어느 것이 닿았나" 판정 한 곳.
 * 보기 JS(foms-production-parts-viewer.js)가 [기록 쓰기]를 처음 누를 때 foms-production-pen-ink.js 보다 먼저 받는다.
 * 쓰는 판(pen-ink.js) 과 돋보기 판(pen-mag.js) 이 같은 판정(at)을 부른다 — 두 벌 만들지 않는다.
 * 크기 = 화면에 보이는 반지름 CSS px(작게 6 · 보통 16 · 크게 32). 화면 확대와 상관없이 손끝 느낌이 같도록 기록 좌표로 바꿔 쓴다.
 * 판정은 기하 — 지우개 원이 선(펜 · 형광펜 · 화살표 · 화이트 붓 = 선분 거리 ≤ 반지름 + 굵기 반) 이나 글 상자 · 화이트 네모에 닿으면 그 하나를 통째로 지운다.
 * 고른 크기는 이 기기에만 남긴다(localStorage — 못 쓰면 보통). */
(function () {
  'use strict';
  if (window.FomsPenErase) { return; }

  var SIZES = { small: 6, normal: 16, large: 32 };
  var KEY = 'foms.production.pen.eraser';

  function has(v) { return typeof v === 'string' && Object.prototype.hasOwnProperty.call(SIZES, v); }
  function load() {
    try { var v = window.localStorage.getItem(KEY); return has(v) ? v : 'normal'; } catch (err) { return 'normal'; }
  }
  function save(v) {
    try { window.localStorage.setItem(KEY, v); } catch (err) { /* 저장을 못 해도 이번 판에서는 쓴다 */ }
  }
  function segDist(px, py, ax, ay, bx, by) { // 점 → 선분 거리
    var dx = bx - ax, dy = by - ay, l = dx * dx + dy * dy;
    var t = l ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / l)) : 0;
    return Math.sqrt(Math.pow(px - (ax + t * dx), 2) + Math.pow(py - (ay + t * dy), 2));
  }
  function touchLine(p, n, x, y, lim) { // 점 하나짜리도 점 거리로 본다
    if (n < 4) { return n >= 2 && Math.sqrt(Math.pow(x - p[0], 2) + Math.pow(y - p[1], 2)) <= lim; }
    for (var i = 0; i + 3 < n; i += 2) {
      if (Math.min(p[i], p[i + 2]) - lim > x || Math.max(p[i], p[i + 2]) + lim < x) { continue; } // 가로 · 세로로 멀면 건너뛴다
      if (Math.min(p[i + 1], p[i + 3]) - lim > y || Math.max(p[i + 1], p[i + 3]) + lim < y) { continue; }
      if (segDist(x, y, p[i], p[i + 1], p[i + 2], p[i + 3]) <= lim) { return true; }
    }
    return false;
  }
  function touchText(o, x, y, r) { // 글 어림 상자(왼쪽 아래 기준 · 글자 폭 = 한글 1 · 영문 0.6 글자 크기)
    var f = o.fontSize || 38, w = 0, i;
    for (i = 0; i < o.text.length; i += 1) { w += o.text.charCodeAt(i) > 255 ? f : f * 0.6; }
    var nx = Math.max(o.x, Math.min(o.x + w, x)), ny = Math.max(o.y - f, Math.min(o.y + f * 0.2, y));
    return Math.sqrt(Math.pow(x - nx, 2) + Math.pow(y - ny, 2)) <= r;
  }
  // 닿은 것의 번호(큰 번호 먼저 — 앞에서부터 지우면 번호가 밀린다). x · y · r 은 기록 좌표
  function hits(objs, x, y, r) {
    var out = [];
    for (var i = objs.length - 1; i >= 0; i -= 1) {
      var o = objs[i];
      if (!o) { continue; }
      if (o.type === 'rect' ? !!window.FomsPenWhite && window.FomsPenWhite.hit(o, x, y, r) : o.type === 'text' ? touchText(o, x, y, r) : touchLine(o.points || [], (o.points || []).length, x, y, r + (o.strokeWidth || 0) / 2)) { out.push(i); }
    }
    return out;
  }
  // k = 화면 1px 이 기록 좌표로 얼마 · key = 크기 이름
  function at(objs, x, y, key, k) { return hits(objs, x, y, SIZES[has(key) ? key : 'normal'] * k); }
  // 도구 줄 맞추기 — 지우개면 크기 단추 셋을 보이고 굵기 밀대를 숨긴다. 형광펜 색 · 화이트 붓/네모 · 밀대 범위는 pen-white.js(mode = 화이트 붓 · 네모)
  function sync(v, tool, key, mode) {
    var q = function (s) { return v.querySelector(s); };
    var sizes = q('[data-pp-eraser-sizes]'), slider = q('[data-pp-width-slider]'), box = q('[data-pp-widths]');
    if (sizes) { sizes.hidden = tool !== 'erase'; }
    if (slider) { slider.hidden = tool === 'erase'; }
    if (box) { box.classList.remove('is-off'); } // 12-20 형광펜도 굵기를 고른다
    if (window.FomsPenWhite) { window.FomsPenWhite.sync(v, tool, mode); }
    Array.prototype.forEach.call(v.querySelectorAll('[data-pp-eraser]'), function (b) { b.setAttribute('aria-pressed', b.getAttribute('data-pp-eraser') === key ? 'true' : 'false'); });
  }

  // 굵기 밀대(12-16 "밀대 하나") — 밀대 값 · 옆 점 반지름(= 지금 화면에서 그어질 실제 굵기 ÷ 2)을 맞춘다. 생산 펜 · 도면팀 펜이 같이 부른다(도구를 바꿀 때도 sync 가 부른다)
  function width(v, ink) {
    var w = ink.get('width'), range = v.querySelector('[data-pp-width-range]'), dot = v.querySelector('[data-pp-width-dot]');
    var nat = ink.native ? ink.native() : null, svg = nat && nat.s ? nat.s.svg : null;
    if (range && String(range.value) !== String(w)) { range.value = String(w); }
    var rw = svg && svg.getBoundingClientRect ? svg.getBoundingClientRect().width : 0;
    var r = String(Math.round(Math.max(0.5, Math.min(12, w * (rw > 0 ? rw / ink.base().w : 1) / 2)) * 100) / 100);
    if (dot && dot.getAttribute('r') !== r) { dot.setAttribute('r', r); }
  }

  window.FomsPenErase = { SIZES: SIZES, has: has, load: load, save: save, hits: hits, at: at, sync: sync, width: width };
})();
