/**
 * 완료 탭 사진 보기 창 — 사진 크게 · 작게 보기(사장님 2026-12-15 "사진 zoom in/out 되게 · PC, 모바일 둘 다").
 * PC: 마우스 휠 · 두 번 누르기 · − + 단추 · 키보드 + − 0, 크게 본 뒤에는 끌어서 옮긴다.
 * 폰: 두 손가락으로 벌리고 오므리기 · 두 번 톡, 크게 본 뒤에는 한 손가락으로 옮긴다.
 * viewer.js 가 사진을 그릴 때마다 ns.attachZoom(frame) 을 부른다(다른 사진으로 넘기면 원래 크기로 돌아간다).
 * 확대 값은 frame 의 CSS 변수로만 둔다 — 중간 크기 그림을 원본으로 바꿔 끼워도 그대로 이어진다.
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var MAX = 6;
  var STEP = 1.5;
  var DOUBLE = 2.5;
  var cur = null;

  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  /** 화면 좌표 → 사진 칸 가운데 기준 CSS 좌표(앱 확대 · 축소(html zoom)가 있어도 맞게 비율로 바꾼다). */
  function local(s, clientX, clientY) {
    var r = s.frame.getBoundingClientRect();
    var k = r.width ? s.frame.clientWidth / r.width : 1;
    return { x: (clientX - r.left - r.width / 2) * k, y: (clientY - r.top - r.height / 2) * k, k: k };
  }

  function apply(s) {
    if (s.z <= 1.001) { s.z = 1; s.x = 0; s.y = 0; }
    var mx = s.frame.clientWidth * (s.z - 1) / 2;
    var my = s.frame.clientHeight * (s.z - 1) / 2;
    s.x = clamp(s.x, -mx, mx);
    s.y = clamp(s.y, -my, my);
    s.frame.style.setProperty('--cmp-z', String(s.z));
    s.frame.style.setProperty('--cmp-zx', s.x + 'px');
    s.frame.style.setProperty('--cmp-zy', s.y + 'px');
    s.frame.classList.toggle('is-zoomed', s.z > 1);
    if (s.bar) {
      s.bar.querySelector('[data-zoom-level]').textContent = Math.round(s.z * 100) + '%';
      s.bar.querySelector('[data-zoom="out"]').disabled = s.z <= 1;
      s.bar.querySelector('[data-zoom="in"]').disabled = s.z >= MAX;
    }
  }

  /** p(가운데 기준 좌표)를 손가락 · 마우스 밑에 그대로 둔 채 배율만 바꾼다. */
  function zoomAt(s, p, z) {
    var next = clamp(z, 1, MAX);
    var f = next / s.z;
    s.x = p.x - (p.x - s.x) * f;
    s.y = p.y - (p.y - s.y) * f;
    s.z = next;
    apply(s);
  }
  function zoomCenter(s, z) { zoomAt(s, { x: 0, y: 0 }, z); }
  function toggle(s, p) { if (s.z > 1) { s.z = 1; apply(s); } else zoomAt(s, p, DOUBLE); }

  function barHtml() {
    return '<button type="button" data-zoom="out" aria-label="작게 보기">&minus;</button>' +
      '<button type="button" class="is-level" data-zoom="reset" aria-label="원래 크기로" data-zoom-level>100%</button>' +
      '<button type="button" data-zoom="in" aria-label="크게 보기">+</button>';
  }

  function bind(s) {
    var f = s.frame;
    var pts = {};
    var pinch = null;
    var pan = null;
    var tap = { t: 0, x: 0, y: 0 };
    var moved = false;
    var lastType = 'mouse';

    f.addEventListener('wheel', function (e) {
      e.preventDefault();
      if (e.target.closest('.foms-cmp-viewer__zoom')) return;
      zoomAt(s, local(s, e.clientX, e.clientY), s.z * Math.exp(-e.deltaY * 0.0015));
    }, { passive: false });
    f.addEventListener('dragstart', function (e) { e.preventDefault(); });
    // 폰 두 번 톡은 아래 pointerup 이 맡는다 — 브라우저가 dblclick 도 함께 보내면 두 번 바뀌어 제자리로 돌아온다.
    f.addEventListener('dblclick', function (e) { if (lastType === 'mouse' && !e.target.closest('.foms-cmp-viewer__zoom')) toggle(s, local(s, e.clientX, e.clientY)); });

    f.addEventListener('pointerdown', function (e) {
      if (e.target.closest('.foms-cmp-viewer__zoom')) return;  // − 100% + 단추는 사진 옮기기로 세지 않는다
      lastType = e.pointerType || 'mouse';
      if (e.pointerType === 'mouse' && e.button !== 0) return;
      pts[e.pointerId] = { x: e.clientX, y: e.clientY };
      try { f.setPointerCapture(e.pointerId); } catch (err) { /* 이미 놓은 손가락 */ }
      var ids = Object.keys(pts);
      moved = false;
      if (ids.length === 2) {
        var a = pts[ids[0]], b = pts[ids[1]];
        pinch = { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, z: s.z, mid: local(s, (a.x + b.x) / 2, (a.y + b.y) / 2) };
        pan = null;
      } else if (ids.length === 1 && s.z > 1) {
        pan = { x: e.clientX, y: e.clientY, sx: s.x, sy: s.y };
        f.classList.add('is-panning');
      }
    });
    f.addEventListener('pointermove', function (e) {
      if (!pts[e.pointerId]) return;
      pts[e.pointerId] = { x: e.clientX, y: e.clientY };
      var ids = Object.keys(pts);
      if (pinch && ids.length >= 2) {
        var a = pts[ids[0]], b = pts[ids[1]];
        var mid = local(s, (a.x + b.x) / 2, (a.y + b.y) / 2);
        s.x += mid.x - pinch.mid.x;
        s.y += mid.y - pinch.mid.y;
        pinch.mid = mid;
        zoomAt(s, mid, pinch.z * (Math.hypot(a.x - b.x, a.y - b.y) / pinch.d));
        moved = true;
      } else if (pan) {
        var k = local(s, e.clientX, e.clientY).k;
        if (Math.abs(e.clientX - pan.x) + Math.abs(e.clientY - pan.y) > 4) moved = true;
        s.x = pan.sx + (e.clientX - pan.x) * k;
        s.y = pan.sy + (e.clientY - pan.y) * k;
        apply(s);
      }
    });
    function up(e) {
      if (!pts[e.pointerId]) return;
      delete pts[e.pointerId];
      if (Object.keys(pts).length < 2) pinch = null;
      if (!Object.keys(pts).length) { pan = null; f.classList.remove('is-panning'); }
      // 폰은 dblclick 이 오지 않는 브라우저가 있어 두 번 톡을 직접 센다.
      if (e.type === 'pointerup' && e.pointerType !== 'mouse' && !moved && !pinch) {
        var now = Date.now();
        if (now - tap.t < 320 && Math.abs(e.clientX - tap.x) < 30 && Math.abs(e.clientY - tap.y) < 30) {
          toggle(s, local(s, e.clientX, e.clientY));
          tap.t = 0;
        } else tap = { t: now, x: e.clientX, y: e.clientY };
      }
    }
    f.addEventListener('pointerup', up);
    f.addEventListener('pointercancel', up);

    s.bar.addEventListener('click', function (e) {
      var btn = e.target.closest('[data-zoom]');
      if (!btn) return;
      e.stopPropagation();
      var kind = btn.getAttribute('data-zoom');
      if (kind === 'in') zoomCenter(s, s.z * STEP);
      else if (kind === 'out') zoomCenter(s, s.z / STEP);
      else { s.z = 1; apply(s); }
    });
  }

  ns.attachZoom = function (frame) {
    cur = null;
    if (!frame || !frame.querySelector('img')) return;  // 동영상 · 빈 칸은 크게 보기를 달지 않는다
    var bar = document.createElement('div');
    bar.className = 'foms-cmp-viewer__zoom';
    bar.innerHTML = barHtml();
    frame.appendChild(bar);  // 사진 칸 안 아래쪽(사진만 움직이고 단추 줄은 그 자리)
    var s = { frame: frame, bar: bar, z: 1, x: 0, y: 0 };
    bind(s);
    apply(s);
    cur = s;
  };

  document.addEventListener('keydown', function (e) {
    if (!cur || !cur.frame.isConnected || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target && /^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName)) return;
    if (e.key === '+' || e.key === '=') zoomCenter(cur, cur.z * STEP);
    else if (e.key === '-' || e.key === '_') zoomCenter(cur, cur.z / STEP);
    else if (e.key === '0') { cur.z = 1; apply(cur); }
    else return;
    e.preventDefault();
  });
})();
