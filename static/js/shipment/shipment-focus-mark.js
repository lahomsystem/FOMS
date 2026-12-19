/**
 * 알림에서 넘어온 출고 줄 짚기 도우미 — shipment-change-alert.js 의 focusOrderRow 가 부른다.
 *
 * 1) fomsShipFocusMark(row): 깜빡임이 끝난 뒤에도 그 줄에 옅은 테두리(erp-ship-focus-mark)를 남긴다.
 *    다른 줄을 누르면 사라진다. 한 번에 한 줄만 남는다.
 * 2) fomsShipFocusRemake(id): 재시공 알림(주소 remake=1)이면 맨 위 재시공 묶음에서 그 주문 줄을
 *    골라(첫 줄 대신) 화면 가운데로 굴려 보인다. 묶음에 그 주문이 없으면 false — 부르는 쪽이 보통 줄 짚기로 넘어간다.
 *
 * 줄 마크업 = templates/shipment/partials/remake_board.html(data-rmk-row · data-order), 모양 = dashboard-table-extras.css.
 * 문서 위임 싱글턴(G4): window.__FOMS_SHIPMENT_FOCUS_MARK_BOUND 로 한 번만 등록한다.
 */
(function () {
  'use strict';

  if (window.__FOMS_SHIPMENT_FOCUS_MARK_BOUND) {
    return;
  }
  window.__FOMS_SHIPMENT_FOCUS_MARK_BOUND = true;

  var MARK_CLASS = 'erp-ship-focus-mark';
  var ROW_SELECTOR = 'tr[data-order-id], [data-ship-ph-row], article.queue-card, [data-rmk-row]';

  function clearMark() {
    var nodes = document.querySelectorAll('.' + MARK_CLASS);
    for (var i = 0; i < nodes.length; i++) {
      nodes[i].classList.remove(MARK_CLASS);
    }
  }

  function markRow(row) {
    if (!row || !row.classList) {
      return;
    }
    clearMark();
    row.classList.add(MARK_CLASS);
  }

  function focusRemake(orderId) {
    var id = String(orderId || '').replace(/\D/g, '');
    if (!id) {
      return false;
    }
    var row = document.querySelector('[data-ship-rmk] [data-rmk-row][data-order="' + id + '"]');
    if (!row) {
      // 묶음에 그 주문이 없으면(재시공이 끝남) 첫 줄로 골라 둔 다른 집 '재방문 잡기' 판을 닫는다.
      var close = document.querySelector('[data-ship-rmk]:not(.is-closed) [data-rmk-close]');
      if (close) {
        close.click();
      }
      return false;
    }
    // 묶음 쪽 움직임(shipment-remake.js)이 줄 클릭으로 오른쪽 '재방문 잡기' 판을 그 건으로 바꾼다.
    row.click();
    var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    row.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
    markRow(row);
    return true;
  }

  // 표시가 남은 줄이 아닌 다른 출고 줄을 누르면 테두리를 지운다(빈 자리 · 단추만 누른 것은 그대로).
  document.addEventListener('click', function (event) {
    var marked = document.querySelector('.' + MARK_CLASS);
    var target = event.target;
    if (!marked || !target || !target.closest) {
      return;
    }
    var hit = target.closest(ROW_SELECTOR);
    if (hit && hit !== marked) {
      clearMark();
    }
  });

  window.fomsShipFocusMark = markRow;
  window.fomsShipFocusRemake = focusRemake;
})();
