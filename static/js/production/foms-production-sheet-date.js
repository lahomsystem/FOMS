/* 생산 작업 시트 — 나눠 시공 주문의 날짜별 제작 완료(설계서 docs/specs/2026-12-17-split-date-production_SPEC.md §8-5 · §13).
 * 나눔 주문 · 쓰기 단추가 있을 때만 실린다(sheet.html). 나눔이 아닌 주문은 이 파일이 없다(지금 시트 그대로).
 *  · [12/16 제작 완료] · [12/16 완료 취소](data-foms-sheet-date = 날 YYYY-MM-DD, data-done = 1 · 0)
 *      → POST /api/orders/<id>/production/date-done {date, done}. 회색(aria-disabled)이면 요청 없이 까닭(서버 글)을 상태 줄에.
 * 묻기는 공장 단추(foms-production-sheet-factory.js)와 같은 앱 확인 창 한 번(창 조각이 없으면 브라우저 확인 창).
 * 성공하면 다시 받기(단계 · 날짜 줄 · 단추가 서버 값으로). 거절 · 연결 끊김은 상태 줄에 서버 글 그대로.
 * 시트 루트마다 한 번 묶는다(data-foms-sheet-date-bound). */
(function () {
  'use strict';

  var OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var SLOW = '응답이 없어요. 와이파이를 확인하고 다시 눌러 주세요.';
  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); }

  // 답을 20초 안에 다 못 받으면 끊는다. 답을 못 받은 일은 처리됐을 수도 있어, 답을 받을 때까지 같은 일(주소 + 몸)은 같은 열쇠로 다시 보낸다
  // (서버가 한 번만 처리). 이미 다른 단계로 넘어간 주문(INVALID_STAGE)이면 글을 보인 뒤 저장한 것처럼 화면을 다시 받는다.
  var keys = {};
  function newKey() {
    var c = window.crypto;
    return c && c.randomUUID ? c.randomUUID() : 'sheet-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 10);
  }
  function post(url, body) {
    var text = JSON.stringify(body), job = url + ' ' + text, key = (keys[job] = keys[job] || newKey());
    var stop = window.AbortController ? new window.AbortController() : null;
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key }, body: text };
    if (stop) { opts.signal = stop.signal; }
    return new Promise(function (resolve) {
      var clock = window.setTimeout(function () { resolve({ ok: false, text: SLOW }); if (stop) { stop.abort(); } }, 20000);
      fetch(url, opts).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (data) {
          window.clearTimeout(clock);
          if (data) { delete keys[job]; }
          var why = (data && (data.error || data.message)) || '';
          var moved = !!data && !data.success && (data.code || (data.data || {}).code) === 'INVALID_STAGE';
          if (moved) { window.alert(why); }
          resolve({ ok: moved || (res.ok && !!data && data.success === true), text: why });
        });
      }).catch(function () { window.clearTimeout(clock); resolve({ ok: false, text: OFFLINE }); });
    });
  }

  function bind(page) {
    if (!page || page.getAttribute('data-foms-sheet-date-bound') === '1') { return; }
    page.setAttribute('data-foms-sheet-date-bound', '1');
    var status = page.querySelector('[data-foms-sheet-status]');
    function say(text, bad) {
      if (!status) { if (bad && text) { window.alert(text); } return; }
      status.textContent = text || '';
      status.classList.toggle('is-bad', !!bad);
    }
    // 묻기 = 공장 단추와 같은 앱 창 — 제목 "12/16 제작 완료할까요?", [닫기] [12/16 제작 완료]. 떠 있는 창 위 누름은 버린다.
    function run(btn, body, label) {
      if (btn.disabled) { return; }
      var L = window.FomsProdLang, question = L && L.on && L.on() ? label + '?' : label + '할까요?';
      var id = encodeURIComponent(page.getAttribute('data-order-id') || btn.getAttribute('data-order-id') || '');
      function save() {
        btn.disabled = true;
        say(T('저장하는 중…'));
        post('/api/orders/' + id + '/production/date-done', body).then(function (r) {
          if (r.ok) { window.location.reload(); return; }
          btn.disabled = false;
          say(r.text || T(OFFLINE), true);
        });
      }
      var sp = window.FomsSheetParts;
      var box = document.querySelector('[data-foms-sheet-confirm]');
      if (box && sp && typeof sp.confirm === 'function') {
        if (box.hidden) { sp.confirm({ title: question, yes: label, no: '닫기', opener: btn, go: save }); }
        return;
      }
      if (window.confirm(question)) { save(); }
    }
    page.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || typeof t.closest !== 'function') { return; }
      var btn = t.closest('[data-foms-sheet-date]');
      if (!btn) { return; }
      e.preventDefault();
      if (btn.getAttribute('aria-disabled') === 'true') { say(btn.getAttribute('data-foms-sheet-date-why') || '', true); return; }
      run(btn, { date: btn.getAttribute('data-foms-sheet-date'), done: btn.getAttribute('data-done') === '1' },
        (btn.textContent || '').trim());
    });
  }

  function init() {
    [].slice.call(document.querySelectorAll('[data-foms-prod-sheet-page]')).forEach(bind);
  }
  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', init); } else { init(); }
})();
