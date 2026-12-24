/* 팀 기본 메뉴 화면(설계서 2026-12-20 팀별 메뉴 고르기 7절).
   - 체크를 바꾸면 그 팀 상자의 "11개 중 N개 보임" 을 다시 쓰고, 그 상자의 알림 글을 지운다
   - [처음 값으로] 는 체크만 처음 기본값(4-3)으로 되돌린다(서버에는 아무것도 보내지 않는다)
   - 저장 뒤 주소(?saved=)나 막힌 저장 주소(/save)를 화면 주소로 바꿔 둔다 — 새로 고침해도 안내가 다시 뜨거나 다시 보낼지 묻지 않게
   저장은 상자마다 따로 된 폼 전송([저장])이 한다. 막힌 줄(disabled)은 체크가 바뀌지 않는다. */
(function () {
  'use strict';

  var BOUND_FLAG = 'teamMenusBound';

  function safeJsonParse(val, fb) {
    try {
      var parsed = JSON.parse(val);
      return parsed === null || parsed === undefined ? fb : parsed;
    } catch (err) {
      console.error('team-menus: data-first-ids 를 읽지 못했습니다', err);
      return fb;
    }
  }

  function items(box) {
    return Array.prototype.slice.call(box.querySelectorAll('[data-team-menu-item]'));
  }

  function refreshCount(box) {
    var boxes = items(box);
    var on = boxes.filter(function (el) { return el.checked; }).length;
    var count = box.querySelector('[data-team-menu-count]');
    if (count) { count.textContent = box.dataset.total + '개 중 ' + on + '개 보임'; }
  }

  function clearAlert(box) {
    var area = box.querySelector('[data-team-menu-alert]');
    if (area) { area.textContent = ''; }
  }

  function bind(root) {
    if (!root || root.dataset[BOUND_FLAG] === '1') { return; }
    root.dataset[BOUND_FLAG] = '1';

    root.addEventListener('change', function (event) {
      var target = event.target;
      if (!target || !target.matches || !target.matches('[data-team-menu-item]')) { return; }
      var box = target.closest('[data-team-menu-box]');
      if (!box) { return; }
      refreshCount(box);
      clearAlert(box);
    });

    root.addEventListener('click', function (event) {
      var button = event.target && event.target.closest ? event.target.closest('[data-team-menu-first]') : null;
      if (!button) { return; }
      var box = button.closest('[data-team-menu-box]');
      if (!box) { return; }
      var first = safeJsonParse(box.dataset.firstIds, []);
      items(box).forEach(function (el) {
        if (el.disabled) { return; }
        el.checked = first.indexOf(el.value) !== -1;
      });
      refreshCount(box);
      clearAlert(box);
    });
  }

  function cleanUrl(root) {
    var page = root && root.dataset.pageUrl;
    if (!page || !window.history || !window.history.replaceState) { return; }
    if (window.location.pathname === page && !window.location.search) { return; }
    window.history.replaceState(null, '', page + window.location.hash);
  }

  function init() {
    try {
      Array.prototype.forEach.call(document.querySelectorAll('[data-team-menus-root]'), bind);
      cleanUrl(document.querySelector('[data-team-menus-root]'));
    } catch (err) {
      console.error('team-menus: 초기화 실패', err);
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
