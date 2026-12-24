/* 사용자 수정 화면 '보이는 메뉴' 칸(설계서 2026-12-20 팀별 메뉴 고르기 7-2절).
   - "11개 중 N개 보임" 다시 쓰기(못 고르는 줄은 세지 않는다)
   - 팀 기본값과 다른 줄 끝에 "이 사람만 보임" · "이 사람만 숨김" 표시
   - 팀 칸 아래 "팀을 바꾸면 …지워집니다" 안내: 한 줄이라도 팀 기본값과 다를 때만
   - [팀 기본값으로]: 체크를 팀 기본값으로 되돌림(저장은 따로 누른다)
   - 저장 단추: 보이는 줄이 0개면 보내지 않고 칸 안에 안내를 띄운다(때에 따라 보이는 줄 — 시공팀 AS — 은 세지 않는다. 서버 검사와 같다)
   저장되는 것은 줄 체크(name="menu_on")뿐이고, 더함 · 뺌 계산은 서버가 한다. 팀 기본값은 data-menu-default(JSON)로 받는다. */
(function () {
  'use strict';

  var BOUND_FLAG = 'menuChoiceBound';
  var TEXT_PLUS = '이 사람만 보임';
  var TEXT_MINUS = '이 사람만 숨김';

  function safeJsonParse(value, fallback) {
    try {
      var parsed = JSON.parse(value);
      return parsed === null || parsed === undefined ? fallback : parsed;
    } catch (err) {
      return fallback;
    }
  }

  function boxes(root) {
    return Array.prototype.slice.call(root.querySelectorAll('[data-menu-item]'));
  }

  function selectable(box) {
    return !box.disabled;
  }

  function bind(root) {
    if (!root || root.dataset[BOUND_FLAG] === '1') { return; }
    root.dataset[BOUND_FLAG] = '1';

    var defaults = safeJsonParse(root.getAttribute('data-menu-default'), []);
    var conditional = safeJsonParse(root.getAttribute('data-menu-conditional'), []);
    var total = parseInt(root.getAttribute('data-menu-total'), 10) || 0;
    var form = root.closest ? root.closest('form') : null;
    var teamNote = document.querySelector('[data-menu-team-note]');
    var zero = root.querySelector('[data-menu-zero]');

    function isDefault(box) {
      return defaults.indexOf(box.getAttribute('data-menu-item')) !== -1;
    }

    function setMark(row, kind) {
      var mark = row ? row.querySelector('[data-menu-mark]') : null;
      if (!mark) { return; }
      mark.classList.remove('foms-menu-choice__mark--plus', 'foms-menu-choice__mark--minus');
      if (!kind) {
        mark.hidden = true;
        mark.textContent = '';
        return;
      }
      mark.classList.add('foms-menu-choice__mark--' + kind);
      mark.textContent = kind === 'plus' ? TEXT_PLUS : TEXT_MINUS;
      mark.hidden = false;
    }

    function shownCount() {
      return boxes(root).filter(function (box) { return selectable(box) && box.checked; }).length;
    }

    function countableCount() {
      return boxes(root).filter(function (box) {
        return selectable(box) && box.checked && conditional.indexOf(box.getAttribute('data-menu-item')) === -1;
      }).length;
    }

    function refresh() {
      var differs = false;
      boxes(root).forEach(function (box) {
        if (!selectable(box)) { return; }
        var kind = '';
        if (box.checked !== isDefault(box)) {
          kind = box.checked ? 'plus' : 'minus';
          differs = true;
        }
        setMark(box.closest('.foms-menu-choice__row'), kind);
      });
      var count = root.querySelector('[data-menu-count]');
      if (count) { count.textContent = total + '개 중 ' + shownCount() + '개 보임'; }
      if (teamNote) { teamNote.hidden = !differs; }
    }

    function hideZero() {
      if (zero) { zero.hidden = true; }
    }

    root.addEventListener('change', function (event) {
      try {
        if (event.target && event.target.hasAttribute && event.target.hasAttribute('data-menu-item')) {
          hideZero();
          refresh();
        }
      } catch (err) {
        if (window.console) { console.error('보이는 메뉴 칸 바꾸기 실패', err); }
      }
    });

    root.addEventListener('click', function (event) {
      try {
        var target = event.target;
        if (target.closest && target.closest('[data-menu-reset]')) {
          boxes(root).forEach(function (box) {
            if (selectable(box)) { box.checked = isDefault(box); }
          });
          hideZero();
          refresh();
          return;
        }
        if (target.closest && target.closest('[data-menu-zero-close]')) { hideZero(); }
      } catch (err) {
        if (window.console) { console.error('보이는 메뉴 칸 누르기 실패', err); }
      }
    });

    if (form) {
      form.addEventListener('submit', function (event) {
        try {
          if (countableCount() === 0 && zero) {
            event.preventDefault();
            zero.hidden = false;
            if (zero.scrollIntoView) { zero.scrollIntoView({ block: 'center' }); }
          }
        } catch (err) {
          if (window.console) { console.error('보이는 메뉴 칸 저장 확인 실패', err); }
        }
      });
    }

    refresh();
  }

  function init() {
    try {
      Array.prototype.forEach.call(document.querySelectorAll('[data-menu-choice]'), bind);
    } catch (err) {
      if (window.console) { console.error('보이는 메뉴 칸 준비 실패', err); }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
