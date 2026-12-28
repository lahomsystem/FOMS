/**
 * AS 담당 기사님 폰 AS 탭 — 상세 한 장(시안 mobile-as-installer-tab.html 10판 d1~d3 649~925행 · 동작 1043~1076행).
 * 목록 줄을 누르면 /erp/as/installer-detail/<id> 조각을 받아 [data-asi-detail] 에 끼운다. ← 로 닫고, 사진 · 도면 탭을 바꾼다.
 */
(function () {
  'use strict';
  var ns = window.FomsAsInstaller = window.FomsAsInstaller || {};

  function box() { return document.querySelector('[data-asi-root] [data-asi-detail]'); }
  function toast(msg) { if (typeof window.showToast === 'function') window.showToast(msg, 'error'); }

  function close() {
    var el = box();
    if (!el) return;
    el.hidden = true;
    el.innerHTML = '';
    document.body.classList.remove('asi-lock');
  }
  ns.closeDetail = close;

  ns.openDetail = async function (orderId) {
    var el = box();
    if (!el || !orderId) return;
    el.innerHTML = '<div class="asi-dpane"><div class="asi-dhead"><div class="asi-dhead-row">' +
      '<button type="button" data-asi-close aria-label="뒤로">←</button><h2></h2></div></div>' +
      '<div class="asi-loading">불러오는 중입니다.</div></div>';
    el.hidden = false;
    document.body.classList.add('asi-lock');
    try {
      var res = await fetch('/erp/as/installer-detail/' + encodeURIComponent(orderId), {
        credentials: 'same-origin', headers: { Accept: 'text/html' }
      });
      if (!res.ok) throw new Error(String(res.status));
      var html = await res.text();
      if (el.hidden) return;
      el.innerHTML = html;
      var sc = el.querySelector('.asi-dscroll');
      if (sc) sc.scrollTop = 0;
    } catch (err) {
      close();
      toast('AS 내용을 불러오지 못했습니다. 잠시 뒤 다시 눌러 주세요.');
    }
  };

  document.addEventListener('click', function (e) {
    var el = box();
    if (!el || el.hidden || !el.contains(e.target)) return;
    if (e.target.closest('[data-asi-close]')) { close(); return; }
    var tab = e.target.closest('.asi-ptab');
    if (tab) {
      var wrap = tab.closest('[data-asi-ptabs]');
      wrap.querySelectorAll('.asi-ptab').forEach(function (x) { x.setAttribute('aria-selected', x === tab ? 'true' : 'false'); });
      wrap.querySelectorAll('.asi-ppanel').forEach(function (p) { p.hidden = p.dataset.asiP !== tab.dataset.asiP; });
      return;
    }
    var v = e.target.closest('[data-asi-verdict]');
    if (v && ns.openVerdict) ns.openVerdict(v.dataset.asiVerdict, el.querySelector('.asi-dpane'));
  });

  document.addEventListener('keydown', function (e) {
    var el = box();
    if (e.key === 'Escape' && el && !el.hidden && !document.querySelector('[data-asi-vsheet]:not([hidden])')) close();
  });
  document.addEventListener('foms:main-content-swapped', function () { document.body.classList.remove('asi-lock'); });
})();
