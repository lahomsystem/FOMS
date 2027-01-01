/**
 * 정산 대시보드 · 탭 "설치 시공비" — 지사(협력사) 기사님 내역 창의 실측비 · 운영비용(수당-002).
 *
 * 지사로 정산하는 분(사람 사전에 `branch` 칸이 있는 분)만 내역 표가 세 묶음으로 나뉜다: 실측 → 시공 · AS → 운영비용.
 * 표 위에는 거점 주소가 비었거나 거리를 못 잰 집이 있다는 알림과 [모두 · 실측만 · 시공 · AS만] 보기, 표 아래에는 세전 · 세후 합계표가 붙는다.
 * 금액을 누르면 고치는 창이 열린다(installer-pay-branch-edit.js). 다른 기사님의 창은 그대로다.
 * 돈 셈은 하지 않는다. 묶음 합계와 세후 금액도 서버가 준 값이다.
 * installer-pay-detail.js 가 창을 다 그린 다음 맨 마지막에 부른다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var URL_BASE = '/api/installer-pay/branch';
  var VIEWS = [['all', '모두'], ['measure', '실측만'], ['install', '시공 · AS만']];
  var WAIT_TIP = '금액이 정해지면 합계에 들어갑니다.';

  function small(text) { return el('span', 's-ipp-small', text); }
  function monthOf(ctx) { return typeof P.closeMonth === 'function' ? P.closeMonth(ctx) : ctx.state.month; }
  function tell(ctx, text) { if (text && typeof P.toast === 'function') P.toast(ctx, text); }
  function button(cls, text, onClick) {
    var b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }

  P.branchUrl = function (ctx, path) { return ((ctx.root && ctx.root.getAttribute('data-settlement-ip-branch-api')) || URL_BASE) + path; };
  /** 거리마다 실측비가 얼마인지 서버에 묻는다. */
  P.branchFees = async function (ctx, rule, kms) {
    var query = ['free_km', 'base', 'step_km', 'step_pay'].map(function (k) { return k + '=' + encodeURIComponent(rule[k]); });
    return (await P.request('GET', P.branchUrl(ctx, '/fee-preview?' + query.concat('kms=' + encodeURIComponent(kms.join(','))).join('&')))).data.rows;
  };

  /** 지금 보는 기간의 실측 줄(일 보기면 그날 것만). */
  function measuresOf(ctx, p) {
    var day = ctx.state.mode === 'day' ? String(ctx.state.day || '') : '';
    return (p.branch.measures || []).filter(function (m) { return !day || m.day === day; });
  }

  /* ═══════════════ 줄 ═══════════════ */

  /** 거리 설명. 예) '85.6km · 80km 이상, 기본 금액'. 직접 넣은 금액이면 거리로 셈한 것이 아니라서 그렇게 적는다. */
  P.branchKmText = function (m, rule) {
    if (m.mode === 'off') return '주지 않기로 했습니다';
    if (m.mode === 'amt') return '금액을 직접 넣었습니다';
    if (m.km == null || !rule) return '';
    var text = Number(m.km).toFixed(1) + 'km · ' + rule.free_km + 'km ';
    if (Math.floor(Number(m.km)) < rule.free_km) return text + '미만';
    return text + '이상, 기본 ' + (Number(m.step) ? '+ ' + won(m.step) : '금액');
  };

  function stateChip(m) {
    if (m.status === 'no_origin') return P.chip('거점 주소 필요', 'warn', WAIT_TIP);
    if (m.status === 'no_distance') return P.chip('거리 확인 필요', 'warn', m.distance_reason || WAIT_TIP);
    if (m.status === 'before') return P.chip('실측 예정', 'info', '실측하는 날이 지나면 합계에 들어갑니다.');
    if (m.status === 'moved') return P.chip('실측일이나 담당자가 바뀜', 'org', '고친 뒤에 주문의 실측일이나 담당자가 바뀌어 합계에서 뺐습니다. 금액을 눌러 확인해 주세요.');
    return null;
  }

  function measureCell(m, rule) {
    var c = el('td'), text = m.status === 'ok' ? P.branchKmText(m, rule) : '';
    var chips = [stateChip(m), m.cancelled && P.chip('취소된 주문', 'vio', '취소된 주문이지만 실측일이 지나 실측비를 넣었습니다. 다녀오지 않았으면 금액을 눌러 [이 집은 주지 않기]를 골라 주세요.'),
      m.trashed && P.chip('휴지통 주문', 'org', '실측한 뒤에 지운 주문입니다.'),
      m.same_house && P.chip('같은 날 같은 집', 'org', '같은 날 같은 주소로 주문이 둘 이상입니다. 한 번만 드릴지 확인해 주세요.'),
      m.same_order && P.chip('실측일이 둘 이상', 'org', '이 주문에는 실측일이 둘 이상 적혀 있어 날마다 한 번씩 셌습니다. 한 번만 다녀왔으면 금액을 눌러 [이 집은 주지 않기]를 골라 주세요.'),
      m.added && P.chip('직접 더한 실측', 'manual'), m.mode && !m.added && P.chip('직접 고침', 'edit')].filter(Boolean);
    if (text) c.appendChild(el('div', '', text));
    if (chips.length) {
      var row = el('div', 's-ipp-chiprow');
      chips.forEach(function (x) { add(row, x, ' '); });
      c.appendChild(row);
    }
    var note = P.editedNote && P.editedNote([{ rec: m.record, what: m.added ? '더함' : '실측비 고침' }]);
    return add(c, note);
  }

  function amountCell(ctx, text, label, open) {
    var c = el('td', 's-ipp-num');
    if (!open || !P.canWrite(ctx, null)) return add(c, el('span', 's-ipp-amt', text));
    var b = button('s-ipp-amtlink', text, open);
    b.setAttribute('aria-label', label);
    return add(c, b);
  }

  /** 칸 차례: (체크) · 날짜 · 주문 · 제품 · 자수 · 시공비 · 추가 · 운임 · 합계. */
  function rowOf(cls, ticked, cells) {
    var tr = el('tr', cls);
    if (ticked) tr.appendChild(el('td', 's-ipt-cell'));
    cells.forEach(function (c) { tr.appendChild(c); });
    return tr;
  }

  function dateCell(day, chip) {
    return add(el('td', 's-ipp-date'), el('b', '', P.shortDay(day)), small('(' + P.weekday(day) + ')'), chip);
  }

  function measureRow(ctx, p, m, ticked) {
    var waiting = m.status === 'no_origin' || m.status === 'no_distance' || m.status === 'moved';
    var text = m.status === 'before' ? '실측 전' : waiting ? '금액 넣기' : won(m.amount);
    var who = add(el('td'), P.orderLink(m.order_id, 's-ipp-oid'), small(m.customer_name || '—'), small(m.address || '—'));
    var open = m.status === 'before' ? null : function () { P.openMeasure(ctx, p, m); };
    var tr = rowOf('s-ipb-row' + (waiting ? ' is-warn' : '') + (m.status === 'before' ? ' is-off' : ''), ticked, [
      dateCell(m.day, P.chip('실측', 'teal')), who, measureCell(m, p.branch.rule), el('td', 's-ipp-num s-ipb-none', '—'),
      amountCell(ctx, text, (m.customer_name || '주문 ' + m.order_id) + ' 실측비 고치기', open),
      el('td', 's-ipb-none'), el('td', 's-ipb-none'), el('td', 's-ipp-num s-ipp-tot', m.amount == null ? '' : won(m.amount))]);
    tr.setAttribute('data-ipb-measure', m.order_id + '|' + m.day);
    return tr;
  }

  function monthlyRow(ctx, p, ticked) {
    var fee = p.branch.monthly, month = monthOf(ctx), only = fee && fee.entry_id;
    var what = add(el('td'), only ? P.chip('이 달만 고침', 'edit') : el('div', '', fee ? '정한 금액 그대로' : '아직 정하지 않았습니다'),
      only && P.editedNote ? P.editedNote([{ rec: fee.record, what: '운영비용 고침' }]) : fee && fee.reason ? small(fee.reason) : null);
    return rowOf('s-ipb-row is-fee', ticked, [
      add(el('td', 's-ipp-date'), el('b', '', P.monthLabel(month)), add(el('div'), P.chip('운영비용', 'vio'))), add(el('td'), '달마다 한 번'), what,
      el('td', 's-ipp-num s-ipb-none', '—'), amountCell(ctx, fee ? won(fee.amount) : '금액 넣기', '운영비용 고치기', function () { P.openMonthly(ctx, p); }),
      el('td', 's-ipb-none'), el('td', 's-ipb-none'), el('td', 's-ipp-num s-ipp-tot', fee ? won(fee.amount) : '')]);
  }

  /** 묶음 하나 = 머리 줄이 든 tbody. part 는 [보기] 가 감출 때 쓴다. */
  function group(part, title, sum, ncol, extra) {
    var body = el('tbody', 's-ipb-part'), td = el('td', '', title), tr = el('tr', 's-ipb-head');
    body.setAttribute('data-ipb-part', part);
    td.colSpan = ncol;
    if (sum != null) td.appendChild(el('span', 's-ipb-sum', won(sum) + '원'));
    if (extra) td.appendChild(extra);
    return add(body, add(tr, td));
  }

  function jobCount(p) {
    return (p.days || []).reduce(function (n, d) {
      return n + ['lines', 'as_lines', 'remake_lines', 'manuals'].reduce(function (s, k) { return s + (d[k] || []).length; }, 0);
    }, 0);
  }

  /* ═══════════════ 표 위 알림 · 보기 ═══════════════ */

  /** 거리를 못 잰 집을 거점에서 지금 잰다. */
  async function measureNow(ctx, p, btn) {
    btn.disabled = true;
    btn.textContent = '거리를 재는 중입니다…';
    try {
      var got = (await P.request('POST', P.branchUrl(ctx, '/distances'), { month: monthOf(ctx), worker_name: p.worker })).data.measured;
      var left = (got.later || []).length + (got.route_fail || []).length;
      tell(ctx, left ? (got.ok || []).length + '곳을 재고 ' + left + '곳은 재지 못했습니다. 남은 집은 금액을 눌러 거리나 금액을 직접 넣어 주세요.' : (got.ok || []).length + '곳의 거리를 쟀습니다.');
      await ctx.reload();
    } catch (err) {
      btn.disabled = false;
      btn.textContent = '거리 지금 재기';
      tell(ctx, err.message);
    }
  }

  function notices(ctx, p, list) {
    var out = [], b = p.branch, write = P.canWrite(ctx, null), box;
    var has = function (status) { return list.some(function (m) { return m.status === status; }); };
    if (!ctx.state.data.closed && b.rule && b.origin_state !== 'ok') {
      box = el('div', 's-ipp-notice s-ipb-note');
      add(box, add(el('span'), el('b', '', b.origin_state === 'empty' ? p.worker + ' 거점 주소가 비어 있습니다.' : p.worker + ' 거점 주소의 위치를 찾지 못했습니다.'),
        ' 주소를 ' + (b.origin_state === 'empty' ? '넣기' : '고치기') + ' 전에는 실측비가 자동으로 계산되지 않고, 합계에도 들어가지 않습니다.'));
      if (write) box.appendChild(button('s-ipb-btn', b.origin_state === 'empty' ? '거점 주소 넣기' : '거점 주소 고치기', function () { P.openBranchSettings(ctx, p.worker); }));
      out.push(box);
    } else if (has('no_distance')) {
      box = add(el('div', 's-ipp-notice s-ipb-note'), el('span', '', '거리를 못 잰 집은 합계에 넣지 않았습니다. 금액 칸을 눌러 거리나 금액을 넣어 주세요.'));
      if (write) {
        var go = button('s-ipb-btn', '거리 지금 재기', function () { measureNow(ctx, p, go); });
        box.appendChild(go);
      }
      out.push(box);
    }
    (b.notes || []).forEach(function (n) { out.push(el('div', 's-ipp-notice', n)); });
    return out;
  }

  function viewBar(ctx, p, tbl) {
    var bar = el('div', 's-ipb-views'), pick = function (key) {
      ctx.state.branchView = key;
      bar.querySelectorAll('[data-ipb-view]').forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-ipb-view') === key)); });
      tbl.querySelectorAll('[data-ipb-part]').forEach(function (n) { n.hidden = key !== 'all' && n.getAttribute('data-ipb-part') !== key; });
    };
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', '보기');
    VIEWS.forEach(function (v) {
      var b = button('s-ipb-view', v[1], function () { pick(v[0]); });
      b.setAttribute('data-ipb-view', v[0]);
      bar.appendChild(b);
    });
    if (p.branch.rule) {
      bar.appendChild(add(el('span', 's-ipp-push'), button('s-ipp-btn', '거점 · 요금 기준', function () { P.openBranchSettings(ctx, p.worker); })));
    }
    pick(ctx.state.branchView || 'all');
    return bar;
  }

  /* ═══════════════ 합계표 ═══════════════ */

  function sumTable(p) {
    var b = p.branch, after = b.after_tax, adjust = !!Number(p.adjustment);
    var cols = [['construction', '시공비'], ['extras', '추가'], ['freight', '운임']].concat(adjust ? [['adjustment', '지난달 조정']] : []);
    var tbl = el('table'), head = add(el('tr'), el('th')), row = function (cls, name, values, total) {
      var tr = add(el('tr', cls), el('th', '', name));
      cols.forEach(function (c) { tr.appendChild(el('td', '', values ? won(values[c[0]]) : '')); });
      return add(tr, el('td', '', total == null ? '—' : won(total)));
    };
    cols.concat([['', '합계']]).forEach(function (c) { head.appendChild(el('th', '', c[1])); });
    add(tbl, add(el('thead'), head), add(el('tbody'), row('', '세전', p, p.total), row('is-after', '세후', after, p.pay)));
    return add(el('div', 's-ipb-total'), add(el('div', 's-ipb-totalbox'), tbl), el('p', 's-ipp-phelp', '시공비 ' + won(p.construction) + '원 = 실측 ' + won(b.measure_total)
      + ' + 시공 · AS ' + won(b.install_total) + ' + 운영비용 ' + won(b.monthly_total)));
  }

  /** installer-pay-detail.js 가 체크 칸까지 붙인 다음 부른다. */
  P.branchPanel = function (ctx, p, panel, body) {
    if (!p.branch || !P.openMeasure) return;
    var tbl = P.detTable(body) || P.ownDetTable(body), jobs = tbl.querySelector('tbody'), ncol = tbl.querySelector('thead tr').cells.length;
    var ticked = tbl.getAttribute('data-ipt') === '1', byDay = ctx.state.mode === 'day', list = measuresOf(ctx, p), write = P.canWrite(ctx, null);
    var plus = write && !byDay ? button('s-ipp-addbtn s-ipb-plus', '+ 실측 더하기', function () { P.openMeasureAdd(ctx, p); }) : null;
    tbl.classList.add('is-branch');
    [].slice.call(tbl.querySelectorAll('thead th')).forEach(function (th) { if (th.textContent === '제품') th.textContent = '제품 · 거리'; });
    var counted = list.filter(function (m) { return m.status === 'ok'; }).length;
    var measures = group('measure', '실측 ' + counted + '건', byDay ? null : p.branch.measure_total, ncol, plus);
    list.forEach(function (m) { measures.appendChild(measureRow(ctx, p, m, ticked)); });
    if (!list.length) {
      var none = el('td', 's-ipb-empty', '실측한 집이 없습니다. 주문의 담당자가 이 지사이고 실측일이 이 달인 집이 여기에 나옵니다.');
      none.colSpan = ncol;
      measures.appendChild(add(el('tr'), none));
    }
    jobs.setAttribute('data-ipb-part', 'install');
    tbl.insertBefore(measures, jobs);
    tbl.insertBefore(group('install', '시공 · AS ' + jobCount(p) + '건', byDay ? null : p.branch.install_total, ncol), jobs);
    if (!byDay && (p.branch.monthly || write)) add(tbl, add(group('monthly', '운영비용', null, ncol), monthlyRow(ctx, p, ticked)));
    notices(ctx, p, list).concat([viewBar(ctx, p, tbl)]).forEach(function (n) { body.insertBefore(n, tbl); });
    if (!byDay) body.insertBefore(sumTable(p), tbl.nextSibling);
  };

  /** 이름 옆 표의 시공비 밑 작은 글 — '실측 0 · 운영 0'. 지사가 아니거나 일부만 보는 보기면 null. */
  P.branchSmall = function (ctx, p) {
    if (!p.branch || (P.ipPartial && P.ipPartial(ctx))) return null;
    return el('span', 's-ip-small', '실측 ' + won(p.branch.measure_total) + ' · 운영 ' + won(p.branch.monthly_total));
  };

  /** 숫자 칸의 시공비 둘째 줄에 덧붙일 글. 지사가 없으면 빈 글. */
  P.branchKpiText = function (people) {
    var sum = { measure_total: 0, monthly_total: 0 }, any = false;
    (people || []).forEach(function (p) {
      if (!p.branch) return;
      any = true;
      Object.keys(sum).forEach(function (k) { sum[k] += Number(p.branch[k]) || 0; });
    });
    return any ? '실측비 ' + won(sum.measure_total) + '원 · 운영비용 ' + won(sum.monthly_total) + '원 포함' : '';
  };

  /** 명세서 그림의 '실측 내역' 한 묶음. 금액이 정해진 집만 적고, 고객 이름 · 주소는 넣지 않는다. 없으면 null. */
  P.branchSheet = function (b) {
    var rows = (b.measures || []).filter(function (m) { return m.status === 'ok'; }).map(function (m) {
      var km = m.km != null && m.mode !== 'amt' && m.mode !== 'off' ? ' · ' + Number(m.km).toFixed(1) + 'km' : '';
      return { name: P.shortDay(m.day) + ' 실측', meta: '주문 ' + m.order_id + km, won: m.amount };
    });
    return rows.length ? { label: '실측 내역', meta: rows.length + '건', won: b.measure_total, rows: rows } : null;
  };

  P.branch = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
