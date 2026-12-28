/**
 * 태블릿 제품명 단추(button[data-ship-expand]) — 누르면 시공자 칸과 같은 펼침(ship-item-workers.js expand), 펼친 뒤 제품명 칸 전체가
 * 다시 누르는 단추가 되어(줄 누름이 시트를 여는 것을 피하려고 <button>) 한 번 더 누르면 접는다(close(false) 가 처음 HTML 을 되돌린다).
 * 예전엔 ship-item-load.js 끝에 있었다(그 파일 300줄 래칫으로 뗐다). 문서 위임 싱글턴.
 */
(function () {
  'use strict';
  if (window.__FOMS_TABLET_SHIP_EXPAND_BOUND) return;
  window.__FOMS_TABLET_SHIP_EXPAND_BOUND = true;

  function personOf(row) {
    var wrap = row.closest('[data-ship-people]'), list = [];
    try { list = JSON.parse((wrap && wrap.getAttribute('data-ship-people')) || '[]') || []; } catch (err) { list = []; }
    return function (name) {
      var key = String(name).trim();
      for (var i = 0; i < list.length; i++) if (String(list[i].name).trim() === key) return list[i];
      return { name: key, color_index: 0 };
    };
  }
  function collapse() { if (window.FomsShipItems) window.FomsShipItems.close(false); }
  function onExpand(btn) {
    var I = window.FomsShipItems, tr = btn.closest('tr'), cell = tr && tr.querySelector('td[data-items] [data-ship-worker-cell]');
    if (!I || !tr || !cell) return;
    collapse();
    I.expand(cell, { person: personOf(tr) });
    if (!tr.classList.contains('is-items')) return;
    var prod = tr.querySelector('.foms-tablet-shipgrid__product'), back = prod && document.createElement('button');
    if (!prod) return;
    back.type = 'button';
    back.className = 'foms-tablet-shipgrid__pname is-open';
    back.setAttribute('data-ship-collapse', '');
    back.setAttribute('aria-expanded', 'true');
    back.setAttribute('aria-label', '제품 줄 접기');
    while (prod.firstChild) back.appendChild(prod.firstChild);
    prod.appendChild(back);
  }

  document.addEventListener('click', function (e) {
    var x = e.target && e.target.closest ? e.target.closest('[data-ship-expand], [data-ship-collapse]') : null;
    if (!x) return;
    if (x.hasAttribute('data-ship-expand')) onExpand(x); else collapse();
  });
})();
