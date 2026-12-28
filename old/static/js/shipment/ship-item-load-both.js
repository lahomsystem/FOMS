/**
 * 출고 탭 상차지 [두 곳에서 싣기] 단추(세부 창) — 제품 하나를 1공장 · 2공장 두 곳에서 나눠 싣는다(제품 값 12).
 * - 마크업: button[data-load-both][data-order-id][data-load-ref][aria-pressed], 만든 공장은 data-load-made="1|2"(없으면 1). 템플릿 item_load_cells.html.
 * - 켜면 12, 끄면 그 제품을 만든 공장 값. 감싼 칸 data-load-mode 가 "instant" 면 바로 저장 · "staged"(폰 세부 창)면 [data-load-save] 때 저장.
 * - 저장 · 다시 칠하기 · 폰 임시 상태는 ship-item-load.js 가 내놓는 window.FomsShipLoad 를 나눠 쓴다. 문서 위임 싱글턴.
 */
(function () {
  'use strict';
  if (window.__FOMS_SHIP_LOAD_BOTH_BOUND) return;
  window.__FOMS_SHIP_LOAD_BOTH_BOUND = true;

  function onBoth(btn) {
    var L = window.FomsShipLoad;
    if (!L) return;
    var id = btn.getAttribute('data-order-id'), ref = btn.getAttribute('data-load-ref');
    var made = Number(btn.getAttribute('data-load-made')) === 2 ? 2 : 1;
    var val = btn.getAttribute('aria-pressed') === 'true' ? made : 12;
    if (L.modeOf(btn) === 'staged') {
      var box = L.boxOf(btn);
      L.remember(box);
      L.paintItem(box, ref, val);
      L.stagedSync(box);
      return;
    }
    var ch = {};
    ch[ref] = val;
    L.post(id, btn, ch);
  }

  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target.closest('[data-load-both]') : null;
    if (t) onBoth(t);
  });
})();
