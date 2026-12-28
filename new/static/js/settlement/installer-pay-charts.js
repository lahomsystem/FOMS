/**
 * 정산 대시보드 · 탭 "설치 시공비" — [그래프 보기 ▾] 접기(기본 접힘) · 그래프 셋.
 * 시안: docs/design/mockups/settlement-installer-pay.html 95~112줄(틀) · 794~815줄(그리는 코드) · 1017~1021줄(펴고 접기).
 *
 *   시공자별 금액 — 합계(서버 `total`) 많은 순 한 색 가로 막대, 막대 끝에 금액. 왼쪽 칸이 두 줄 높이.
 *   날짜별 금액   — 하루마다 시공비(5자 채움 · AS 포함) · 운임 · 추가를 쌓은 세로 막대. 칸 비율 1 : 1.6.
 *   제품 분류별 비중 — 분류마다 시공비 몫, 한 색 가로 막대, 막대 끝에 %.
 * 틀(카드 · 제목 · 설명 · 범례)은 이 파일이 직접 만들어 그래프 자리 안에 넣는다. 템플릿에는 아래 두 훅만 있으면 된다.
 * 그림 도구 없이 SVG 를 직접 그린다. 서버가 준 사람 · 날 · 줄 금액을 더해서 보여 주기만 한다(돈 규칙 셈 없음).
 * 색 · 글자 크기는 CSS 클래스로만 준다(static/css/settlement/settlement-installer-pay-charts.css).
 */
(function () {
  'use strict';

  /* 템플릿과 맞닿는 훅 이름은 여기 한 곳에만 둔다. 바뀌면 이 두 줄만 고친다. */
  var HOOK = {
    root: '[data-settlement-ip-charts]',          // 그래프 자리(처음엔 hidden). 안은 이 파일이 채운다.
    toggle: '[data-settlement-ip-charts-toggle]'  // [그래프 보기 ▾] 단추
  };

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;
  var NS = 'http://www.w3.org/2000/svg';
  var SERIES = [{ k: 'work', name: '시공비' }, { k: 'fr', name: '운임' }, { k: 'extra', name: '추가' }];
  var DAY_SUB = { day: '고른 날만 채워집니다', month: '월 보기는 하루씩 보여 줍니다' };
  var lastCtx = null, resizeTimer = 0;

  function svgEl(tag, attrs, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, String(attrs[k])); });
    if (text !== undefined) n.textContent = String(text);
    return n;
  }

  /** 데이터 끝만 둥근 막대. dir 'h' = 오른쪽 끝, 'v' = 위쪽 끝(시안 745~750줄). */
  function barPath(x, y, w, h, r, dir, round) {
    r = round ? Math.min(r, (dir === 'h' ? h : w) / 2, dir === 'h' ? w : h) : 0;
    if (!r) return 'M' + x + ',' + y + 'h' + w + 'v' + h + 'h' + (-w) + 'z';
    if (dir === 'h') return 'M' + x + ',' + y + 'h' + (w - r) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + r + 'v' + (h - 2 * r) + 'a' + r + ',' + r + ' 0 0 1 ' + (-r) + ',' + r + 'h' + (-(w - r)) + 'z';
    return 'M' + x + ',' + (y + h) + 'v' + (-(h - r)) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + (-r) + 'h' + (w - 2 * r) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + r + 'v' + (h - r) + 'z';
  }

  /** 마우스 · 초점용 칸. tip = { title, rows: [[이름, 글, 색 번호?]] }. */
  function hitGroup(tip) {
    var g = svgEl('g', { tabindex: 0, 'class': 's-ipc-hit' });
    g.__tip = tip;
    g.setAttribute('aria-label', tip.title + ' ' + tip.rows.map(function (r) { return r[0] + ' ' + r[1]; }).join(', '));
    return g;
  }

  function svgBox(box, W, H, label) {
    var svg = svgEl('svg', { width: W, height: H, viewBox: '0 0 ' + W + ' ' + H, role: 'img', 'aria-label': label });
    box.textContent = '';
    box.appendChild(svg);
    return svg;
  }

  function emptyBox(box, text) { box.textContent = ''; box.appendChild(el('div', 's-ipc-empty', text)); }

  /** 가로 막대(시안 754~772줄). 시공자별은 칸 28 · 막대 16, 분류별은 칸 40 · 막대 22. */
  function hbar(box, rows, o, endText, label) {
    var W = Math.max(320, box.clientWidth || 380), pitch = o.pitch, thick = o.thick, top = 4;
    var longest = rows.reduce(function (m, r) { return Math.max(m, String(r.label).length); }, 0);
    var labelW = Math.min(Math.floor(W * 0.4), Math.max(o.labelW, longest * 15 + 6));
    var plotW = W - labelW - o.endW, max = Math.max(1, Math.max.apply(null, rows.map(function (r) { return r.v; })));
    var svg = svgBox(box, W, rows.length * pitch + 8, label);
    rows.forEach(function (r, i) {
      var y = top + i * pitch + (pitch - thick) / 2, w = Math.max(0, r.v) / max * plotW, ty = y + thick / 2 + 5;
      var g = hitGroup(r.tip);
      add(g, svgEl('rect', { x: 0, y: y - (pitch - thick) / 2, width: W, height: pitch, 'class': 's-ipc-hitbg' }),
        svgEl('text', { x: labelW - 10, y: ty, 'text-anchor': 'end', 'class': 's-ipc-text s-ipc-text--name' }, r.label));
      if (w > 0) g.appendChild(svgEl('path', { d: barPath(labelW, y, Math.max(1, w), thick, 4, 'h', true), 'class': 's-ipc-bar s-ipc-bar--1' }));
      g.appendChild(svgEl('text', { x: labelW + w + 8, y: ty, 'class': 's-ipc-text s-ipc-text--val' }, endText(r)));
      svg.appendChild(g);
    });
  }

  function niceStep(raw) {
    var p = Math.pow(10, Math.floor(Math.log10(Math.max(1, raw)))), f = raw / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
  }

  function tickText(v) { return v === 0 ? '0' : won(v / 10000) + '만'; }

  /** 세로 쌓음 막대(시안 773~792줄). 눈금 간격은 시안 규칙, 너무 촘촘해지면 알맞은 간격으로. */
  function vbar(box, cols, label) {
    var W = Math.max(360, box.clientWidth || 600), H = 230, left = 54, bottom = 26, top = 10, right = 6;
    var plotW = W - left - right, plotH = H - bottom - top;
    var rawMax = Math.max(1, Math.max.apply(null, cols.map(function (c) { return c.total; })));
    var step = rawMax > 2000000 ? 1000000 : rawMax > 800000 ? 500000 : 200000;
    if (rawMax / step > 6) step = niceStep(rawMax / 4);
    var max = Math.ceil(rawMax / step) * step, svg = svgBox(box, W, H, label);
    for (var v = 0; v <= max; v += step) {
      var gy = top + plotH - v / max * plotH;
      add(svg, svgEl('line', { x1: left, x2: W - right, y1: gy, y2: gy, 'class': 's-ipc-grid' }),
        svgEl('text', { x: left - 8, y: gy + 5, 'text-anchor': 'end', 'class': 's-ipc-text' }, tickText(v)));
    }
    var slot = plotW / cols.length, bw = Math.max(4, Math.min(24, slot - 2));
    cols.forEach(function (c, i) {
      var x = left + i * slot + (slot - bw) / 2, yb = top + plotH, g = hitGroup(c.tip);
      g.appendChild(svgEl('rect', { x: left + i * slot, y: top, width: slot, height: plotH, 'class': 's-ipc-hitbg' }));
      var live = c.segs.filter(function (s) { return s.v > 0; });
      live.forEach(function (s, idx) {
        var h = s.v / max * plotH, gap = idx > 0 ? 2 : 0;
        g.appendChild(svgEl('path', { d: barPath(x, yb - h, bw, Math.max(1, h - gap), 4, 'v', idx === live.length - 1), 'class': 's-ipc-bar s-ipc-bar--' + s.n }));
        yb -= h;
      });
      svg.appendChild(g);
      if (i % (c.every || 3) === 0) svg.appendChild(svgEl('text', { x: x + bw / 2, y: H - 6, 'text-anchor': 'middle', 'class': 's-ipc-text' }, c.tick));
    });
  }

  /* ═══════════════ 틀(시안 995~999줄) ═══════════════ */

  function card(cls, title, sub) {
    var c = el('div', 's-ipc-card' + (cls ? ' ' + cls : ''));
    add(c, el('h3', 's-ipc-title', title), el('div', 's-ipc-sub', sub));
    return c;
  }

  /** 그래프 자리를 처음 한 번 채운다. 자리가 새로 바뀌었으면 다시 만든다. */
  function frame(root) {
    if (root.__ipc && root.contains(root.__ipc.wrap)) return root.__ipc;
    var wrap = el('div', 's-ipc'), c1 = card('s-ipc-card--tall', '시공자별 금액', '시공비 + 운임 + 추가 · 많은 순 · 줄에 올리면 나눠서 보입니다');
    var c2 = card('', '날짜별 금액', DAY_SUB.month), c3 = card('', '제품 분류별 비중', '시공비 기준 · 줄에 올리면 금액이 나옵니다');
    var legend = el('div', 's-ipc-legend');
    SERIES.forEach(function (s, i) { add(legend, add(el('span', ''), el('i', 's-ipc-sw s-ipc-sw--' + (i + 1)), s.name)); });
    var f = { wrap: wrap, people: el('div', 's-ipc-box'), days: el('div', 's-ipc-box'), cats: el('div', 's-ipc-box'),
      dayTitle: c2.querySelector('.s-ipc-title'), daySub: c2.querySelector('.s-ipc-sub'), legend: legend, tip: el('div', 's-ipc-tip') };
    f.tip.hidden = true;
    f.tip.setAttribute('role', 'tooltip');
    add(c1, f.people); add(c2, legend, f.days); add(c3, f.cats);
    add(wrap, c1, c2, c3, f.tip);
    root.textContent = '';
    root.appendChild(wrap);
    root.__ipc = f;
    return f;
  }

  /* ═══════════════ 자료 → 그래프 줄 ═══════════════ */

  function dayParts(d) {
    var asSum = (d.as_lines || []).reduce(function (s, a) { return s + (a.absent || (a.checks || []).length ? 0 : Number(a.amount || 0)); }, 0);
    var own = function (key) { return P.manualSum ? P.manualSum(d, key) : 0; };   // 직접 넣은 줄(installer-pay-detail-manual.js)
    return { work: Number(d.product_amount || 0) + Number(d.fill || 0) + asSum + own('work'), fr: Number(d.freight || 0) + own('freight'), extra: Number(d.extras_total || 0) };
  }

  function partsTip(title, o) {
    var rows = SERIES.map(function (s, i) { return [s.name, won(o[s.k]) + '원', i + 1]; });
    rows.push(['합계', won(o.work + o.fr + o.extra) + '원']);
    return { title: title, rows: rows };
  }

  /** 연 보기(시안 803~805줄): 한 달씩 12칸. 달마다 시공비 · 운임 · 추가를 색으로 쌓는다(ctx.year.data.months). */
  function drawYear(ctx, f, fs) {
    var yd = ctx.year && ctx.year.data;
    if (!yd || !(yd.months || []).length) { [f.people, f.days, f.cats].forEach(function (c) { emptyBox(c, '이 해에는 시공 내역이 없습니다.'); }); return; }
    var year = yd.year || (fs && fs.year), byM = {}, cols = [];
    yd.months.forEach(function (m) { byM[m.month] = m; });
    for (var m = 1; m <= 12; m += 1) {
      var o = byM[year + '-' + String(m).padStart(2, '0')] || {}, title = year + '년 ' + m + '월';
      var parts = { work: Number(o.construction || 0), fr: Number(o.freight || 0), extra: Number(o.extras || 0) };
      var t = parts.work + parts.fr + parts.extra, tip = t > 0 ? partsTip(title, parts) : { title: title, rows: [['시공 없음', '']] };
      if (t > 0) tip.rows.push(['상태', o.closed ? '마감한 달' : '마감 전(지금 셈)']);
      cols.push({ tick: m + '월', every: 1, total: t, segs: [{ v: parts.work, n: 1 }, { v: parts.fr, n: 2 }, { v: parts.extra, n: 3 }], tip: tip });
    }
    vbar(f.days, cols, '월별 금액 세로 막대 그래프');
    var rows1 = (yd.people || []).slice().sort(function (a, b) { return Number(b.total || 0) - Number(a.total || 0); }).map(function (p) {
      return { label: p.name, v: Number(p.total || 0), tip: { title: p.name, rows: [['합계', won(p.total) + '원', 1], ['실지급액', won(p.net) + '원']] } };
    });
    if (rows1.length) hbar(f.people, rows1, { labelW: 46, pitch: 28, thick: 16, endW: 88 }, function (r) { return won(r.v); }, '시공자별 금액 가로 막대 그래프');
    else emptyBox(f.people, '이 해에는 시공 내역이 없습니다.');
    emptyBox(f.cats, '제품 분류별 비중은 월이나 일을 고르면 볼 수 있습니다.');
  }

  function drawAll(ctx, root) {
    var f = frame(root), fs = P.filterState ? P.filterState(ctx) : null, mode = (fs && fs.mode) || 'month';
    var people = (ctx.state.data && ctx.state.data.people) || [];
    f.dayTitle.textContent = mode === 'year' ? '월별 금액' : '날짜별 금액';
    f.daySub.textContent = mode === 'year' ? '한 달씩 보여 줍니다' : (DAY_SUB[mode] || DAY_SUB.month);
    if (mode === 'year') { drawYear(ctx, f, fs); return; }
    if (!people.length) { [f.people, f.days, f.cats].forEach(function (c) { emptyBox(c, '이 기간에는 시공 내역이 없습니다.'); }); return; }
    var rows1 = people.slice().sort(function (a, b) { return Number(b.total || 0) - Number(a.total || 0); }).map(function (p) {
      var tip = { title: p.worker, rows: [['시공비', won(p.construction) + '원', 1], ['운임', won(p.freight) + '원', 2], ['추가', won(p.extras) + '원', 3]] };
      if (Number(p.adjustment)) tip.rows.push(['지난달 조정', P.signed ? P.signed(p.adjustment) + '원' : won(p.adjustment)]);
      tip.rows.push(['합계', won(p.total) + '원']);
      return { label: p.worker, v: Number(p.total || 0), tip: tip };
    });
    hbar(f.people, rows1, { labelW: 46, pitch: 28, thick: 16, endW: 88 }, function (r) { return won(r.v); }, '시공자별 금액 가로 막대 그래프');

    var byDay = {}, byCat = {};
    people.forEach(function (p) {
      (p.days || []).forEach(function (d) {
        var o = byDay[d.day] = byDay[d.day] || { work: 0, fr: 0, extra: 0 }, x = dayParts(d);
        o.work += x.work; o.fr += x.fr; o.extra += x.extra;
        (d.lines || []).forEach(function (l) {
          if (l.amount == null || (l.checks || []).length) return;
          var k = l.category || '분류 없음';
          byCat[k] = (byCat[k] || 0) + Number(l.amount || 0);
        });
      });
    });
    var month = ctx.state.month, n = P.daysInMonth(month), cols = [];
    for (var d = 1; d <= n; d += 1) {
      var key = month + '-' + String(d).padStart(2, '0'), o = byDay[key] || { work: 0, fr: 0, extra: 0 };
      var t = o.work + o.fr + o.extra, title = P.shortDay(key) + ' (' + P.weekday(key) + ')';
      cols.push({ tick: d, total: t, segs: [{ v: o.work, n: 1 }, { v: o.fr, n: 2 }, { v: o.extra, n: 3 }],
        tip: t > 0 ? partsTip(title, o) : { title: title, rows: [['시공 없음', '']] } });
    }
    vbar(f.days, cols, '날짜별 금액 세로 막대 그래프');

    var cats = Object.keys(byCat).filter(function (k) { return byCat[k] > 0; });
    var tot = cats.reduce(function (s, k) { return s + byCat[k]; }, 0);
    if (!tot) { emptyBox(f.cats, '시공비가 잡힌 제품이 없습니다.'); return; }
    var rows3 = cats.sort(function (a, b) { return byCat[b] - byCat[a]; }).map(function (k) {
      var pct = (byCat[k] / tot * 100).toFixed(1) + '%';
      return { label: k, v: byCat[k], pct: Math.round(byCat[k] / tot * 100) + '%', tip: { title: k, rows: [['시공비', won(byCat[k]) + '원 · ' + pct, 1]] } };
    });
    hbar(f.cats, rows3, { labelW: 78, pitch: 40, thick: 22, endW: 74 }, function (r) { return r.pct; }, '제품 분류별 비중 가로 막대 그래프');
  }

  /* ═══════════════ 값 풍선 ═══════════════ */

  function showTip(f, g, evt) {
    if (!g.__tip) return;
    var tip = f.tip;
    tip.textContent = '';
    tip.appendChild(el('b', '', g.__tip.title));
    g.__tip.rows.forEach(function (r) {
      var line = el('div', 's-ipc-tip-row');
      if (r[2]) line.appendChild(el('i', 's-ipc-sw s-ipc-sw--' + r[2]));
      add(line, r[0] + (r[1] ? ' ' + r[1] : ''));
      tip.appendChild(line);
    });
    var box = f.wrap.getBoundingClientRect(), at = evt && evt.clientX ? { x: evt.clientX, y: evt.clientY } : null;
    if (!at) { var r = g.getBoundingClientRect(); at = { x: r.left + r.width / 2, y: r.top }; }
    var zoom = parseFloat(window.getComputedStyle(document.body).zoom) || 1;
    tip.style.setProperty('--tx', Math.round((at.x - box.left) / zoom + 14) + 'px');
    tip.style.setProperty('--ty', Math.round((at.y - box.top) / zoom + 14) + 'px');
    tip.hidden = false;
  }

  function hideTip(root) { if (root.__ipc) root.__ipc.tip.hidden = true; }

  /** 펴고 접은 모양(자리의 hidden · 단추 글 · aria-expanded)을 상태에 맞춘다(시안 1017~1021줄). */
  function syncOpen(ctx, root, toggle) {
    var open = !!ctx.state.chartsOpen;
    root.hidden = !open;
    toggle.setAttribute('aria-expanded', String(open));
    toggle.textContent = open ? '그래프 접기 ▴' : '그래프 보기 ▾';
  }

  function bindOnce(ctx) {
    var root = ctx.root.querySelector(HOOK.root), toggle = ctx.root.querySelector(HOOK.toggle);
    if (!root || !toggle || ctx.chartsBound) return;
    ctx.chartsBound = true;
    toggle.addEventListener('click', function () {
      ctx.state.chartsOpen = !ctx.state.chartsOpen;
      syncOpen(ctx, root, toggle);
      if (ctx.state.chartsOpen) drawAll(ctx, root); else hideTip(root);
    });
    var over = function (e) { var g = e.target.closest && e.target.closest('.s-ipc-hit'); if (g && root.__ipc) showTip(root.__ipc, g, e); else hideTip(root); };
    root.addEventListener('mousemove', over);
    root.addEventListener('mouseleave', function () { hideTip(root); });
    root.addEventListener('focusin', function (e) { var g = e.target.closest('.s-ipc-hit'); if (g && root.__ipc) showTip(root.__ipc, g, null); });
    root.addEventListener('focusout', function () { hideTip(root); });
  }

  /** 창 크기가 바뀌면 열려 있는 그래프만 폭에 맞춰 다시 그린다. */
  window.addEventListener('resize', function () {
    window.clearTimeout(resizeTimer);
    resizeTimer = window.setTimeout(function () {
      var root = lastCtx && lastCtx.root.querySelector(HOOK.root);
      if (root && lastCtx.state.chartsOpen && !root.hidden) drawAll(lastCtx, root);
    }, 150);
  });

  /** 달 화면을 그릴 때마다 부른다(installer-pay-close.js 의 renderClose). 접혀 있으면 그리지 않는다. */
  P.renderCharts = function (ctx) {
    lastCtx = ctx;
    bindOnce(ctx);
    var root = ctx.root.querySelector(HOOK.root), toggle = ctx.root.querySelector(HOOK.toggle);
    if (!root || !toggle) return;
    syncOpen(ctx, root, toggle);
    if (ctx.state.chartsOpen) drawAll(ctx, root);
  };

  P.charts = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
