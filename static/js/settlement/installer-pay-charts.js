/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ [그래프 보기] 접기(기본 접힘) · 그래프 셋(설계서 §5.4 · 승인 시안 .charts).
 *
 *   ① 기사님별 금액 — 합계(서버 `total`) 많은 순, 한 색 가로 막대, 막대 끝에 금액.
 *   ② 날짜별 금액 — 하루마다 시공비(5자 채움 · AS 포함) · 운임 · 추가를 쌓은 세로 막대. 축은 왼쪽 하나, 격자는 연하게.
 *   ③ 제품 분류별 시공비 — 분류마다 시공비 비중, 한 색 가로 막대, 막대 끝에 %.
 * 바깥 그림 도구 없이 SVG 를 직접 그린다. 막대 끝(데이터 쪽)만 4px 둥글다. 마우스를 올리거나 Tab 으로 가면 값이 뜬다.
 * 그래프는 서버가 준 사람 · 날 · 줄 금액을 **더해서 보여 주기만** 한다(돈 규칙 셈은 없다). 색은 CSS 클래스로만 준다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;
  var NS = 'http://www.w3.org/2000/svg';
  var SERIES = [{ k: 'work', name: '시공비' }, { k: 'fr', name: '운임' }, { k: 'extra', name: '추가' }];

  function svgEl(tag, attrs, text) {
    var n = document.createElementNS(NS, tag);
    Object.keys(attrs || {}).forEach(function (k) { n.setAttribute(k, String(attrs[k])); });
    if (text !== undefined) n.textContent = String(text);
    return n;
  }

  /** 데이터 끝만 둥근 막대. dir 'h' = 오른쪽 끝, 'v' = 위쪽 끝. */
  function barPath(x, y, w, h, r, dir, round) {
    r = round ? Math.min(r, (dir === 'h' ? h : w) / 2, dir === 'h' ? w : h) : 0;
    if (!r) return 'M' + x + ',' + y + 'h' + w + 'v' + h + 'h' + (-w) + 'z';
    if (dir === 'h') return 'M' + x + ',' + y + 'h' + (w - r) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + r + 'v' + (h - 2 * r) + 'a' + r + ',' + r + ' 0 0 1 ' + (-r) + ',' + r + 'h' + (-(w - r)) + 'z';
    return 'M' + x + ',' + (y + h) + 'v' + (-(h - r)) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + (-r) + 'h' + (w - 2 * r) + 'a' + r + ',' + r + ' 0 0 1 ' + r + ',' + r + 'v' + (h - r) + 'z';
  }

  /** 마우스 · 초점용 칸. tip = { title, rows: [[이름, 글, 색 번호?]] }. */
  function hitGroup(tip) {
    var g = svgEl('g', { tabindex: 0, 'class': 's-ip-hit' });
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

  function emptyBox(box, text) { box.textContent = ''; box.appendChild(el('p', 's-ip-chart-empty', text)); }

  function hbar(box, rows, labelW, endText, label) {
    var W = Math.max(320, box.clientWidth || 420), pitch = 30, thick = 16, endW = 96;
    var plotW = W - labelW - endW, max = Math.max(1, Math.max.apply(null, rows.map(function (r) { return r.v; })));
    var svg = svgBox(box, W, rows.length * pitch + 6, label);
    rows.forEach(function (r, i) {
      var y = 3 + i * pitch + (pitch - thick) / 2, w = Math.max(0, r.v) / max * plotW;
      var g = hitGroup(r.tip);
      add(g, svgEl('rect', { x: 0, y: y - (pitch - thick) / 2, width: W, height: pitch, 'class': 's-ip-hitbg' }),
        svgEl('text', { x: labelW - 10, y: y + thick / 2 + 5, 'text-anchor': 'end', 'class': 's-ip-ctext s-ip-ctext--name' }, r.label));
      if (w > 0) g.appendChild(svgEl('path', { d: barPath(labelW, y, Math.max(1, w), thick, 4, 'h', true), 'class': 's-ip-bar s-ip-bar--1' }));
      g.appendChild(svgEl('text', { x: labelW + w + 8, y: y + thick / 2 + 5, 'class': 's-ip-ctext s-ip-ctext--val' }, endText(r)));
      svg.appendChild(g);
    });
  }

  function niceStep(raw) {
    var p = Math.pow(10, Math.floor(Math.log10(Math.max(1, raw)))), f = raw / p;
    return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 5 ? 5 : 10) * p;
  }

  function tickText(v) { return v === 0 ? '0' : v >= 10000 ? won(v / 10000) + '만' : won(v); }

  function vbar(box, cols, label) {
    var W = Math.max(360, box.clientWidth || 600), H = 240, left = 58, bottom = 26, top = 10, right = 6;
    var plotW = W - left - right, plotH = H - bottom - top;
    var rawMax = Math.max(1, Math.max.apply(null, cols.map(function (c) { return c.total; })));
    var step = niceStep(rawMax / 4), max = Math.ceil(rawMax / step) * step;
    var svg = svgBox(box, W, H, label);
    for (var v = 0; v <= max; v += step) {
      var gy = top + plotH - v / max * plotH;
      add(svg, svgEl('line', { x1: left, x2: W - right, y1: gy, y2: gy, 'class': v === 0 ? 's-ip-axis' : 's-ip-gridline' }),
        svgEl('text', { x: left - 8, y: gy + 5, 'text-anchor': 'end', 'class': 's-ip-ctext' }, tickText(v)));
    }
    var slot = plotW / cols.length, bw = Math.max(4, Math.min(24, slot - 4)), every = cols.length > 16 ? 3 : 1;
    cols.forEach(function (c, i) {
      var x = left + i * slot + (slot - bw) / 2, yb = top + plotH;
      var g = hitGroup(c.tip);
      g.appendChild(svgEl('rect', { x: left + i * slot, y: top, width: slot, height: plotH, 'class': 's-ip-hitbg' }));
      var live = c.segs.filter(function (s) { return s.v > 0; });
      live.forEach(function (s, idx) {
        var h = s.v / max * plotH, gap = idx > 0 ? 2 : 0;
        g.appendChild(svgEl('path', { d: barPath(x, yb - h, bw, Math.max(1, h - gap), 4, 'v', idx === live.length - 1), 'class': 's-ip-bar s-ip-bar--' + s.n }));
        yb -= h;
      });
      svg.appendChild(g);
      if (i % every === 0) svg.appendChild(svgEl('text', { x: x + bw / 2, y: H - 6, 'text-anchor': 'middle', 'class': 's-ip-ctext' }, c.tick));
    });
  }

  /* ═══════════════ 자료 → 그래프 줄 ═══════════════ */

  function dayParts(d) {
    var asSum = (d.as_lines || []).reduce(function (s, a) { return s + (a.absent || (a.checks || []).length ? 0 : Number(a.amount || 0)); }, 0);
    return { work: Number(d.product_amount || 0) + Number(d.fill || 0) + asSum, fr: Number(d.freight || 0), extra: Number(d.extras_total || 0) };
  }

  function partsTip(title, o) {
    var rows = SERIES.map(function (s, i) { return [s.name, won(o[s.k]) + '원', i + 1]; });
    rows.push(['합계', won(o.work + o.fr + o.extra) + '원']);
    return { title: title, rows: rows };
  }

  function drawAll(ctx) {
    var root = ctx.root, people = (ctx.state.data && ctx.state.data.people) || [];
    var c1 = root.querySelector('[data-settlement-ip-chart="people"]'), c2 = root.querySelector('[data-settlement-ip-chart="days"]');
    var c3 = root.querySelector('[data-settlement-ip-chart="cats"]');
    if (!c1 || !c2 || !c3) return;
    if (!people.length) { [c1, c2, c3].forEach(function (c) { emptyBox(c, '이 달에는 시공 내역이 없습니다.'); }); return; }
    var rows1 = people.slice().sort(function (a, b) { return Number(b.total || 0) - Number(a.total || 0); }).map(function (p) {
      var tip = { title: p.worker, rows: [['시공비', won(p.construction) + '원', 1], ['운임', won(p.freight) + '원', 2], ['추가', won(p.extras) + '원', 3]] };
      if (Number(p.adjustment)) tip.rows.push(['지난달 조정', P.signed ? P.signed(p.adjustment) + '원' : won(p.adjustment)]);
      tip.rows.push(['합계', won(p.total) + '원']);
      return { label: p.worker, v: Number(p.total || 0), tip: tip };
    });
    hbar(c1, rows1, 84, function (r) { return won(r.v); }, '기사님별 금액 가로 막대 그래프');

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
      var t = o.work + o.fr + o.extra;
      cols.push({ tick: d, total: t, segs: [{ v: o.work, n: 1 }, { v: o.fr, n: 2 }, { v: o.extra, n: 3 }],
        tip: t > 0 ? partsTip(P.shortDay(key) + ' (' + P.weekday(key) + ')', o) : { title: P.shortDay(key) + ' (' + P.weekday(key) + ')', rows: [['시공 없음', '']] } });
    }
    vbar(c2, cols, '날짜별 금액 세로 막대 그래프');

    var cats = Object.keys(byCat).filter(function (k) { return byCat[k] > 0; });
    var tot = cats.reduce(function (s, k) { return s + byCat[k]; }, 0);
    if (!tot) { emptyBox(c3, '시공비가 잡힌 제품이 없습니다.'); return; }
    var rows3 = cats.sort(function (a, b) { return byCat[b] - byCat[a]; }).map(function (k) {
      var pct = (byCat[k] / tot * 100).toFixed(1) + '%';
      return { label: k, v: byCat[k], pct: pct, tip: { title: k, rows: [['시공비', won(byCat[k]) + '원', 1], ['비중', pct]] } };
    });
    hbar(c3, rows3, 110, function (r) { return r.pct; }, '제품 분류별 시공비 가로 막대 그래프');
  }

  /* ═══════════════ 값 풍선 ═══════════════ */

  function showTip(ctx, g, evt) {
    var tip = ctx.root.querySelector('[data-settlement-ip-ctip]'), wrap = ctx.root.querySelector('[data-settlement-ip-charts]');
    if (!tip || !wrap || !g.__tip) return;
    tip.textContent = '';
    tip.appendChild(el('b', '', g.__tip.title));
    g.__tip.rows.forEach(function (r) {
      var line = el('div', 's-ip-tip-row');
      if (r[2]) line.appendChild(el('i', 's-ip-sw s-ip-sw--' + r[2]));
      add(line, r[0] + (r[1] ? ' ' + r[1] : ''));
      tip.appendChild(line);
    });
    var box = wrap.getBoundingClientRect(), at = evt && evt.clientX ? { x: evt.clientX, y: evt.clientY } : null;
    if (!at) { var r = g.getBoundingClientRect(); at = { x: r.left + r.width / 2, y: r.top }; }
    var zoom = parseFloat(window.getComputedStyle(document.body).zoom) || 1;
    tip.style.setProperty('--tx', Math.round((at.x - box.left) / zoom + 14) + 'px');
    tip.style.setProperty('--ty', Math.round((at.y - box.top) / zoom + 14) + 'px');
    tip.hidden = false;
  }

  function hideTip(ctx) { var tip = ctx.root.querySelector('[data-settlement-ip-ctip]'); if (tip) tip.hidden = true; }

  function bindOnce(ctx) {
    if (ctx.chartsBound) return;
    ctx.chartsBound = true;
    var wrap = ctx.root.querySelector('[data-settlement-ip-charts]');
    var toggle = ctx.root.querySelector('[data-settlement-ip-charts-toggle]');
    if (!wrap || !toggle) return;
    toggle.addEventListener('click', function () {
      ctx.state.chartsOpen = !ctx.state.chartsOpen;
      wrap.hidden = !ctx.state.chartsOpen;
      toggle.setAttribute('aria-expanded', String(ctx.state.chartsOpen));
      toggle.textContent = ctx.state.chartsOpen ? '그래프 접기 ▴' : '그래프 보기 ▾';
      if (ctx.state.chartsOpen) drawAll(ctx); else hideTip(ctx);
    });
    var over = function (e) { var g = e.target.closest && e.target.closest('.s-ip-hit'); if (g) showTip(ctx, g, e); else hideTip(ctx); };
    wrap.addEventListener('mousemove', over);
    wrap.addEventListener('mouseleave', function () { hideTip(ctx); });
    wrap.addEventListener('focusin', function (e) { var g = e.target.closest('.s-ip-hit'); if (g) showTip(ctx, g, null); });
    wrap.addEventListener('focusout', function () { hideTip(ctx); });
  }

  /** 달 화면을 그릴 때마다 부른다(installer-pay-close.js 의 renderClose). 접혀 있으면 그리지 않는다. */
  P.renderCharts = function (ctx) {
    bindOnce(ctx);
    if (ctx.state.chartsOpen) drawAll(ctx);
  };

  P.charts = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
