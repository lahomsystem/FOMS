/**
 * 정산 대시보드 · 탭 "영업 수수료" — 마감 기록 [세부] 펼침(2026-12-08).
 *
 * 마감 기록 한 줄의 [세부]를 누르면 그 줄 바로 아래에 마감 때 굳힌 줄(`closing.lines` — 목록 응답에 이미
 * 실려 온다)을 표로 펼친다. 칸은 내려받기 CSV 와 같다: 시공 달 · 고객명 · 품목 · 거래구분 · 출고가 · 시공비 ·
 * 차감 · 요율 · 수수료 · 구분. 아래에 합계 · 세금 · 실지급 한 줄. 계산은 하지 않는다 — 굳힌 숫자 그대로다.
 * 서버 문자열은 textContent 로만 넣는다.
 */
(function () {
  'use strict';

  var C = window.FomsSettleCommission = window.FomsSettleCommission || {};

  var ORDER_URL = '/erp/orders/';
  var HEADS = [
    ['시공 달', ''], ['고객명 · 품목', ''], ['거래구분', ''], ['출고가', 's-ops-num'], ['시공비', 's-ops-num'],
    ['차감', 's-ops-num'], ['요율', 's-ops-num'], ['수수료', 's-ops-num'], ['구분', ''],
  ];

  function td(cls, text) { return C.el('td', cls, text); }

  function lineRow(line) {
    var tr = C.el('tr', line.kind === 'ADJUST' ? 's-cm-detail-adjust' : '');
    tr.appendChild(td('', line.completion_month || ''));
    var name = td('s-cm-product');
    if (line.order_id) {
      var a = C.el('a', 's-cm-cust', line.label || '-');
      a.href = ORDER_URL + encodeURIComponent(line.order_id);
      name.appendChild(a);
    } else {
      name.textContent = line.label || '-';
    }
    tr.appendChild(name);
    tr.appendChild(td('', C.DEAL_LABELS[line.deal_type] || line.deal_type || ''));
    tr.appendChild(td('s-ops-num', C.won(line.shipping_price)));
    tr.appendChild(td('s-ops-num', C.won(line.install_cost)));
    tr.appendChild(td('s-ops-num', line.deduction_total ? C.won(line.deduction_total) : ''));
    var pct = C.ratePct(line.rate_bp);
    tr.appendChild(td('s-ops-num', pct ? pct + '%' : ''));
    tr.appendChild(td('s-ops-num', C.won(line.commission)));
    tr.appendChild(td('', line.kind === 'ADJUST' ? '조정' : ''));
    return tr;
  }

  /** 합계 · 세금 · 실지급 한 줄 — 세금 방식에 맞는 칸만. */
  function summaryText(item) {
    var parts = ['합계 ' + C.won(item.gross) + '원'];
    if (item.tax_type === 'WITHHOLD_3_3') {
      parts.push('소득세 ' + C.won(item.tax_income) + '원');
      parts.push('지방소득세 ' + C.won(item.tax_local) + '원');
    } else if (item.tax_type === 'VAT_10') {
      parts.push('부가세 ' + C.won(item.vat) + '원');
    }
    parts.push('실지급 ' + C.won(item.net) + '원');
    if (item.closed_at) parts.push('마감 ' + String(item.closed_at).slice(0, 10));
    return parts.join(' · ');
  }

  function detailTable(item) {
    var lines = (Array.isArray(item.lines) ? item.lines : []).filter(function (l) { return l && typeof l === 'object'; });
    var box = C.el('div', 's-cm-detail');
    if (!lines.length) {
      box.appendChild(C.el('p', 's-cm-state', '이 마감에는 줄이 없어요.'));
      return box;
    }
    var table = C.el('table', 's-ops-grid s-cm-grid s-cm-detail-grid');
    var head = C.el('tr', '');
    HEADS.forEach(function (h) {
      var th = C.el('th', h[1], h[0]);
      th.scope = 'col';
      head.appendChild(th);
    });
    var thead = C.el('thead', '');
    thead.appendChild(head);
    table.appendChild(thead);
    var tbody = C.el('tbody', '');
    lines.forEach(function (line) { tbody.appendChild(lineRow(line)); });
    table.appendChild(tbody);
    box.appendChild(table);
    box.appendChild(C.el('p', 's-cm-detail-sum', summaryText(item)));
    return box;
  }

  /** [세부] 단추 — commission-close.js 의 closingRow 가 붙인다. */
  C.closingDetailButton = function (item) {
    var btn = C.el('button', 's-ops-btn s-ops-btn--xs', '세부');
    btn.type = 'button';
    btn.setAttribute('data-settlement-cm-closing-detail', String(item.id));
    btn.setAttribute('aria-expanded', 'false');
    return btn;
  };

  /** 마감 기록 한 줄 아래에 세부 표를 펼치거나 접는다. */
  C.toggleClosingDetail = function (ctx, btn) {
    var row = btn.closest('tr');
    if (!row) return;
    var next = row.nextElementSibling;
    if (next && next.hasAttribute('data-settlement-cm-closing-detail-row')) {
      next.remove();
      btn.textContent = '세부';
      btn.setAttribute('aria-expanded', 'false');
      return;
    }
    var id = btn.getAttribute('data-settlement-cm-closing-detail');
    var item = (ctx.state.closings || []).filter(function (c) { return String(c.id) === String(id); })[0];
    if (!item) return;
    var tr = C.el('tr', 's-cm-detail-row');
    tr.setAttribute('data-settlement-cm-closing-detail-row', String(id));
    var cell = C.el('td', '');
    cell.colSpan = row.children.length || 6;
    cell.appendChild(detailTable(item));
    tr.appendChild(cell);
    row.parentNode.insertBefore(tr, row.nextSibling);
    btn.textContent = '접기';
    btn.setAttribute('aria-expanded', 'true');
  };

  C.closingDetail = true;
  if (typeof C.mountAll === 'function') C.mountAll();
})();
