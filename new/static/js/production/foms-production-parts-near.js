/* 생산 파트 도면 카드 — 누른 뒤 알림 글을 누른 카드 가까이(UI 평가 D7, 2026-11-29 — 화면 아래 가운데 작은 칸이라 누른 카드와 멀었다).
 * 알림 칸([data-foms-home-status] — 글은 parts.js setStatus 가 쓴 그대로)을 누른 카드의 그림 칸 아래쪽 안에 띄운다(넘김 말풍선과 같은
 *   자리 — 어느 단추도 안 덮고 누름은 그림으로 통과). 카드 밖 단추(판 머리 [남은 N장 모두 기본])는 그 단추 바로 아래.
 *   자리는 누른 때 잰 카드 — 쓰기 뒤 카드가 판에서 빠졌으면('내 공정'에 담김 · 오늘 끝낸 것 · 칸 거르개로 숨음) 지금처럼 화면 아래 가운데
 *   (UI 평가 R2 — 그 자리로 들어온 다른 카드 위에 뜨면 그 장 글로 읽혔다). 6초 뒤 숨는다(글은 그대로 —
 *   넘김 말풍선과 같은 시간). 카드가 빠져 아래 가운데로 간 글도 같은 6초에 숨는다(사장님 답 97, 2026-12-01 — 안 숨어 다음 카드
 *   단추를 가렸다). 크게 보기 안 단추로 쓴 때 · 다른 곳이 알림 칸에 글을 쓰면 지금처럼 화면 아래 가운데.
 * 꼴 · 터치 화면만은 parts.css(.is-near · .is-below · .is-out — PC 는 지금 그대로). 요청 없음. 쓰기(parts.js) 앞에 싣는다(누른 카드를 먼저 잰다).
 * 화면 크기 배율(html zoom)에서는 잰 값을 배율로 나눠 CSS 값으로(펜 글 칸과 같은 규칙). 화면마다 한 번(.near). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root) { return; }
  var bound = window.__FOMS_PROD_PARTS_BOUND = window.__FOMS_PROD_PARTS_BOUND || {};
  if (bound.near === root) { return; }
  bound.near = root;

  var HIDE_MS = 6000;
  var last = null; // 누른 곳 {el, card, rect}
  var said = null; // 이 파일이 자리를 잡아 준 글
  var timer = 0;
  var watch = null; // 띄운 동안 누른 카드가 나중에 빠지는지(내 공정 · 작업 중 화면은 쓰기 뒤 화면을 다시 받아 바꿔 끼운다 — flow.js)
  function zoom() { var z = typeof window.fomsUiZoom === 'function' ? Number(window.fomsUiZoom()) || 1 : 1; return z > 0 ? z : 1; }
  function px(v) { return Math.round(v / zoom()) + 'px'; }
  function viewing() { var v = root.querySelector('[data-pp-viewer]'); return !!v && !v.hidden; }
  function reset(box) { box.classList.remove('is-near', 'is-below', 'is-out'); }

  // 카드 단추(판 머리 일괄 단추 포함)를 누른 때 — 창 안 단추는 아니다. 쓰기 JS(같은 root 리스너)보다 먼저 잰다
  root.addEventListener('click', function (e) {
    var t = e.target;
    var btn = t && typeof t.closest === 'function' ? t.closest('[data-pp-act]') : null;
    if (!btn || btn.closest('[data-pp-modal]')) { return; }
    var card = btn.closest('[data-pp-card], [data-pp-away]');
    var el = (card && card.querySelector('.pp-img')) || card || btn;
    last = { el: el, card: !!card, rect: el.getBoundingClientRect(), sx: window.scrollX || 0, sy: window.scrollY || 0 };
  }, true);
  // 카드 밖 단추(판 머리 일괄 단추)가 숨었으면 누른 때 그 자리(문서 자리 — 창을 닫으며 판 머리로 초점이 가 화면이 굴러도 같은 칸)
  function gone() {
    var r = last.rect;
    var dx = (window.scrollX || 0) - last.sx;
    var dy = (window.scrollY || 0) - last.sy;
    return { left: r.left - dx, width: r.width, bottom: r.bottom - dy };
  }

  function unwatch() { if (watch) { watch.disconnect(); watch = null; } }
  // 6초 뒤 숨김(글은 그대로) — 누른 카드 가까이든 카드가 빠져 아래 가운데든 같다(답 97). 그사이 글이 바뀌면 그 글은 안 숨긴다
  function later(box) {
    timer = setTimeout(function () { unwatch(); if (box.textContent === said) { box.classList.add('is-out'); } }, HIDE_MS);
  }
  // 띄운 뒤 누른 카드가 판에서 빠지면(화면을 다시 받아 그 카드가 '오늘 끝낸 것'으로 감 등) 그 자리에 들어온 다른 카드 위에 남지 않게 아래 가운데로
  // — 걸어 둔 6초 숨김은 그대로 간다(답 97)
  function follow(box) {
    if (!last.card || typeof window.MutationObserver !== 'function') { return; }
    watch = new window.MutationObserver(function () {
      if (box.textContent !== said) { unwatch(); return; }
      if (!document.contains(last.el) || last.el.offsetParent === null) { unwatch(); box.classList.remove('is-near', 'is-below'); }
    });
    watch.observe(root, { childList: true, subtree: true });
  }

  // parts.js setStatus 가 글을 쓴 바로 뒤 부른다
  function place(box) {
    clearTimeout(timer);
    unwatch();
    var live = last && document.contains(last.el) && last.el.offsetParent !== null;
    // 누른 카드가 판에서 빠졌으면(내 공정에 담김 · 오늘 끝낸 것 · 칸 거르개) 지금 자리(아래 가운데) — 그 자리로 들어온 다른 카드 위에 뜨면
    // 그 장 글로 읽혔다(UI 평가 R2, 2026-11-29 갈래 1). 그 자리에서도 6초 뒤 숨는다(답 97). 판 머리 단추(카드 밖)는 그대로 단추 아래
    if (last && last.card && !live) { reset(box); said = box.textContent; later(box); return; }
    var r = live ? last.el.getBoundingClientRect() : last && gone();
    if (!box.textContent || !r || !r.width || viewing()) { said = null; reset(box); return; }
    var high = window.innerHeight || 720;
    var y = last.card ? Math.min(Math.max(r.bottom - 8, 170), high - 16) : Math.min(r.bottom + 8, high - 80); // 위 막대(73px) 아래 · 화면 안
    if (box.style && box.style.setProperty) {
      box.style.setProperty('--pp-near-x', px(r.left + r.width / 2));
      box.style.setProperty('--pp-near-y', px(y));
      box.style.setProperty('--pp-near-w', px(Math.max(r.width - 12, 240)));
    }
    said = box.textContent;
    box.classList.remove('is-out');
    box.classList.add('is-near');
    box.classList.toggle('is-below', !last.card);
    later(box);
    follow(box);
  }

  // 다른 곳(도면 수정 요청 · 첫 화면 JS)이 알림 칸에 글을 쓰면 지금 자리(아래 가운데)로
  var box = root.querySelector('[data-foms-home-status]');
  if (box && typeof window.MutationObserver === 'function') {
    new window.MutationObserver(function () { if (box.textContent !== said) { said = null; reset(box); } })
      .observe(box, { childList: true, characterData: true, subtree: true });
  }

  window.FomsPartsNear = place;
})();
