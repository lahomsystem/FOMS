/* 도면 작업실 "요청 · 알림" 서랍 — 맨 위 파란 '시공일 변경' 칸.
 * [확인]을 누를 때까지 주문마다 한 줄로 남는다(확인은 workbench-request-drawer-dismiss.js).
 * 순수 함수만 있다. 받아 오기 · 그리기는 workbench-request-drawer.js 가 하고, 이 파일을 먼저 싣는다. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) { module.exports = api; return; }
  root.FOMSRequestDrawerDate = api;
})(typeof window !== 'undefined' ? window : this, function () {
  'use strict';
  function isDate(it) { return it.src === 'date'; }
  function boxHtml(items, card) {
    return '<div class="dwrd-date-box"><div class="dwrd-date-head">시공일 변경 ' + items.length + '건</div>' + items.map(card).join('') + '</div>';
  }
  return { isDate: isDate, boxHtml: boxHtml };
});
