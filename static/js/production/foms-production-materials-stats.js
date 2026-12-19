/* 생산 자재 통계 화면(/erp/production/materials/stats) — 보기만.
 * 설계서 docs/specs/2026-12-17-production-materials_SPEC.md §7, 시안 docs/plans/mockups/2026-12-17-production-materials.html 탭 ③(:284-346).
 * 서버 GET /api/production/materials/stats?from&to&factory → {success, data, error}. 기간 · 공장 단추를 누르면 다시 부른다.
 * 화면 글은 T(한글 글) 로 쓰고 영어 계정이면 FomsProdLang 표로 바꾼다. 자재 이름 · 모델 번호 · 고객 이름 · 넣은 사람은 옮기지 않는다(raw). */
(function () {
  'use strict';
  var root = document.querySelector('[data-fms-page]');
  if (!root) { return; }

  var L = window.FomsProdLang || null;
  function T(s, v) {
    if (L && L.t) { return L.t(s, v); }
    return String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; });
  }
  function raw(node) { if (L && L.raw) { L.raw(node); } return node; }
  function safeJsonParse(value, fallback) {
    try { return JSON.parse(value); } catch (e) { return fallback; }
  }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text != null) { node.textContent = text; }
    return node;
  }
  function $(id) { return document.getElementById(id); }

  var presets = safeJsonParse(root.getAttribute('data-fms-presets'), {}) || {};
  var api = root.getAttribute('data-fms-api') || '/api/production/materials/stats';
  var state = { period: 'month', factory: '0', from: '', to: '' };
  var seq = 0;

  // 숫자: 천 단위 쉼표, 소수는 한 자리까지
  function num(n) { return Number(n || 0).toLocaleString('ko-KR', { maximumFractionDigits: 1 }); }
  function one(n) { return Number(n || 0).toFixed(1); }
  function pct(n) { return (n > 0 ? '+' : n < 0 ? '\u2212' : '') + Math.abs(n) + '%'; }

  function range() {
    if (state.period === 'custom') { return { from: state.from, to: state.to }; }
    var p = presets[state.period] || {};
    return { from: p.from || '', to: p.to || '' };
  }
  function periodName(period) {
    if (period.kind === 'month') { return T('{n}월', { n: period.month }); }
    return period.label;
  }
  function compareWord(kind) {
    if (kind === 'month') { return T('지난달보다'); }
    if (kind === 'week') { return T('지난주보다'); }
    return T('지난 기간보다');
  }

  function emptyRow(body, cols, text) {
    var tr = el('tr');
    var td = el('td', 'fms-empty', text);
    td.colSpan = cols;
    tr.appendChild(td);
    body.appendChild(tr);
  }
  function cell(tr, text, cls) { var td = el('td', cls || null, text); tr.appendChild(td); return td; }

  function drawCover(c) {
    var box = $('fmsCover');
    box.textContent = '';
    box.appendChild(document.createTextNode(T('입력률') + ' '));
    box.appendChild(el('b', null, c.pct == null ? '\u2014' : c.pct + '%'));
    box.appendChild(document.createTextNode(' ' + (c.total ? T('(도면 {total}장 중 {done}장)', { total: num(c.total), done: num(c.done) })
      : T('(이 기간에 생산을 마친 주문이 없습니다)'))));
  }

  function kpi(label, value, unit, foot, footCls, valueCls) {
    var box = el('div', 'fms-kpi');
    box.appendChild(label);
    var v = el('div', 'v' + (valueCls ? ' ' + valueCls : ''), value);
    if (unit) { v.appendChild(el('small', null, ' ' + unit)); }
    box.appendChild(v);
    box.appendChild(el('div', 'd' + (footCls ? ' ' + footCls : ''), foot || ''));
    return box;
  }

  function drawKpis(d) {
    var box = $('fmsKpis');
    box.textContent = '';
    var word = compareWord(d.period.kind);
    d.kpis.forEach(function (k) {
      var foot = '';
      var cls = '';
      if (k.change_pct != null) {
        foot = word + ' ' + pct(k.change_pct);
        cls = k.change_pct > 0 ? 'up' : k.change_pct < 0 ? 'dn' : '';
      }
      var card = kpi(raw(el('div', 'l', k.name)), num(k.total), k.unit, foot, cls);
      raw(card.querySelector('small'));
      box.appendChild(card);
    });
    var etc = kpi(el('div', 'l', T('기타')), num(d.etc.total), d.etc.unit, d.etc.names.join(' \u00b7 '));
    raw(etc.querySelector('.d'));
    if (etc.querySelector('small')) { raw(etc.querySelector('small')); }
    box.appendChild(etc);
    box.appendChild(kpi(el('div', 'l', T('평소보다 많이 쓴 주문')), num(d.over_count), T('건'), T('평균의 1.3배 넘음'), '', 'fms-red'));
  }

  function overPill(f) {
    if (f.over == null) { return el('span', null, '\u2014'); }
    if (f.over === 0) { return el('span', 'fms-pill g', T('없음')); }
    return el('span', 'fms-pill ' + (f.over === 1 ? 'a' : 'r'), T('{n}건', { n: f.over }));
  }

  function drawFamilies(d, name) {
    $('fmsFamSub').textContent = T('제품 1개(도면 1장) 기준 평균 · {p}', { p: name });
    var head = $('fmsFamHead');
    var body = $('fmsFamBody');
    head.textContent = '';
    body.textContent = '';
    var tr = el('tr');
    tr.appendChild(el('th', null, T('제품')));
    tr.appendChild(el('th', null, T('만든 개수')));
    d.pinned.forEach(function (m) { tr.appendChild(raw(el('th', null, m.name))); });
    tr.appendChild(el('th', null, T('기타')));
    tr.appendChild(el('th', null, T('1m 당 합계')));
    tr.appendChild(el('th', null, T('많이 쓴 주문')));
    head.appendChild(tr);
    if (!d.families.length) { emptyRow(body, d.pinned.length + 5, T('이 기간에 넣은 자재가 없습니다.')); return; }
    d.families.forEach(function (f) {
      var row = el('tr');
      cell(row, T(f.name));
      cell(row, num(f.sheets));
      d.pinned.forEach(function (m) { cell(row, one(f.per_sheet[String(m.id)])); });
      cell(row, one(f.etc));
      cell(row, f.per_meter == null ? '\u2014' : one(f.per_meter));
      cell(row, '').appendChild(overPill(f));
      body.appendChild(row);
    });
  }

  function drawOver(d) {
    var body = $('fmsOverBody');
    body.textContent = '';
    if (!d.over.length) {
      emptyRow(body, 6, d.families.length ? T('평소보다 많이 쓴 주문이 없습니다.') : T('이 기간에 넣은 자재가 없습니다.'));
      return;
    }
    d.over.forEach(function (o) {
      var row = el('tr', 'warn');
      var a = raw(el('a', 'fms-link', o.customer + ' #' + o.order_id));
      a.href = o.url;
      cell(row, '').appendChild(a);
      cell(row, T(o.family) + (o.drawing_no ? ' \u00b7 ' + T('도면 {n}', { n: o.drawing_no }) : ''), 'l');
      cell(row, num(o.total));
      cell(row, one(o.avg));
      cell(row, pct(o.diff_pct), 'up');
      raw(cell(row, o.by, 'l'));
      body.appendChild(row);
    });
  }

  function drawModels(d, name) {
    $('fmsModelSub').textContent = T('많이 쓴 순 · {p}', { p: name });
    var body = $('fmsModelBody');
    body.textContent = '';
    if (!d.models.length) { emptyRow(body, 3, T('이 기간에 넣은 자재가 없습니다.')); return; }
    d.models.forEach(function (m) {
      var row = el('tr');
      var label = m.pill_kind === 'add' ? T('추가한 자재') : m.pill_kind === 'etc' ? T('기타') : m.pill;
      var pill = el('span', 'fms-pill ' + m.pill_class, label);
      if (m.pill_kind === 'name') { raw(pill); }
      cell(row, '').appendChild(pill);
      raw(cell(row, m.model, 'l'));
      raw(cell(row, num(m.qty) + (m.show_unit ? ' ' + m.unit : '')));
      body.appendChild(row);
    });
  }

  function draw(d) {
    var name = periodName(d.period);
    drawCover(d.coverage);
    drawKpis(d);
    drawFamilies(d, name);
    drawOver(d);
    drawModels(d, name);
  }

  function fail() { $('fmsCover').textContent = T('불러오지 못했습니다. 다시 눌러 주세요.'); }

  async function load() {
    var r = range();
    if (!r.from || !r.to || r.to < r.from) { return; }
    var mine = ++seq;
    var url = api + '?from=' + encodeURIComponent(r.from) + '&to=' + encodeURIComponent(r.to) + '&factory=' + state.factory;
    try {
      var res = await fetch(url, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      var data = await res.json();
      if (mine !== seq) { return; }
      if (!data || !data.success || !data.data) { fail(); return; }
      draw(data.data);
    } catch (e) {
      if (mine === seq) { fail(); }
    }
  }

  function mark(attr, value) {
    [].forEach.call(root.querySelectorAll('[' + attr + ']'), function (b) {
      b.classList.toggle('on', b.getAttribute(attr) === value);
    });
  }

  root.addEventListener('click', function (ev) {
    var b = ev.target.closest('[data-fms-period], [data-fms-factory]');
    if (!b) { return; }
    if (b.hasAttribute('data-fms-factory')) {
      state.factory = b.getAttribute('data-fms-factory');
      mark('data-fms-factory', state.factory);
    } else {
      state.period = b.getAttribute('data-fms-period');
      mark('data-fms-period', state.period);
      var days = $('fmsDays');
      days.hidden = state.period !== 'custom';
      if (state.period === 'custom' && !state.from) {
        var m = presets.month || {};
        state.from = m.from || '';
        state.to = presets.today || m.to || '';
        $('fmsFrom').value = state.from;
        $('fmsTo').value = state.to;
      }
    }
    load();
  });

  root.addEventListener('change', function (ev) {
    if (ev.target.id !== 'fmsFrom' && ev.target.id !== 'fmsTo') { return; }
    state.from = $('fmsFrom').value;
    state.to = $('fmsTo').value;
    load();
  });

  load();
})();
