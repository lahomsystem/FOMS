/**
 * 도면 '고객에게 보내기' · '고객컨펌 완료' 창이 끝났음을 알리는 신호. 두 창의 JS 가 함께 쓴다.
 *
 * 이 창을 빌려 쓰는 화면(영업 '내 할 일')이 신호를 받아 preventDefault() 하면, 두 창은 제 알림을 띄우거나
 * 화면을 새로 읽거나 옮기지 않는다. 아무도 받지 않으면(도면 작업실) 하던 대로 한다.
 */
(function () {
  'use strict';
  if (window.FOMSCustomerDialog) return;

  var DONE = 'foms:drawing-customer-done';

  /**
   * 창에서 끝남 신호를 보낸다.
   * @param {Element} modal 끝난 창
   * @param {{orderId: string, dialog: ('send'|'ok'), message: string}} detail message 는 띄울 알림 글(없으면 빈 글)
   * @returns {boolean} 다른 화면이 맡았으면 참
   */
  function finished(modal, detail) {
    if (!modal) return false;
    return !modal.dispatchEvent(new CustomEvent(DONE, { bubbles: true, cancelable: true, detail: detail }));
  }

  /** 서버의 답을 기다리는 동안만 창에 표시를 단다 — 빌려 쓰는 화면이 그동안 창을 닫지 못하게 막는다. */
  function waiting(modal, on) {
    if (!modal) return;
    if (on) modal.setAttribute('data-waiting', 'true');
    else modal.removeAttribute('data-waiting');
  }

  window.FOMSCustomerDialog = { finished: finished, waiting: waiting };
})();
