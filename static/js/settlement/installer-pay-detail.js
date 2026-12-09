/**
 * 정산 대시보드 · 탭 "설치 시공비" — 오른쪽 내역 창(설계서 §5.4 · 시안 .panel).
 *
 * 한 사람의 날짜 · 제품별 내역을 보여 준다. 마감하지 않은 달은 줄마다 [고치기] · 하루 운임 · 채움 고치기 · [추가 금액] · AS 확인이 붙는다(②).
 * 닫기: [×] · Esc · 창 밖의 빈 곳 누르기. 단추 · 링크 · 입력 칸 · 표의 사람 줄을 누르면 닫지 않는다.
 * 돈 셈은 하지 않는다 — 서버가 준 숫자를 그대로 그린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var KEEP_OPEN = '[data-settlement-ip-panel], [data-settlement-ip-sbackdrop], [data-settlement-ip-dbackdrop], tr[data-settlement-ip-row], '
    + 'button, a, input, select, textarea, label, option';

  function figure(label, value, big) {
    var s = el('span', 's-ip-fig');
    add(s, el('span', 's-ip-fig-k', label), el('b', big ? 's-ip-fig-big' : '', value));
    return s;
  }

  function checkList(reasons) {
    var box = el('div', 's-ip-checks');
    reasons.forEach(function (r) { box.appendChild(P.chip(r, 'warn')); });
    return box;
  }

  function taxFigures(p) {
    var t = p.tax;
    var out = [];
    if (!t) return out;
    if (p.tax_type === 'WITHHOLD_3_3') {
      out.push(figure('소득세 3% 뺌', '− ' + won(t.tax_income != null ? t.tax_income : t.income) + '원'));
      out.push(figure('지방소득세 0.3% 뺌', '− ' + won(t.tax_local != null ? t.tax_local : t.local) + '원'));
    } else if (p.tax_type === 'VAT_10') {
      out.push(figure('부가세 10%', '+ ' + won(t.vat) + '원'));
    }
    return out;
  }

  function lineRow(l, ctx, p, d) {
    var tr = el('tr', l.checks && l.checks.length ? 's-ip-line s-ip-line--warn' : 's-ip-line');
    var oid = el('td', 's-ip-oid', '#' + l.order_id);
    var prod = el('td', 's-ip-prod');
    add(prod, el('div', '', l.item_name || '(이름 없음)'));
    var tags = el('div', 's-ip-tags');
    add(tags, P.chip(l.category || '분류 없음', l.category ? 'info' : 'bad'));
    if (l.regional) add(tags, P.chip('지방 상차', 'org', '지방 상차 주문도 시공비에 넣습니다.'));
    if (l.with_outsource) add(tags, P.chip('외주와 같이 한 품목', 'vio', '외주 기사님과 함께 한 품목입니다.'));
    if (l.name_split) add(tags, P.chip('이름을 나눠 읽음', 'vio'));
    if (l.done) add(tags, P.chip('시공 끝', 'ok'));
    prod.appendChild(tags);
    var units = el('td', 's-ops-num');
    add(units, el('div', '', P.units(l.units) + '자'));
    if (Number(l.share) !== 1) add(units, el('div', 's-ip-small', '품목 ' + P.units(l.item_units) + '자 중 ' + l.share + ' 몫'));
    var rate = el('td', 's-ops-num', l.unit_price == null ? '—' : won(l.unit_price));
    var amt = el('td', 's-ops-num s-ip-amt');
    add(amt, el('div', '', won(l.amount)));
    if (l.overridden) {
      add(amt, el('div', 's-ip-small', l.auto_amount == null ? '원래 금액 없음' : '원래 ' + won(l.auto_amount) + '원'), P.chip('직접 고침', 'vio'));
    }
    if (P.canWrite(ctx)) amt.appendChild(P.lineFixButton(ctx, p, d.day, l));
    var chk = el('td', 's-ip-chkcell');
    (l.checks || []).forEach(function (r) { add(chk, P.chip(r, 'warn')); });
    add(tr, oid, prod, units, rate, amt, chk);
    return tr;
  }

  function asRow(a, ctx, d) {
    var tr = el('tr', 's-ip-line');
    var note = a.absent ? P.chip('안 갔음 · 0원', 'org') : (a.confirmed ? P.chip('확인함', 'ok') : P.chip('기사님 확인 전', 'warn'));
    var name = el('td', 's-ip-prod');
    add(name, add(el('div', 's-ip-tags'), P.chip('AS 방문', 'asv')));
    if (a.slot_worker) add(name, el('div', 's-ip-small', '슬롯 담당 ' + a.slot_worker));
    var chk = el('td', 's-ip-chkcell');
    add(chk, note);
    (a.checks || []).forEach(function (r) { add(chk, P.chip(r, 'warn')); });
    if (P.canWrite(ctx)) {
      var ab = el('button', 's-ops-btn s-ops-btn--xs', 'AS 확인');
      ab.type = 'button';
      ab.addEventListener('click', function () { P.openAsConfirm(ctx, { day: d.day, order_id: a.order_id, slot: a.slot_worker || '', who: a.worker, entryId: a.entry_id }); });
      chk.appendChild(ab);
    }
    add(tr, el('td', 's-ip-oid', '#' + a.order_id), name, el('td', 's-ops-num', '—'), el('td', 's-ops-num', '—'),
      el('td', 's-ops-num s-ip-amt', won(a.amount)), chk);
    return tr;
  }

  function dayHead(d, ctx, p) {
    var head = el('div', 's-ip-dayhead');
    add(head, el('b', 's-ip-dayname', P.shortDay(d.day) + ' (' + P.weekday(d.day) + ')'), el('span', 's-ip-dayunits', P.units(d.units) + '자'));
    var line = el('span', 's-ip-dayfig');
    add(line, '시공비 ' + won(d.product_amount) + '원');
    if (Number(d.fill) || d.fill_held) {
      var fill = el('span', 's-ip-dayfill');
      if (d.fill_held) add(fill, P.chip('5자 채움 보류', 'warn', '금액을 모르는 줄이 있어 채움을 미뤘습니다.'));
      else add(fill, P.chip('5자까지 + ' + won(d.fill) + '원', 'warn'));
      if (d.fill_overridden) add(fill, P.chip('직접 고침', 'vio', '자동 셈은 ' + won(d.fill_auto) + '원'));
      if (P.canWrite(ctx)) fill.appendChild(P.dayFixButton(ctx, p, d, 'FILL'));
      line.appendChild(fill);
    }
    var fr = d.freight_held ? '운임 보류' : '운임 ' + won(d.freight) + '원' + (d.far_km ? ' (' + d.far_km + 'km)' : '');
    add(line, ' · ' + fr);
    if (d.freight_overridden) add(line, ' ', P.chip('직접 고침', 'vio', '자동 셈은 ' + won(d.freight_auto) + '원'));
    if (P.canWrite(ctx)) add(line, ' ', P.dayFixButton(ctx, p, d, 'FREIGHT'));
    if (Number(d.extras_total)) add(line, ' · 추가 ' + won(d.extras_total) + '원');
    head.appendChild(line);
    var sites = P.sitesText(d.sites);
    if (sites) add(head, el('span', 's-ip-small s-ip-sites', sites));
    return head;
  }

  function dayBlock(d, ctx, p) {
    var box = el('section', 's-ip-day');
    box.appendChild(dayHead(d, ctx, p));
    if (P.canWrite(ctx)) box.appendChild(P.extraBlock(ctx, p, d));
    if (!(d.lines || []).length && !(d.as_lines || []).length) return box;
    var tbl = el('table', 's-ops-grid s-ip-det');
    var th = el('tr');
    ['주문', '제품', '자수', '1자 단가', '시공비', '확인'].forEach(function (name, i) {
      add(th, el('th', i >= 2 && i <= 4 ? 's-ops-num' : '', name));
    });
    add(tbl, add(el('thead'), th));
    var body = el('tbody');
    (d.lines || []).forEach(function (l) { body.appendChild(lineRow(l, ctx, p, d)); });
    (d.as_lines || []).forEach(function (a) { body.appendChild(asRow(a, ctx, d)); });
    tbl.appendChild(body);
    box.appendChild(tbl);
    return box;
  }

  function findPerson(ctx, key) {
    var list = (ctx.state.data && ctx.state.data.people) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].worker_key === key) return list[i];
    return null;
  }

  function stepButton(label, dir, disabled) {
    var b = el('button', 's-ops-btn s-ops-btn--xs', label);
    b.type = 'button';
    b.setAttribute('data-settlement-ip-step', String(dir));
    b.disabled = !!disabled;
    return b;
  }

  P.renderPanel = function (ctx) {
    var panel = ctx.els.panel, key = ctx.state.panelKey;
    var p = key ? findPerson(ctx, key) : null;
    if (!p) { P.closePanel(ctx); return; }
    var body0 = panel.querySelector('.s-ip-panelbody');
    var keep = panel.getAttribute('data-who') === key && body0 ? body0.scrollTop : 0;
    var order = ctx.state.order, i = order.indexOf(key);
    var tax = p.tax_type || 'UNSET';
    panel.textContent = '';

    var h1 = el('div', 's-ip-ph1');
    var days = p.days || [];
    var sumUnits = days.reduce(function (s, d) { return s + Number(d.units || 0); }, 0);   // 보이는 합(돈 셈 아님)
    add(h1, el('h3', '', p.worker), P.chip(P.TAX_CHIPS[tax] || P.TAX_CHIPS.UNSET, tax === 'UNSET' ? 'warn' : 'info'),
      el('span', 's-ip-meta', days.length + '일 · ' + P.units(sumUnits) + '자'));
    var x = el('button', 's-ip-x', '×');
    x.type = 'button'; x.setAttribute('data-settlement-ip-pclose', '1'); x.setAttribute('aria-label', '내역 닫기 (Esc)');
    h1.appendChild(x);

    var h2 = el('div', 's-ip-ph2');
    add(h2, figure('시공비', won(p.construction) + '원'), figure('운임', won(p.freight) + '원'), figure('추가', won(p.extras) + '원'));
    if (Number(p.adjustment)) add(h2, figure('조정', won(p.adjustment) + '원'));
    add(h2, figure('합계', won(p.total) + '원'));
    taxFigures(p).forEach(function (f) { h2.appendChild(f); });
    add(h2, figure('실지급액', p.pay == null ? '—' : won(p.pay) + '원', true));

    var h3 = el('div', 's-ip-ph3');
    add(h3, el('span', 's-ip-phint', P.TAX_NOTES[tax] || '지급 방식을 정하면 세금과 실지급액이 계산됩니다. 시공비 설정에서 정해 주세요.'),
      add(el('span', 's-ip-push'), stepButton('← 이전 사람', -1, i <= 0), stepButton('다음 사람 →', 1, i < 0 || i >= order.length - 1)));

    var head = el('div', 's-ip-ph');
    add(head, h1, h2, h3);
    var body = el('div', 's-ip-panelbody');
    if (P.panelExtras) P.panelExtras(ctx, p, body);   // ③ 상태 · 엑셀 · 알림 · 지난달 조정(installer-pay-adjust.js)
    if (!ctx.state.data.closed && (p.checks || []).length) {
      add(body, el('div', 's-ip-help', '확인이 필요한 곳이 있습니다. 고치기 전에는 합계에 넣지 않는 줄이 있을 수 있습니다.'), checkList(p.checks));
    }
    if (!days.length) add(body, el('p', 's-ip-help', ctx.state.day ? '고른 날에는 시공 내역이 없습니다.' : '이 달에는 시공 내역이 없습니다.'));
    days.forEach(function (d) { body.appendChild(dayBlock(d, ctx, p)); });   // 마감한 달은 굳힌 내역을 읽기 전용으로(canWrite)
    add(panel, head, body);
    panel.setAttribute('data-who', key);
    panel.classList.add('is-on');
    panel.setAttribute('aria-hidden', 'false');
    body.scrollTop = keep;
  };

  P.closePanel = function (ctx) {
    ctx.state.panelKey = null;
    var panel = ctx.els.panel;
    panel.classList.remove('is-on');
    panel.setAttribute('aria-hidden', 'true');
    panel.removeAttribute('data-who');
    panel.textContent = '';
    if (typeof P.markOpenRow === 'function') P.markOpenRow(ctx);
  };

  P.openPanel = function (ctx, key) {
    ctx.state.panelKey = key;
    P.syncPanelTop(ctx);
    P.renderPanel(ctx);
    if (typeof P.markOpenRow === 'function') P.markOpenRow(ctx);
  };

  P.stepPanel = function (ctx, dir) {
    var order = ctx.state.order, i = order.indexOf(ctx.state.panelKey), j = i < 0 ? (dir > 0 ? 0 : order.length - 1) : i + dir;
    if (j < 0 || j >= order.length) return;
    P.openPanel(ctx, order[j]);
  };

  /** 창의 위쪽 자리 — 사이트 맨 위 줄 바로 밑. 줄이 고정이 아니면 0.
   *  `--s-ip-stick` 은 표 머리가 붙을 자리 — 스크롤해서 붙는(sticky) 줄까지 모두 쌓인 밑이다(스크롤 위치와 무관). */
  P.syncPanelTop = function (ctx) {
    var top = 0, stick = 0, zoom = parseFloat(window.getComputedStyle(document.body).zoom) || 1;
    document.querySelectorAll('header, .navbar, nav').forEach(function (n) {
      var cs = window.getComputedStyle(n);
      if (cs.position !== 'fixed' && cs.position !== 'sticky') return;
      var r = n.getBoundingClientRect(), at = cs.position === 'sticky' ? parseFloat(cs.top) * zoom : r.top;
      if (!(r.height > 0)) return;
      if (r.top <= 1) top = Math.max(top, r.bottom);
      if (!isNaN(at) && at <= 240) stick = Math.max(stick, at + r.height);
    });
    ctx.root.style.setProperty('--s-ip-top', Math.round(top / zoom) + 'px');
    ctx.root.style.setProperty('--s-ip-stick', Math.round(stick / zoom) + 'px');
  };

  P.bindDetail = function (ctx) {
    ctx.els.panel.addEventListener('click', function (e) {
      if (e.target.closest('[data-settlement-ip-pclose]')) { P.closePanel(ctx); return; }
      var step = e.target.closest('[data-settlement-ip-step]');
      if (step && !step.disabled) P.stepPanel(ctx, parseInt(step.getAttribute('data-settlement-ip-step'), 10));
    });
    var onDoc = function (e) {
      if (!ctx.root.isConnected) { document.removeEventListener('click', onDoc); document.removeEventListener('keydown', onKey); return; }
      if (!ctx.state.panelKey || !e.target.isConnected) return;
      if (e.target.closest(KEEP_OPEN)) return;
      P.closePanel(ctx);
    };
    var onKey = function (e) {
      if (e.key !== 'Escape' || !ctx.state.panelKey) return;
      if (ctx.root.querySelector('[data-settlement-ip-sbackdrop]:not([hidden]), [data-settlement-ip-dbackdrop]:not([hidden])')) return;   // 창이 열려 있으면 그쪽이 먼저 닫힌다
      P.closePanel(ctx);
    };
    document.addEventListener('click', onDoc);
    document.addEventListener('keydown', onKey);
  };

  P.detail = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
