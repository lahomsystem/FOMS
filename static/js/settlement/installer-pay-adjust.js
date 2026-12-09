/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 오른쪽 창 윗부분: 확인 끝 · 돈 드림 상태 · 이 기사님 엑셀 · 알림 · 지난달 조정(설계서 §5.4 · 3-C).
 *
 * installer-pay-detail.js 가 창을 그릴 때 `P.panelExtras(ctx, 사람, 창 몸통)` 으로 부른다.
 * 글 · 단추 도우미(알림 글 · 달 글 · 부호 붙은 돈 · 단추)는 installer-pay-close.js 가 내놓은 것을 쓴다.
 * 지난달 조정 줄은 서버가 준 `adjustments[]` 를 그대로 늘어놓는다 — 차액 셈은 서버가 한다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var KIND_TEXT = { as: 'AS 방문', day: '그날 5자 채움 · 운임 · 추가', carry: '지난달 남은 금액' };

  function adjustTable(list) {
    var tbl = el('table', 's-ops-grid s-ip-det s-ip-adj');
    var th = el('tr');
    ['원래 달', '날짜', '주문', '무엇', '전에 드린 돈', '지금 셈', '조정'].forEach(function (n, i) { add(th, el('th', i >= 4 ? 's-ops-num' : '', n)); });
    add(tbl, add(el('thead'), th));
    var body = el('tbody');
    list.forEach(function (a) {
      var what = a.kind === 'item' ? (a.item_name || '품목') : (KIND_TEXT[a.kind] || a.kind);
      add(body, add(el('tr', 's-ip-line'), el('td', '', P.monthLabel(a.source_month)), el('td', '', P.shortDay(a.day)),
        el('td', 's-ip-oid', a.order_id ? '#' + a.order_id : '—'), el('td', '', what),
        el('td', 's-ops-num', won(a.before)), el('td', 's-ops-num', won(a.after)), el('td', 's-ops-num s-ip-amt', P.signed(a.amount) + '원')));
    });
    tbl.appendChild(body);
    return tbl;
  }

  function stateChip(ctx, p) {
    if (ctx.state.data.closed) {
      return p.paid || p.status === 'PAID' ? P.chip(P.kstDay(p.paid_at) + ' 돈 드림', 'ok') : P.chip('돈 드리기 전', 'warn');
    }
    if (p.checked) return P.chip('확인 끝' + (p.checked_at ? ' · ' + P.kstDay(p.checked_at) : ''), 'ok');
    if (p.check_stale) return P.chip('확인 뒤 내용이 바뀌었습니다 — 다시 확인해 주세요', 'bad');
    return P.chip('아직 확인 전', 'warn');
  }

  P.panelExtras = function (ctx, p, body) {
    var row = el('div', 's-ip-pstate');
    var xb = P.actButton('이 기사님 엑셀 받기', 'excel');
    xb.setAttribute('data-settlement-ip-for', p.worker);
    add(row, stateChip(ctx, p), el('span', 's-ops-spacer'), xb);
    body.appendChild(row);
    P.noticesOf(ctx, p).forEach(function (n) { body.appendChild(el('div', 's-ip-help', P.noticeText(n))); });
    var adj = p.adjustments || [];
    if (!adj.length) return;
    var sec = el('section', 's-ip-day s-ip-adjbox');
    add(sec, add(el('div', 's-ip-dayhead'), el('b', 's-ip-dayname', '지난달 조정'),
      el('span', 's-ip-dayfig', '돈을 드린 달에 나중에 바뀐 금액과 지난달에 다 빼지 못한 금액입니다 · 합계 ' + P.signed(p.adjustment) + '원')), adjustTable(adj));
    body.appendChild(sec);
  };

  P.adjust = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
