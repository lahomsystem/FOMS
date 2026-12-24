/**
 * 긴급(P0) 빨간 창의 키 가둠 — foms-urgent-alert.js 가 줄 수 한도(300줄)를 지키려고 나눈 조각.
 * 창이 떠 있는 동안 뒤 화면 단축키(마법사 캔버스 등)가 먹지 않게 키 입력을 가두고, Tab 은 창 안 단추만 돈다.
 * 사용: var toggle = window.FOMSUrgentKeyTrap.create(function () { return { overlay: 창, refs: 단추 모음 }; });
 *       toggle(true) 로 켜고 toggle(false) 로 끈다. 반드시 foms-urgent-alert.js 보다 먼저 읽는다.
 */
(function () {
  'use strict';

  if (window.FOMSUrgentKeyTrap) return;

  var KEY_EVENTS = ['keydown', 'keypress', 'keyup'];

  function create(getState) {
    function onKey(event) {
      var state = getState();
      if (!state.overlay) return;
      var refs = state.refs;
      var btn = refs && refs.btn;
      var sound = refs && refs.sound;
      var openBtn = refs && refs.open;
      var onBtn = btn && (event.target === btn || event.target === sound || event.target === openBtn);
      var activates = onBtn && (event.key === 'Enter' || event.key === ' ' || event.key === 'Spacebar');
      event.stopImmediatePropagation();
      if (activates) return; // 버튼 기본 동작(클릭)은 살린다.
      event.preventDefault();
      if (event.type === 'keydown' && event.key === 'Tab' && sound) {
        var ring = [btn];
        if (openBtn && !openBtn.hidden) ring.push(openBtn);
        ring.push(sound);
        var at = ring.indexOf(event.target);
        ring[(at + 1) % ring.length].focus();
        return;
      }
      if (event.type === 'keydown' && btn && !btn.disabled) btn.focus();
    }

    function onFocusIn(event) {
      var state = getState();
      if (state.overlay && state.refs && !state.overlay.contains(event.target)) state.refs.btn.focus();
    }

    return function toggle(on) {
      var m = on ? 'addEventListener' : 'removeEventListener';
      KEY_EVENTS.forEach(function (t) { window[m](t, onKey, true); });
      document[m]('focusin', onFocusIn, true);
    };
  }

  window.FOMSUrgentKeyTrap = { create: create };
})();
