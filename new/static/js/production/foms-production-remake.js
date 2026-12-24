/* 생산 첫 화면 재시공 카드 [제작 시작] · [제작 완료 → 출고로] — 설계서 docs/specs/2026-12-16-remake-one-item_SPEC.md §6 · 시안 FactoryTablet 39-42줄.
 * [제작 시작] = POST /api/orders/<id>/remake/make {step:'start'} → 단추가 '제작 중'으로 바뀌고 눌리지 않는다.
 * [제작 완료 → 출고로] = 도면이 막 넘어온 장(TO_FACTORY)이면 start 다음 done, 만드는 중(MAKING)이면 done 만 → 카드를 빼고 칩 숫자를 줄인다.
 * 단추는 진행 표시일 뿐 출고를 막지 않는다. 실패하면 서버 글(끊기면 끊김 글)을 상태 줄에 띄우고 카드를 그대로 둔다.
 * 서버는 쓰기 태블릿(remake_tab.can_make)에만 이 파일을 싣는다(home_scripts.html). 셸 조각 교체로 다시 실행된다 — 묶음마다 한 번. */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  var box = root && root.querySelector('[data-foms-remake]');
  if (!box || box.getAttribute('data-foms-remake-bound') === '1') { return; }
  box.setAttribute('data-foms-remake-bound', '1');

  var OFFLINE_TEXT = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var FAIL_TEXT = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
  var statusBox = root.querySelector('[data-foms-home-status]');
  var statusTimer = 0;

  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); }
  function setStatus(text, bad) {
    if (!statusBox) { return; }
    window.clearTimeout(statusTimer);
    statusBox.textContent = text;
    statusBox.classList.toggle('is-bad', !!bad);
    statusTimer = window.setTimeout(function () {
      if (statusBox.textContent === text) { statusBox.textContent = ''; statusBox.classList.remove('is-bad'); }
    }, bad ? 10000 : 4000);
  }
  function key() { return 'remake-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10); }

  async function send(orderId, step) {
    var res;
    try {
      res = await window.fetch('/api/orders/' + encodeURIComponent(orderId) + '/remake/make', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key() },
        body: JSON.stringify({ step: step })
      });
    } catch (e) {
      return { ok: false, text: T(OFFLINE_TEXT) };
    }
    var data = null;
    try { data = await res.json(); } catch (e) { data = null; }
    if (!data || !data.success) {
      return { ok: false, text: (data && data.error) ? T(String(data.error)) : T(FAIL_TEXT) };
    }
    return { ok: true, status: data.data && data.data.remake ? data.data.remake.status : '' };
  }

  function markMaking(card) {
    card.setAttribute('data-status', 'MAKING');
    var start = card.querySelector('[data-foms-remake-step="start"]');
    if (start) { start.disabled = true; start.textContent = T('제작 중'); }
  }

  function dropCard(card) {
    card.parentNode.removeChild(card);
    var left = box.querySelectorAll('[data-foms-remake-card]').length;
    var chip = root.querySelector('.fph-rm-chip');
    if (left === 0) {
      box.hidden = true;
      if (chip) { chip.hidden = true; }
    } else if (chip) {
      chip.textContent = T('재시공 {n}', { n: left });
    }
  }

  async function act(card, step) {
    var orderId = card.getAttribute('data-order-id');
    var buttons = [].slice.call(card.querySelectorAll('[data-foms-remake-step]'));
    var wasDisabled = buttons.map(function (b) { return b.disabled; });
    buttons.forEach(function (b) { b.disabled = true; });
    card.classList.add('is-busy');
    var r = { ok: true };
    if (card.getAttribute('data-status') === 'TO_FACTORY') {
      r = await send(orderId, 'start');
      if (r.ok) { markMaking(card); }
    }
    if (r.ok && step === 'done') { r = await send(orderId, 'done'); }
    card.classList.remove('is-busy');
    if (!r.ok) {
      buttons.forEach(function (b, i) { b.disabled = b.getAttribute('data-foms-remake-step') === 'start' ? card.getAttribute('data-status') !== 'TO_FACTORY' : wasDisabled[i]; });
      setStatus(r.text, true);
      return;
    }
    if (step === 'done') {
      dropCard(card);
      setStatus(T('제작 완료 — 출고로 넘겼어요'), false);
    } else {
      buttons.forEach(function (b) { if (b.getAttribute('data-foms-remake-step') === 'done') { b.disabled = false; } });
      setStatus(T('제작을 시작했어요'), false);
    }
  }

  box.addEventListener('click', function (ev) {
    var btn = ev.target.closest('[data-foms-remake-step]');
    if (!btn || btn.disabled) { return; }
    var card = btn.closest('[data-foms-remake-card]');
    if (card) { act(card, btn.getAttribute('data-foms-remake-step')); }
  });
}());
