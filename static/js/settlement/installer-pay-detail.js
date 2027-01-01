/**
 * 정산 대시보드 · 탭 "설치 시공비" — 오른쪽 내역 창(설계서 §5.4 · 시안 .panel 904~957줄).
 *
 * 머리: 이름 · 지급 방식 · [확인 끝](표의 체크와 같은 PUT /checks + 지문) · × / 숫자 줄 / 안내 · [이 기사님 엑셀] · [← 이전 사람] [다음 사람 →].
 * 몸통: 도움말 · 알림 · 확인 필요 → 한 표 8칸(installer-pay-detail-cells.js) → 접는 '지난달 조정'(installer-pay-adjust.js).
 * 닫기: [×] · Esc · 창 밖의 빈 곳 누르기. 단추 · 링크 · 입력 칸 · 표의 사람 줄을 누르면 닫지 않는다.
 * 돈 셈은 하지 않는다 — 서버가 준 숫자를 그대로 그린다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var KEEP_OPEN = '[data-settlement-ip-panel], [data-settlement-ip-dbackdrop], tr[data-settlement-ip-row], '
    + 'button, a, input, select, textarea, label, option';
  var TAX_TONE = { WITHHOLD_3_3: 'vio', VAT_10: 'info', NONE: 'ok', UNSET: 'warn' };
  var HELP = '밑줄 그은 금액이나 [5자까지] 표시를 누르면 고치는 창이 열리고, 시공자 바꾸기 · 품목 빼기 · 되돌리기는 [⋯] 안에 있습니다. 추가 금액은 옆의 [빼기]로 뺍니다. 고치거나 추가하면 이 기사님의 확인 끝이 풀립니다.';

  function figure(label, value, big, tip) {
    var s = el('span', 's-ipp-fig');
    add(s, el('span', 's-ipp-k', label), el('b', big ? 's-ipp-big' : '', value));
    if (tip) { s.title = tip; s.tabIndex = 0; }   // 시안 말풍선 = 마우스를 올리면 나오는 설명
    return s;
  }

  function checkList(reasons) {
    var box = el('div', 's-ipp-checks');
    reasons.forEach(function (r) { box.appendChild(P.chip(r, 'warn')); });
    return box;
  }

  function taxFigures(p) {   // 시안: 3.3% 는 한 칸으로 합쳐 보이고, 소득세 · 지방소득세는 설명으로
    var t = p.tax;
    if (!t) return [];
    if (p.tax_type === 'WITHHOLD_3_3') {
      var inc = Number(t.tax_income != null ? t.tax_income : t.income), loc = Number(t.tax_local != null ? t.tax_local : t.local);
      return [figure('3.3% 공제', '− ' + won(inc + loc) + '원', false, '소득세 3% ' + won(inc) + '원 · 지방소득세 0.3% '
        + won(loc) + '원. ' + (P.TAX_NOTES.WITHHOLD_3_3 || ''))];
    }
    if (p.tax_type === 'VAT_10') return [figure('부가세 10%', '+ ' + won(t.vat) + '원')];
    return [];
  }

  function findPerson(ctx, key) {
    var list = (ctx.state.data && ctx.state.data.people) || [];
    for (var i = 0; i < list.length; i += 1) if (list[i].worker_key === key) return list[i];
    return null;
  }

  function stepButton(label, dir, disabled) {
    var b = el('button', 's-ipp-btn', label);
    b.type = 'button';
    b.setAttribute('data-settlement-ip-step', String(dir));
    b.disabled = !!disabled;
    return b;
  }

  function headLine1(ctx, p, tax) {
    var h1 = el('div', 's-ipp-ph1');
    var days = p.days || [];
    var sumUnits = days.reduce(function (s, d) { return s + Number(d.units || 0) + (P.manualSum ? P.manualSum(d, 'units') : 0); }, 0);   // 보이는 합(돈 셈 아님)
    var lines = days.reduce(function (s, d) { return s + (d.lines || []).length + (d.as_lines || []).length + (d.remake_lines || []).length + (d.manuals || []).length; }, 0);
    add(h1, el('h3', '', p.worker), P.chip(P.TAX_CHIPS[tax] || P.TAX_CHIPS.UNSET, TAX_TONE[tax] || 'warn'),
      el('span', 's-ipp-meta', days.length + '일 · ' + P.units(sumUnits) + '자 · ' + lines + '건'), P.tickCount ? P.tickCount(p) : null);
    var x = el('button', 's-ipp-x', '×');
    x.type = 'button'; x.setAttribute('data-settlement-ip-pclose', '1'); x.setAttribute('aria-label', '내역 닫기 (Esc)');
    h1.appendChild(x);
    return h1;
  }

  function headLine2(p) {   // 시안 913줄: 합계 · 3.3% 공제(또는 부가세) · 실지급액 한 줄
    var h2 = el('div', 's-ipp-ph2');
    var parts = ['시공비 ' + won(p.construction) + '원', '운임 ' + won(p.freight) + '원', '추가 ' + won(p.extras) + '원'];
    if (Number(p.adjustment)) parts.push('조정 ' + P.signed(p.adjustment) + '원');
    add(h2, figure('합계', won(p.total) + '원', false, parts.join(' + ')));
    taxFigures(p).forEach(function (f) { h2.appendChild(f); });
    add(h2, figure('실지급액', p.pay == null ? '—' : won(p.pay) + '원', true));
    return h2;
  }

  function headLine3(ctx, p, tax) {
    var order = ctx.state.order, i = order.indexOf(p.worker_key);
    var h3 = el('div', 's-ipp-ph3');
    P.panelState(ctx, p).forEach(function (n) { if (n) h3.appendChild(n); });
    if (tax === 'UNSET') add(h3, el('span', 's-ipp-phint', '지급 방식을 정하면 세금과 실지급액이 계산됩니다. 시공비 설정에서 정해 주세요.'));
    add(h3, add(el('span', 's-ipp-push'), P.panelExcel(p),
      stepButton('← 이전 사람', -1, i <= 0), stepButton('다음 사람 →', 1, i < 0 || i >= order.length - 1)));
    return h3;
  }

  P.renderPanel = function (ctx) {
    var panel = ctx.els.panel, key = ctx.state.panelKey;
    var p = key ? findPerson(ctx, key) : null;
    if (!p) { P.closePanel(ctx); return; }
    var body0 = panel.querySelector('.s-ipp-panelbody');
    var keep = panel.getAttribute('data-who') === key && body0 ? body0.scrollTop : 0;
    var tax = p.tax_type || 'UNSET';
    panel.textContent = '';
    panel.classList.add('s-ipp');

    var head = add(el('div', 's-ipp-ph'), headLine1(ctx, p, tax), headLine2(p), headLine3(ctx, p, tax));
    var body = el('div', 's-ipp-panelbody');
    if (P.canWrite(ctx)) add(body, el('p', 's-ipp-phelp', HELP));
    P.panelNotices(ctx, p).forEach(function (n) { body.appendChild(n); });
    if (!ctx.state.data.closed && (p.checks || []).length) {
      add(body, el('p', 's-ipp-phelp', '확인이 필요한 곳이 있습니다. 고치기 전에는 합계에 넣지 않는 줄이 있을 수 있습니다.'), checkList(p.checks));
    }
    var tbl = P.detailTable(ctx, p);   // 마감한 달은 굳힌 내역을 읽기 전용으로(canWrite)
    if (tbl) body.appendChild(tbl);
    else add(body, el('p', 's-ipp-phelp', ctx.state.day ? '고른 날에는 시공 내역이 없습니다.' : '이 달에는 시공 내역이 없습니다.'));
    var adj = P.adjustBox(p);
    if (adj) body.appendChild(adj);
    add(panel, head, body);
    if (P.inquiryPanel) P.inquiryPanel(ctx, p, panel, body);   // 기사님 문의 띠 · 상자(installer-pay-inquiry.js)
    if (P.advancePanel) P.advancePanel(ctx, p, panel, body);   // 가불 적기 · 금액 줄 · 표 줄(installer-pay-advance.js)
    if (P.manualPanel) P.manualPanel(ctx, p, panel, body);   // 직접 넣는 줄(installer-pay-detail-manual.js)
    if (P.rowMenus) P.rowMenus(body);   // 줄마다 흩어진 단추를 [⋯] 하나로(installer-pay-row-menu.js)
    if (P.tickPanel) P.tickPanel(ctx, p, panel);   // 품목 줄 회계 체크 칸 — 다른 파일이 끼운 줄까지 칸 수를 맞춘다(-check.js)
    if (P.branchPanel) P.branchPanel(ctx, p, panel, body);   // 지사의 실측비 · 운영비용(installer-pay-branch.js)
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
    if (P.urlSync) P.urlSync(ctx);
  };

  P.openPanel = function (ctx, key) {
    ctx.state.panelKey = key;
    P.syncPanelTop(ctx);
    P.renderPanel(ctx);
    if (typeof P.markOpenRow === 'function') P.markOpenRow(ctx);
    if (P.urlSync) P.urlSync(ctx);
  };

  P.stepPanel = function (ctx, dir) {
    var order = ctx.state.order, i = order.indexOf(ctx.state.panelKey), j = i < 0 ? (dir > 0 ? 0 : order.length - 1) : i + dir;
    if (j < 0 || j >= order.length) return;
    P.openPanel(ctx, order[j]);
  };

  /** 창의 위쪽 자리 — 사이트 맨 위 줄(붙어 있는 머리줄 · 메뉴 줄) 바로 밑. 붙어 있는 줄이 없으면 0.
   *  `--s-ip-top` 은 화면 크기(html zoom) 배율을 나눈 CSS 값이다 — 창(position: fixed)도 같은 배율을 타므로, 화면에서 잰 값을
   *  그대로 쓰면 80% 에서는 줄 밑에 겹치고 125% 에서는 틈이 뜬다. 줄은 스크롤하면 붙고 떨어지므로 스크롤 · 크기 변화마다 다시 맞춘다.
   *  `--s-ip-stick` 은 표 머리가 붙을 자리 — 지금 화면 위쪽에 실제로 보이는 붙는 줄의 밑이다. 사이트 메뉴 줄은 자기 상자가
   *  끝나면 같이 밀려 올라가 사라지므로 CSS `top` 값으로 셈하면 머리가 빈 자리에 떠 있게 된다(12-10). 그래서 스크롤마다 다시 잰다. */
  P.syncPanelTop = function (ctx) {
    var top = 0, stick = 0;
    var zoom = (parseFloat(window.getComputedStyle(document.documentElement).zoom) || 1) * (parseFloat(window.getComputedStyle(document.body).zoom) || 1);
    document.querySelectorAll('header, .navbar, nav').forEach(function (n) {
      var cs = window.getComputedStyle(n);
      if (cs.position !== 'fixed' && cs.position !== 'sticky') return;
      var r = n.getBoundingClientRect();
      if (!(r.height > 0) || r.bottom <= 0) return;
      if (r.top <= 1) top = Math.max(top, r.bottom);
      if (r.top <= 240) stick = Math.max(stick, r.bottom);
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
      if (ctx.root.querySelector('[data-settlement-ip-dbackdrop]:not([hidden])')) return;   // 작은 창이 열려 있으면 그쪽이 먼저 닫힌다
      P.closePanel(ctx);
    };
    var queued = false;
    var onMove = function () {   // 스크롤 · 창 크기가 바뀌면 창 자리와 표 머리 자리를 다시 맞춘다(한 프레임에 한 번)
      if (!ctx.root.isConnected) { window.removeEventListener('scroll', onMove); window.removeEventListener('resize', onMove); return; }
      if (queued) return;
      queued = true;
      window.requestAnimationFrame(function () { queued = false; P.syncPanelTop(ctx); });
    };
    document.addEventListener('click', onDoc);
    document.addEventListener('keydown', onKey);
    window.addEventListener('scroll', onMove, { passive: true });
    window.addEventListener('resize', onMove);
  };

  P.detail = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
