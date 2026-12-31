/**
 * 정산 대시보드 · 탭 "설치 시공비" — ③ 오른쪽 창의 확인 끝 · 돈 드림 · 이 기사님 엑셀 · 알림 · 지난달 조정(설계서 §5.4 · 3-C).
 *
 * installer-pay-detail.js 가 창을 그릴 때 부른다.
 * - `P.panelState(ctx, 사람)` → 머리 셋째 줄 왼쪽: 열린 달은 [확인 끝] 체크(표의 체크와 같은 `data-settlement-ip-check` —
 *   PUT /checks + 지문, 409 안내는 installer-pay-close.js 가 한다), 마감한 달은 돈 드림 상태 · [돈 드림] · [되돌리기].
 * - `P.panelExcel(사람)` → [이 기사님 엑셀](이전 · 다음 옆). `P.panelNotices(ctx, 사람)` → 사람별 알림 줄.
 * - `P.adjustBox(사람)` → 내역 표 아래 접는 '지난달 조정' 상자. 차액 셈은 서버가 한다 — `adjustments[]` 를 그대로 늘어놓는다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add, won = P.won;

  var KIND_TEXT = { as: 'AS 방문', day: '그날 최소 자수 채움 · 운임 · 추가', carry: '지난달 남은 금액', manual: '직접 넣은 줄',
    measure: '실측비', monthly: '운영비용' };

  function adjustTable(list) {
    var tbl = el('table', 's-ipp-det s-ipp-adjtbl');
    var th = el('tr');
    ['원래 달', '날짜', '주문', '무엇', '전에 드린 돈', '지금 셈', '조정'].forEach(function (n, i) { add(th, el('th', i >= 4 ? 's-ipp-num' : '', n)); });
    add(tbl, add(el('thead'), th));
    var body = el('tbody');
    list.forEach(function (a) {
      var what = a.kind === 'item' ? (a.item_name || '품목') : (KIND_TEXT[a.kind] || a.kind);
      add(body, add(el('tr', 's-ipp-row'), el('td', '', P.monthLabel(a.source_month)), el('td', '', P.shortDay(a.day)),
        el('td', '', a.order_id ? '#' + a.order_id : '—'), el('td', '', what),
        el('td', 's-ipp-num', won(a.before)), el('td', 's-ipp-num', won(a.after)), el('td', 's-ipp-num s-ipp-tot', P.signed(a.amount) + '원')));
    });
    tbl.appendChild(body);
    return tbl;
  }

  /** 표의 체크와 같은 일을 하는 [확인 끝] — 같은 data 속성이라 close.js 가 PUT /checks + 지문을 보낸다. */
  function checkBox(p) {
    var lab = el('label', 's-ipp-okchk' + (p.checked ? ' is-on' : ''));
    var box = el('input');
    box.type = 'checkbox';
    box.checked = !!p.checked;
    box.disabled = !p.checked && !p.can_check;
    box.setAttribute('data-settlement-ip-check', p.worker_key);
    box.setAttribute('aria-label', p.worker + ' 확인 끝');
    if (box.disabled) lab.title = '확인 필요를 먼저 처리해야 누를 수 있습니다.';
    return add(lab, box, '확인 끝');
  }

  /** 체크 옆 안내 — 막 보낸 확인 끝이 409(내용이 바뀜)였으면 그 글을 여기에도 보인다. */
  function checkHint(ctx, p, box) {
    var m = ctx.state.closeMsg;
    if (m && m.bad && String(m.text).indexOf(p.worker + ' 님') === 0) return el('span', 's-ipp-phint is-bad', m.text);
    if (p.checked) return el('span', 's-ipp-phint', '확인했습니다.' + (p.checked_at ? ' (' + P.kstDay(p.checked_at) + ')' : ''));
    if (box.querySelector('input').disabled) return el('span', 's-ipp-phint', '확인 필요를 먼저 처리해야 누를 수 있습니다.');
    return el('span', 's-ipp-phint', '금액을 보고 눌러 주세요.');
  }

  P.panelState = function (ctx, p) {
    if (ctx.state.data.closed) {
      if (p.paid || p.status === 'PAID') {
        var undo = P.isAdmin(ctx) && p.statement_id ? P.actButton('되돌리기', 'paid-undo', p.worker_key, 's-ipp-btn') : null;
        return [P.chip((P.kstDay(p.paid_at) || '') + ' 돈 드림', 'ok'), undo];
      }
      return [P.chip('돈 드리기 전', 'warn'), p.statement_id ? P.actButton('돈 드림', 'paid', p.worker_key, 's-ipp-btn s-ipp-btn--pay') : null];
    }
    var box = checkBox(p);
    var stale = p.check_stale ? P.chip('확인 뒤 바뀜', 'bad', '확인 끝을 누른 뒤 줄 내용이 바뀌었습니다. 다시 보고 눌러 주세요.') : null;
    return [box, stale, checkHint(ctx, p, box)];
  };

  P.panelExcel = function (p) {
    var xb = P.actButton('이 기사님 엑셀', 'excel', '', 's-ipp-btn');
    xb.setAttribute('data-settlement-ip-for', p.worker);
    return xb;
  };

  P.panelNotices = function (ctx, p) {
    return P.noticesOf(ctx, p).map(function (n) { return el('div', 's-ipp-notice', P.noticeText(n)); });
  };

  /** 내역 표 아래 접는 상자. 조정 줄이 없으면 null. */
  P.adjustBox = function (p) {
    var adj = p.adjustments || [];
    if (!adj.length) return null;
    var box = el('details', 's-ipp-adj');
    add(box, add(el('summary', ''), el('b', '', '지난달 조정 ' + adj.length + '줄'), ' · 합계 ' + P.signed(p.adjustment) + '원'),
      el('p', 's-ipp-phelp', '돈을 드린 달에 나중에 바뀐 금액과 지난달에 다 빼지 못한 금액입니다.'), adjustTable(adj));
    return box;
  };

  P.adjust = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
