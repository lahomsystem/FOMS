/* 사용자 수정 화면 '받을 알림' 칸(설계서 2026-12-18 사용자 알림 고르기 §5).
   - 묶음 체크 <-> 줄 체크 맞추기(일부만 켜졌으면 묶음 체크는 '일부' 모양)
   - "N개 중 M개 받음" 다시 쓰기 · 펼치기/접기 · [모두 받기]
   저장되는 것은 줄 체크(name="notif_on")뿐이다. 묶음 체크는 이름이 없어 보내지 않는다. */
(function () {
  'use strict';

  var BOUND_FLAG = 'notifChoiceBound';

  function items(group) {
    return Array.prototype.slice.call(group.querySelectorAll('[data-notif-item]'));
  }

  function refreshGroup(group) {
    var boxes = items(group);
    var on = boxes.filter(function (box) { return box.checked; }).length;
    var head = group.querySelector('[data-notif-group-check]');
    if (head) {
      head.checked = boxes.length > 0 && on === boxes.length;
      head.indeterminate = on > 0 && on < boxes.length;
    }
    var count = group.querySelector('[data-notif-count]');
    if (count) { count.textContent = boxes.length + '개 중 ' + on + '개 받음'; }
  }

  function setOpen(group, open) {
    var panel = group.querySelector('[data-notif-items]');
    var toggle = group.querySelector('[data-notif-toggle]');
    if (panel) { panel.hidden = !open; }
    if (toggle) {
      toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
      toggle.textContent = open ? '접기' : '펼치기';
    }
  }

  function bind(root) {
    if (!root || root.dataset[BOUND_FLAG] === '1') { return; }
    root.dataset[BOUND_FLAG] = '1';

    Array.prototype.forEach.call(root.querySelectorAll('[data-notif-group]'), refreshGroup);

    root.addEventListener('change', function (event) {
      try {
        var target = event.target;
        var group = target.closest ? target.closest('[data-notif-group]') : null;
        if (!group) { return; }
        if (target.hasAttribute('data-notif-group-check')) {
          items(group).forEach(function (box) { box.checked = target.checked; });
        }
        refreshGroup(group);
      } catch (err) {
        if (window.console) { console.error('받을 알림 칸 바꾸기 실패', err); }
      }
    });

    root.addEventListener('click', function (event) {
      try {
        var target = event.target;
        var toggle = target.closest ? target.closest('[data-notif-toggle]') : null;
        if (toggle) {
          var group = toggle.closest('[data-notif-group]');
          if (group) { setOpen(group, toggle.getAttribute('aria-expanded') !== 'true'); }
          return;
        }
        var allOn = target.closest ? target.closest('[data-notif-all-on]') : null;
        if (allOn) {
          Array.prototype.forEach.call(root.querySelectorAll('[data-notif-group]'), function (group) {
            items(group).forEach(function (box) { box.checked = true; });
            refreshGroup(group);
          });
        }
      } catch (err) {
        if (window.console) { console.error('받을 알림 칸 누르기 실패', err); }
      }
    });
  }

  function init() {
    try {
      Array.prototype.forEach.call(document.querySelectorAll('[data-notif-choice]'), bind);
    } catch (err) {
      if (window.console) { console.error('받을 알림 칸 준비 실패', err); }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
