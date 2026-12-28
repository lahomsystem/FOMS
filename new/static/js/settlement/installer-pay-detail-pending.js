/**
 * 정산 대시보드 · 탭 "설치 시공비" — 내역 창에서 자수를 못 읽어 줄이 안 생긴 품목 보이기.
 *
 * 규격 가로 칸이 "사진참조"처럼 숫자가 아니면 자수가 0 으로 들어와 시공비 줄이 안 생기고 '확인 필요'에서만 보였다.
 * 서버가 사람마다 · 날마다 days[].pending[](order_id · item_ref · item_name · customer_name · address)로 주면
 * 그날 그 주문의 줄들 아래에 주황 줄 하나로 보인다: 품목 이름 · "자수를 못 읽음" · 작은 글 · [자수 넣기].
 * 돈 셈에는 들지 않는다(합계 · 자수 합 · 운임은 서버가 준 그대로). 옛 마감 사본에는 pending 칸이 없어도 된다.
 * [자수 넣기]는 내역 창을 닫고 확인 필요 화면을 열어 그 품목 카드로 데려간다(열린 달 · 관리 권한일 때만, 아니면 글만).
 * 표 줄 그리기는 installer-pay-detail-cells.js 의 dayRows 가 P.withPending · P.pendingProd · P.pendingUnits 로 부른다.
 */
(function () {
  'use strict';

  var P = window.FomsSettleInstallerPay = window.FomsSettleInstallerPay || {};
  var el = P.el, add = P.add;

  /** 그날 줄 목록에 못 읽은 품목 줄을 끼운다 — 같은 주문 줄들 바로 뒤, 같은 주문 줄이 없으면 맨 끝. */
  P.withPending = function (d, rows) {
    var out = rows.slice();
    (d.pending || []).forEach(function (x) {
      var at = -1;
      out.forEach(function (r, i) { if (r.l.order_id === x.order_id) at = i; });
      out.splice(at < 0 ? out.length : at + 1, 0, { kind: 'pending', l: x });
    });
    return out;
  };

  P.pendingProd = function (x) {
    return add(el('td'), el('div', '', x.item_name || '(이름 없음)'));
  };

  P.pendingUnits = function (ctx, p, d, x) {
    var c = el('td', 's-ipp-num');
    add(c, el('span', 's-ipp-pend-units', '자수를 못 읽음'), el('span', 's-ipp-pend-note', '가로에 숫자가 없습니다 · 확인 필요에서 자수를 넣어 주세요'));
    if (P.canWrite(ctx, d.day) && P.showIssues) {
      var b = el('button', 's-ipp-addbtn s-ipp-pend-go', '자수 넣기');
      b.type = 'button';
      b.addEventListener('click', function () {
        P.closePanel(ctx);
        P.showIssues(ctx, { order_id: x.order_id, item_ref: x.item_ref });
      });
      add(c, b);
    }
    return c;
  };

  P.detailPending = true;
  if (typeof P.mountAll === 'function') P.mountAll();
})();
