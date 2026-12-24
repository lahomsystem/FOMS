/* AS 첨부 [사진] [도면] 두 칸 단추 (ASKIND-01)
 * - 마크업: .foms-as-kind > button[data-as-kind=""|"drawing"][aria-pressed]
 * - window.fomsAsKindValue(root): root 에서 위로 올라가며 가장 가까운 .foms-as-kind 를 찾아 'drawing' 또는 '' 를 돌려준다.
 * - data-as-kind-category-select="<select id>" 가 달린 묶음은 그 분류가 'as' 일 때만 보인다.
 */
(function () {
  'use strict';
  if (window.__FOMS_AS_KIND_BOUND) return;
  window.__FOMS_AS_KIND_BOUND = true;

  function findGroup(root) {
    var el = typeof root === 'string' ? document.getElementById(root) : root;
    while (el && el.nodeType === 1) {
      if (el.classList && el.classList.contains('foms-as-kind')) return el;
      var hit = el.querySelector ? el.querySelector('.foms-as-kind') : null;
      if (hit) return hit;
      el = el.parentElement;
    }
    return null;
  }

  window.fomsAsKindValue = function (root) {
    var group = findGroup(root);
    if (!group || group.hidden) return '';
    var on = group.querySelector('button[data-as-kind][aria-pressed="true"]');
    return on && on.getAttribute('data-as-kind') === 'drawing' ? 'drawing' : '';
  };

  function syncCategoryLinked() {
    document.querySelectorAll('.foms-as-kind[data-as-kind-category-select]').forEach(function (group) {
      var sel = document.getElementById(group.getAttribute('data-as-kind-category-select'));
      group.hidden = !(sel && sel.value === 'as');
    });
  }

  document.addEventListener('click', function (event) {
    var btn = event.target && event.target.closest ? event.target.closest('.foms-as-kind button[data-as-kind]') : null;
    if (!btn) return;
    var group = btn.closest('.foms-as-kind');
    group.querySelectorAll('button[data-as-kind]').forEach(function (b) {
      b.setAttribute('aria-pressed', b === btn ? 'true' : 'false');
    });
  });
  document.addEventListener('change', function (event) {
    if (event.target && event.target.tagName === 'SELECT') syncCategoryLinked();
  });
  document.addEventListener('focusin', syncCategoryLinked);
  document.addEventListener('DOMContentLoaded', syncCategoryLinked);
  syncCategoryLinked();
})();
