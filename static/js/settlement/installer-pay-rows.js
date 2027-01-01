/**
 * 정산 대시보드 · 탭 "설치 시공비" — 사람별 표 줄(시안 817~844줄) · 연 보기 표(사장님 답 1).
 *
 * 한 사람이 한 줄이고, 지급 방식으로 묶는다. 묶음마다 머리(확인 끝 n/m명) · 사람 줄 · 소계, 맨 아래 전체 합계.
 * - 금액은 서버 값만 쓴다. 모두 보일 때는 서버 `summary`(묶음 소계 · 전체)를 그대로 쓰고, 시공자 · 이름 · 보기 ·
 *   날짜 · 시공 끝으로 줄이 줄면 **보이는 줄의 서버 값을 더하기만** 한다(세금은 셈하지 않고 사람마다 서버가 준 값을 더한다).
 * - 자수 칸은 '자수(최소 N자 포함)' — 서버 `units_filled`(채움 붙은 날은 그날 하루 최소 자수로 셈). N 은 날마다
 *   서버 `min_units`(P.dayMinText) — 한 달에 값이 여럿이거나 연 보기면 '최소 자수'라고만 쓴다.
 * - 맨 앞 칸(확인 끝 · 돈 드림)과 이름 옆 알약은 installer-pay-close.js 의 P.decoratePerson 이 붙인다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var GROUP_ORDER = ['WITHHOLD_3_3', 'VAT_10', 'NONE', 'UNSET'];
  var GROUP_NOTES = {
    WITHHOLD_3_3: '합계에서 3.3%를 뺀 금액을 지급합니다',
    VAT_10: '합계(시공비 · 5자 채움 · 운임 · 추가 모두)에 부가세 10%를 더한 금액을 받습니다',
    NONE: '세금 없이 합계를 그대로 드립니다',
    UNSET: '지급 방식을 정해야 실지급액을 셀 수 있습니다',
  };
  var MONTH_COLS = 10, YEAR_COLS = 17;   // 연: 시공자 · 지급 방식 · 자수 · 열두 달 · 합계 · 실지급액

  function groupKey(type) { return GROUP_ORDER.indexOf(type) >= 0 ? type : 'UNSET'; }
  function nameOf(p) { return p.worker != null ? String(p.worker) : String(p.name || ''); }
  function num(v) { var n = Number(v); return isFinite(n) ? n : 0; } function byName(a, b) { return nameOf(a).localeCompare(nameOf(b), 'ko'); }
  /** 그 사람이 간 고객 가운데 이름에 q 가 든 고객이 있는가(달 · 일 보기 — 연 보기는 날이 없어 시공자 이름만). */
  function hasCustomer(p, q) {
    return (p.days || []).some(function (d) { return (d.lines || []).concat(d.as_lines || [], d.manuals || []).some(function (l) { return String(l.customer_name || '').indexOf(q) >= 0; }); });
  }
  function round1(v) { return Math.round(v * 10) / 10; }
  function unitsText(v) { return v == null ? '—' : P.units(v) + '자'; }
  function numTd(text) { return el('td', 's-ops-num', text); }
  function boldTd(text) { return add(el('td', 's-ops-num'), el('b', '', text)); }
  P.ipGroupKey = groupKey;
  var PILLS = { WITHHOLD_3_3: 's-ip-pill--pt33', VAT_10: 's-ip-pill--tax' };
  /** 지급 방식 알약 — 3.3% 보라 · 세금계산서 파랑(CSS 일꾼 몫), 나머지는 옛 칩. */
  function payPill(key) {
    if (PILLS[key]) return el('span', 's-ip-pill ' + PILLS[key], P.TAX_CHIPS[key]);
    return P.chip(P.TAX_CHIPS[key], key === 'UNSET' ? 'warn' : 'info');
  }

  /** 시공자 여러 명 고르기만 거친 사람(숫자 칸 · 그래프도 쓴다). picked 가 null 이면 모두. */
  P.pickedPeople = function (ctx, list) {
    var picked = ctx.state.picked;
    return (list || []).filter(function (p) { return !picked || picked.indexOf(nameOf(p)) >= 0; });
  };

  /** 표에 보이는 사람 — 고른 시공자 · 이름 찾기 · [확인 안 한 사람만](시안 823줄: 열려 있는 사람은 남긴다). */
  P.visiblePeople = function (ctx, list) {
    var st = ctx.state, q = String(st.query || '').trim(), closed = !!(st.data && st.data.closed);
    return P.workedPeople(ctx, P.pickedPeople(ctx, list)).filter(function (p) {
      if (q && nameOf(p).indexOf(q) < 0 && !hasCustomer(p, q)) return false;   // 시공자 이름 또는 그 사람이 간 고객 이름(12-15)
      if (st.mode !== 'year' && st.view === 'unchecked' && (closed || p.checked) && p.worker_key !== st.panelKey) return false;
      return true;
    });
  };

  /** 서버 합계를 그대로 써도 되는가 — 화면 · 서버 어느 쪽으로도 사람이 줄지 않았을 때만. */
  function whole(ctx) {
    var st = ctx.state;
    if (st.picked || String(st.query || '').trim()) return false;
    if (st.mode === 'year') return true;
    return st.view !== 'unchecked' && st.mode !== 'day' && st.status === 'all';
  }

  /** 사람 자수 — 날짜 · 시공 끝으로 날이 줄었으면 보이는 날의 서버 값을 더한다. */
  function unitsOf(ctx, p) {
    var st = ctx.state;
    if (st.mode === 'month' && st.status === 'all' && p.units_filled != null) return num(p.units_filled);
    return round1((p.days || []).reduce(function (s, d) { return s + num(d.units_filled != null ? d.units_filled : d.units); }, 0));
  }

  function taxOf(p) {
    var t = p.tax && typeof p.tax === 'object' ? p.tax : {};
    return { ded: num(t.tax_income) + num(t.tax_local), vat: num(t.vat) };
  }

  var TAX_NOTE = '세금은 달로 셉니다';
  /** 일 보기 · 시공 끝으로 날이 줄었는가 — 그때는 보이는 날의 서버 금액(days[].total)만 더하고 세금 칸은 비운다. */
  var partial = P.ipPartial = function (ctx) { var st = ctx.state; return st.mode === 'day' || st.status !== 'all'; };
  /** 한 사람 금액 — 달 전체면 서버 사람 값 그대로, 일부만 보이면 보이는 날의 서버 값을 더한다(시안 render1 과 같은 기준). */
  P.ipMoney = function (ctx, p) {
    var t = taxOf(p);
    if (!partial(ctx)) {
      return { construction: num(p.construction), freight: num(p.freight), extras: p.extras == null ? null : num(p.extras),
        adjustment: num(p.adjustment), total: num(p.total), pay: P.netPay(p) == null ? null : num(P.netPay(p)), tax: t.ded, vat: t.vat };
    }
    var s = { construction: 0, freight: 0, extras: 0, adjustment: 0, total: 0, pay: null, tax: 0, vat: 0 };
    (p.days || []).forEach(function (d) {
      var f = num(d.freight) + (P.manualSum ? P.manualSum(d, 'freight') : 0), x = num(d.extras_total), tot = num(d.total);
      s.freight += f; s.extras += x; s.total += tot;
      s.construction += tot - f - x;   // 그날 합계 중 운임 · 추가를 뺀 나머지 = 시공비 + 5자 채움
    });
    return s;
  };

  /** 실지급액 둘째 줄 — 3.3% 묶음은 공제, 세금계산서 묶음은 부가세(시안 816줄 netSub). 전체 줄은 둘 다. */
  function netNote(key, ded, vat) {
    var parts = [];
    if ((key === 'WITHHOLD_3_3' || !key) && ded) parts.push('공제 ' + won(ded));
    if ((key === 'VAT_10' || !key) && vat) parts.push('부가세 ' + won(vat) + ' 포함');
    if (key === 'WITHHOLD_3_3' && !ded) parts.push('공제 0');
    return parts.join(' · ');
  }
  function netTd(pay, note) {
    var td = boldTd(pay == null ? '—' : won(pay));
    if (note) add(td, el('span', 's-ip-sub2', note));
    return td;
  }
  function extraTd(extras, adjustment) {
    var td = numTd(extras == null ? '—' : won(extras));
    if (num(adjustment)) add(td, el('span', 's-ip-small', '조정 ' + won(adjustment)));
    return td;
  }

  function emptyRow(box, text, cols) {
    var td = el('td', 's-empty', text);
    td.colSpan = cols;
    add(box, add(el('tr'), td));
  }

  /** 묶음 머리(시안 830줄) — 사람 수 · 묶음 설명 · 확인 끝(마감한 달은 돈 드림) n/m명. */
  function groupHead(ctx, key, shown, mates, cols) {
    var head = el('td', '', P.TAX_LABELS[key] + ' (' + shown + '명)'), note = GROUP_NOTES[key];
    head.colSpan = cols;
    if (mates) {
      var closed = !!ctx.state.data.closed;
      var done = mates.filter(function (p) { return closed ? (p.paid || p.status === 'PAID') : p.checked; }).length;
      note += ' · ' + (closed ? '돈 드림 ' : '확인 끝 ') + done + '/' + mates.length + '명';
    }
    add(head, el('span', 's-ip-gsub', note));
    return add(el('tr', 's-ip-ghead'), head);
  }

  /* ═══════════════ 달 · 일 표 ═══════════════ */

  function personRow(ctx, p) {
    var tr = el('tr', 's-ip-person'), key = groupKey(p.tax_type), m = P.ipMoney(ctx, p);
    tr.setAttribute('data-settlement-ip-row', p.worker_key);
    var nameTd = el('td', 's-ip-name'), btn = el('button', 's-ip-namebtn', p.worker);
    btn.type = 'button';
    btn.setAttribute('data-settlement-ip-open', p.worker_key);
    btn.setAttribute('aria-label', p.worker + ' 내역 열기');
    add(nameTd, btn);
    if ((p.checks || []).length) {   // 이름 옆 '확인 n건' — 누르면 확인 필요 화면에서 이 사람 카드로
      var chip = el('button', 's-ip-chip s-ip-chip--warn s-ip-issuechip', '확인 ' + p.checks.length + '건');
      chip.type = 'button';
      chip.title = p.checks.join(' · ');
      chip.setAttribute('data-settlement-ip-issues-for', p.worker);
      add(nameTd, ' ', chip);
    }
    var pay = add(el('td', ''), payPill(key));
    add(tr, nameTd, pay, numTd(p.days ? p.days.length + '일' : '—'), numTd(unitsText(unitsOf(ctx, p))),
      add(numTd(won(m.construction)), P.branchSmall ? P.branchSmall(ctx, p) : null), numTd(won(m.freight)), extraTd(m.extras, m.adjustment), boldTd(won(m.total)),
      netTd(m.pay, partial(ctx) ? TAX_NOTE : (m.pay == null ? '' : netNote(key, m.tax, m.vat))));
    if (P.decoratePerson) P.decoratePerson(ctx, p, tr, nameTd);   // 맨 앞 칸 · 지난달 조정 · 알림 알약
    return tr;
  }

  function sumOf(ctx, list) {
    var s = { units_filled: 0, construction: 0, freight: 0, extras: 0, adjustment: 0, total: 0, pay: 0, tax: 0, vat: 0 };
    list.forEach(function (p) {
      var m = P.ipMoney(ctx, p);
      s.units_filled += unitsOf(ctx, p);
      ['construction', 'freight', 'extras', 'adjustment', 'total', 'pay', 'tax', 'vat'].forEach(function (k) { s[k] += num(m[k]); });
    });
    s.units_filled = round1(s.units_filled);
    if (partial(ctx)) s.pay = null;   // 세금 · 실지급액은 달 단위라 일부만 보이는 보기에서는 비운다
    return s;
  }

  /** 소계 · 전체 줄 — 자수 · 시공비 · 운임 · 추가 · 합계 · 실지급액을 다 채우고 공제 · 부가세는 둘째 줄. */
  function sumRow(label, s, cls, note, grand) {   // 전체 줄(grand)은 시안 843 처럼 둘째 줄 없이 숫자만
    var tr = el('tr', cls), lab = el('td', '', label);
    lab.colSpan = grand ? 4 : 3;
    if (!grand) tr.appendChild(el('td'));
    add(tr, lab, numTd(unitsText(s.units_filled)), numTd(won(s.construction)), numTd(won(s.freight)),
      extraTd(s.extras, s.adjustment), boldTd(won(s.total)), netTd(P.netPay(s), grand ? '' : note));
    return tr;
  }

  P.renderRows = function (ctx) {
    var st = ctx.state, data = st.data, rows = ctx.els.rows, foot = ctx.els.foot;
    var all = data.people || [], list = P.visiblePeople(ctx, all), full = whole(ctx) && data.summary;
    swapHead(ctx, null);
    var uh = ctx.els.grid && ctx.els.grid.querySelector('[data-settlement-ip-units-head]');
    if (uh) uh.textContent = unitsHead(all);
    rows.textContent = ''; foot.textContent = ''; st.order = [];
    if (!list.length) { emptyRow(rows, P.workedPeople(ctx, all).length ? '조건에 맞는 시공자가 없습니다.' : '이 기간에는 시공 내역이 없습니다.', MONTH_COLS); return; }
    var groups = (full && data.summary.groups) || {};
    GROUP_ORDER.forEach(function (key) {
      var g = list.filter(function (p) { return groupKey(p.tax_type) === key; })
        .sort(byName);   // 가나다 순으로 고정(12-21 사장님) — 금액이 바뀌어도 자리가 안 움직인다
      if (!g.length) return;
      rows.appendChild(groupHead(ctx, key, g.length, g, MONTH_COLS));   // 확인 끝 n/m 도 걸러진 사람만 센다
      g.forEach(function (p) { st.order.push(p.worker_key); rows.appendChild(personRow(ctx, p)); });
      var s = groups[key] || sumOf(ctx, g);
      rows.appendChild(sumRow(P.TAX_LABELS[key] + ' 소계 (' + g.length + '명)', s, 's-ip-subt',
        partial(ctx) ? TAX_NOTE : netNote(key, num(s.tax), num(s.vat))));
    });
    var tot = full ? data.summary : sumOf(ctx, list);
    foot.appendChild(sumRow('전체 (' + list.length + '명)', tot, 's-ip-grand', '', true));
    P.markOpenRow(ctx);
  };

  function unitsHead(people) {
    var seen = {};
    people.forEach(function (p) { (p.days || []).forEach(function (d) { seen[P.dayMinText(d)] = 1; }); });
    var keys = Object.keys(seen);
    return '자수(최소 ' + (keys.length > 1 ? '자수' : keys[0] || P.dayMinText(null)) + ' 포함)';
  }

  P.markOpenRow = function (ctx) {
    ctx.els.rows.querySelectorAll('tr[data-settlement-ip-row]').forEach(function (tr) {
      tr.classList.toggle('is-open', tr.getAttribute('data-settlement-ip-row') === ctx.state.panelKey);
    });
  };

  /* ═══════════════ 연 보기 — 사람별 열두 달 합계만(확인 끝 · 마감 · 돈 드림 없음) ═══════════════ */

  function monthKeys(year) {
    var out = [];
    for (var m = 1; m <= 12; m += 1) out.push(year + '-' + String(m).padStart(2, '0'));
    return out;
  }

  /** 표 머리를 연 보기 머리로 바꾸고, 달로 돌아오면 원래 머리(확인 끝 칸 훅 포함)를 그대로 되돌린다. */
  function swapHead(ctx, yd) {
    var grid = ctx.els.grid, thead = grid && grid.tHead;
    if (!thead || !thead.rows.length) return;
    ctx.monthHead = ctx.monthHead || thead.rows[0];
    grid.classList.toggle('s-ip-grid--year', !!yd);
    if (!yd) { if (thead.rows[0] !== ctx.monthHead) thead.replaceChild(ctx.monthHead, thead.rows[0]); return; }
    var closed = {};
    (yd.months || []).forEach(function (m) { closed[m.month] = !!m.closed; });
    var tr = add(el('tr'), el('th', '', '시공자'), el('th', '', '지급 방식'), el('th', 's-ops-num', '자수(최소 자수 포함)'));
    monthKeys(yd.year).forEach(function (k, i) {
      var th = el('th', 's-ops-num', (i + 1) + '월');
      if (closed[k]) add(th, el('span', 's-ip-mclosed', '마감'));
      tr.appendChild(th);
    });
    add(tr, el('th', 's-ops-num', '합계'), el('th', 's-ops-num', '실지급액'));
    thead.replaceChild(tr, thead.rows[0]);
  }

  function yearCells(tr, s, keys) {
    keys.forEach(function (k) { var v = (s.months || {})[k]; tr.appendChild(numTd(num(v) ? won(v) : '—')); });
    return add(tr, boldTd(won(s.total)), boldTd(s.net == null ? '—' : won(s.net)));
  }

  function yearSum(list, keys) {
    var s = { units_filled: 0, total: 0, net: 0, months: {} };
    list.forEach(function (p) {
      s.units_filled += num(p.units_filled); s.total += num(p.total); s.net += num(p.net);
      keys.forEach(function (k) { s.months[k] = num(s.months[k]) + num((p.months || {})[k]); });
    });
    s.units_filled = round1(s.units_filled);
    return s;
  }

  function yearSumRow(label, s, keys, cls) {
    var lab = el('td', '', label);
    lab.colSpan = 2;
    return yearCells(add(el('tr', cls), lab, numTd(unitsText(s.units_filled))), s, keys);
  }

  P.renderYearRows = function (ctx) {
    var yd = (ctx.year && ctx.year.data) || {}, rows = ctx.els.rows, foot = ctx.els.foot, st = ctx.state;
    var keys = monthKeys(yd.year || st.year), all = yd.people || [], list = P.visiblePeople(ctx, all);
    swapHead(ctx, { year: yd.year || st.year, months: yd.months || [] });
    rows.textContent = ''; foot.textContent = ''; st.order = [];
    if (!list.length) { emptyRow(rows, all.length ? '조건에 맞는 시공자가 없습니다.' : '이 해에는 시공 내역이 없습니다.', YEAR_COLS); return; }
    GROUP_ORDER.forEach(function (key) {
      var g = list.filter(function (p) { return groupKey(p.pay_type) === key; })
        .sort(byName);
      if (!g.length) return;
      rows.appendChild(groupHead(ctx, key, g.length, null, YEAR_COLS));
      g.forEach(function (p) {
        var pay = add(el('td', ''), payPill(key));
        var tr = add(el('tr', 's-ip-person s-ip-yrow'), add(el('td', 's-ip-name'), el('span', 's-ip-yname', p.name)), pay,
          numTd(unitsText(p.units_filled)));
        rows.appendChild(yearCells(tr, p, keys));
      });
      rows.appendChild(yearSumRow(P.TAX_LABELS[key] + ' 소계 (' + g.length + '명)', yearSum(g, keys), keys, 's-ip-subt'));
    });
    var tot = yearSum(list, keys);
    if (whole(ctx) && yd.summary) {   // 모두 보이면 서버 합계 그대로
      tot = { units_filled: yd.summary.units_filled, total: yd.summary.total, net: yd.summary.net, months: {} };
      (yd.months || []).forEach(function (m) { tot.months[m.month] = m.total; });
    }
    foot.appendChild(yearSumRow('전체 (' + list.length + '명)', tot, keys, 's-ip-grand'));
  };

  P.rows = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
