/* 최종 검수 사진 누르면 크게 — 출고 · 시공(기사님 폰)이 같이 쓴다. [data-insp-photos](사진 JSON) 안의 [data-insp-at](몇 번째)를
 * 누르면 FomsInspectViewer 를 연다(보기만). 문서 위임 + 싱글턴이라 늦게 받은 세부 창에도 그대로 붙는다. 짝 = inspect-photo-viewer.js */
(function () {
  'use strict';
  if (window.__FOMS_INSPECT_OPEN_BOUND) { return; }
  window.__FOMS_INSPECT_OPEN_BOUND = true;
  document.addEventListener('click', function (e) {
    var btn = e.target.closest && e.target.closest('[data-insp-at]'), box = btn && btn.closest('[data-insp-photos]');
    if (!box || !window.FomsInspectViewer) { return; }
    var photos = [];
    try { photos = JSON.parse(box.getAttribute('data-insp-photos') || '[]'); } catch (err) { photos = []; }
    window.FomsInspectViewer.open({ photos: photos, at: Number(btn.getAttribute('data-insp-at')) || 0, opener: btn });
  });
})();
