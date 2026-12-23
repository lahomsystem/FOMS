/* 생산 도면 펜 기록 — 형광펜 색 · 굵기와 화이트(붓 · 네모). 12-20 사장님 "최종 도면 저장> 형광펜은 색, 사이즈 조절 안됨.
 * 이미지, 텍스트를 수정 시 필요한 '화이트'수정 기능도 필요해" — 질문 창 답: 형광펜 "노랑 · 초록 · 분홍", 화이트 "두 가지 다", 넣을 곳 "둘 다 양쪽".
 * 쓰는 판(pen-ink.js) · 지우개 판정(pen-erase.js) · 도구 줄(pen.js · drawing/foms-drawing-final-pen.js 가 Erase.sync 로)이 같이 부른다.
 * 받는 차례 = pen-erase.js 다음 · pen-ink.js 앞(생산 보기 JS 목록 · 도면팀 최종 확인 화면 JS_KEYS).
 * 형광펜 = 노랑 · 초록 · 분홍, 0.4 투명, 굵기 밀대 8 ~ 40(기본 24 — 옛 고정값). 화이트 붓 = 흰 불투명 선(밀대 4 ~ 60, 기본 24).
 * 화이트 네모 = 끌어 만든 흰 네모 {type:'rect', x, y, w, h, fill:'#ffffff'} — 그린 차례대로 쌓이니 그 위에 다시 쓸 수 있다.
 * 같은 '색' · '굵기' 단추와 밀대를 형광펜 · 화이트가 같이 쓴다(ink.get/set 의 color · width 가 고른 도구 값으로 바뀐다).
 * 고른 굵기(펜 · 형광펜 · 화이트)는 로그인한 사람마다 이 기기에 남긴다 — 다음 도면도 그 굵기로 연다(12-23 사장님 "펜 굵기는 개개인 마다").
 * 서버 약속 = foms/services/production/drawing_note_write.py(_pen 의 형광 · 흰 굵기, _rect). */
(function () {
  'use strict';
  if (window.FomsPenWhite) { return; }

  var MARKERS = ['#ffd400', '#22e06b', '#ff5fb4'];
  var WHITE = '#ffffff';
  var ALPHA = 0.4;
  var RANGE = { marker: { min: 8, max: 40, step: 2, label: '형광펜 굵기' }, white: { min: 4, max: 60, step: 2, label: '화이트 굵기' }, pen: { min: 1, max: 9, step: 0.5, label: '펜 굵기' } };
  var MODES = ['brush', 'rect'];
  var MIN_BOX = 4; // 이보다 가는 네모는 버린다(기록 좌표 — 콕 찍기)

  function r1(v) { return Math.round(v * 10) / 10; }
  function step20(v) { return Math.abs(v * 20 - Math.round(v * 20)) < 1e-6; }
  function okWidth(v, r) { return typeof v === 'number' && isFinite(v) && v >= r.min && v <= r.max && step20(v); }
  function own(s) { return s.tool === 'marker' || s.tool === 'white'; } // 색 · 굵기를 따로 갖는 도구

  // 사람마다 고른 굵기 — 태블릿 한 대를 여럿이 써도 섞이지 않게 열쇠에 사용자 번호를 붙인다(번호는 layout_scripts.html 의 #foms-sw-config)
  function widthKey() {
    var el = document.querySelector('#foms-sw-config');
    return 'foms.production.pen.width.' + ((el && el.getAttribute('data-foms-subject')) || '0');
  }
  function saved() {
    try { return JSON.parse(window.localStorage.getItem(widthKey())) || {}; } catch (err) { return {}; }
  }
  function keep(name, v) {
    try { var all = saved(); all[name] = v; window.localStorage.setItem(widthKey(), JSON.stringify(all)); } catch (err) { /* 저장을 못 해도 이번 판에서는 쓴다 */ }
  }

  function init(s) {
    var w = saved(), pick = function (name, basic) { return okWidth(w[name], RANGE[name]) ? w[name] : basic; }; // 망가진 값은 기본 굵기
    s.mcolor = MARKERS[0]; s.wmode = 'brush';
    s.width = pick('pen', s.width); s.mwidth = pick('marker', 24); s.wwidth = pick('white', 24);
  }
  // ink.get — 형광펜 · 화이트일 때 color · width 는 그 도구 값
  function get(s, k) {
    if (k === 'color' && s.tool === 'marker') { return s.mcolor; }
    if (k === 'width' && own(s)) { return s.tool === 'marker' ? s.mwidth : s.wwidth; }
    return s[k];
  }
  // ink.set — 여기서 받으면 true(값까지 넣었다). 아니면 false(펜 쪽 규칙으로)
  function set(s, k, v) {
    if (k === 'wmode' && MODES.indexOf(v) >= 0) { s.wmode = v; return true; }
    if (k === 'color' && s.tool === 'marker' && MARKERS.indexOf(v) >= 0) { s.mcolor = v; return true; }
    if (k === 'width') {
      var name = own(s) ? s.tool : 'pen', good = okWidth(v, RANGE[name]);
      if (good) { keep(name, v); }
      if (name === 'pen') { return false; } // 펜 굵기 값은 pen-ink.js 가 넣는다
      if (good) { s[name === 'marker' ? 'mwidth' : 'wwidth'] = v; }
      return true;
    }
    return false;
  }
  // 새 기록 하나(형광펜 · 화이트만 — 그 밖은 null)
  function start(s, p) {
    if (s.tool === 'marker') { return { type: 'pen', points: [p[0], p[1]], stroke: s.mcolor, strokeWidth: s.mwidth, opacity: ALPHA }; }
    if (s.tool !== 'white') { return null; }
    if (s.wmode === 'rect') { return { type: 'rect', x: p[0], y: p[1], w: 0, h: 0, fill: WHITE }; }
    return { type: 'pen', points: [p[0], p[1]], stroke: WHITE, strokeWidth: s.wwidth };
  }
  function box(s) { return s.tool === 'white' && s.wmode === 'rect'; } // 끌어서 네모 — 화살표처럼 앱 · 돋보기가 펜 사건으로 넘긴다
  function ok(o) { return o.type === 'rect' && [o.x, o.y, o.w, o.h].every(function (v) { return typeof v === 'number' && isFinite(v); }) && o.w > 0 && o.h > 0; }
  function small(o) { return !!o && o.type === 'rect' && (o.w < MIN_BOX || o.h < MIN_BOX); }
  function shape(o) { return { x: o.x, y: o.y, width: o.w, height: o.h, fill: o.fill || WHITE }; }
  // 끄는 동안 — 누른 자리 at 과 지금 자리 q 로 네모를 다시 잡고, 화면 네모(g 안 rect)도 같이
  function drag(o, at, q, g) {
    o.x = r1(Math.min(at[0], q[0])); o.y = r1(Math.min(at[1], q[1]));
    o.w = r1(Math.abs(q[0] - at[0])); o.h = r1(Math.abs(q[1] - at[1]));
    var n = g && g.firstChild, a = shape(o);
    if (n && n.setAttribute) { Object.keys(a).forEach(function (k) { n.setAttribute(k, String(a[k])); }); }
  }
  function svg(o, el) { var a = shape(o); a['pointer-events'] = 'none'; return el('rect', a); }
  function fill2d(g, o, k) { g.fillStyle = o.fill || WHITE; g.fillRect(o.x * k, o.y * k, o.w * k, o.h * k); }
  function hit(o, x, y, r) { // 지우개 원이 네모 안에 있거나 테두리에 닿음
    var nx = Math.max(o.x, Math.min(o.x + o.w, x)), ny = Math.max(o.y, Math.min(o.y + o.h, y));
    return Math.sqrt(Math.pow(x - nx, 2) + Math.pow(y - ny, 2)) <= r;
  }
  // 도구 줄 맞추기(Erase.sync 가 부른다) — 형광펜이면 색 단추 자리에 형광 세 색, 화이트면 붓 · 네모 단추, 밀대 범위는 도구마다
  function sync(v, tool, mode) {
    var all = function (q) { return Array.prototype.slice.call(v.querySelectorAll(q)); };
    all('[data-pp-colors] [data-pp-color]').forEach(function (b) {
      var hl = MARKERS.indexOf(b.getAttribute('data-pp-color')) >= 0;
      if (b.hidden !== (hl !== (tool === 'marker'))) { b.hidden = hl !== (tool === 'marker'); }
    });
    var modes = v.querySelector('[data-pp-white-modes]'), slider = v.querySelector('[data-pp-width-slider]'), range = v.querySelector('[data-pp-width-range]');
    if (modes) { modes.hidden = tool !== 'white'; }
    if (slider && tool === 'white' && mode === 'rect') { slider.hidden = true; }
    all('[data-pp-wmode]').forEach(function (b) { var on = String(b.getAttribute('data-pp-wmode') === mode); if (b.getAttribute('aria-pressed') !== on) { b.setAttribute('aria-pressed', on); } });
    var r = RANGE[own({ tool: tool }) ? tool : 'pen'];
    if (range) { ['min', 'max', 'step'].forEach(function (k) { if (range.getAttribute(k) !== String(r[k])) { range.setAttribute(k, String(r[k])); } }); }
    if (range && range.getAttribute('aria-label') !== r.label) { range.setAttribute('aria-label', r.label); }
  }

  window.FomsPenWhite = { MARKERS: MARKERS, WHITE: WHITE, RANGE: RANGE, init: init, get: get, set: set, start: start, box: box, ok: ok, small: small, drag: drag, svg: svg, fill2d: fill2d, hit: hit, sync: sync };
})();
