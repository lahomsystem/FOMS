/* 생산 탭 'AS' 묶음 줄 [AS 생산 완료] · [취소] — 사장님 2026-12-22 "AS도 생산에서 만들거나 자재를 챙겨야 되니깐 완료 버튼 하나는 만들어".
 * 누르면 POST /api/orders/<id>/production/as-done {done} 한 번 → 답이 오면 그 칸([data-foms-as-done])만 서버 값(as_done = {by, at_text} · null)으로
 * 다시 그린다(다른 사람이 먼저 눌렀으면 그 이름 · 그 때). 누르는 동안 단추를 잠그고, 실패하면 잠금을 풀고 상태 줄에 글(서버 글 그대로 · 끊김 글).
 * 칸 꼴은 서버 조각(home_date_macros.html 의 fph_asdone)과 같다. 서버는 쓰기 단추를 그리는 화면(can_act)의 날짜 탭에서만 이 파일을 싣는다
 * (home_scripts.html). 다른 날을 고르면 날 장이 바뀌므로 리스너는 화면 루트에 한 번만 단다(data-foms-as-done-bound — 셸 조각 교체 땐 새 루트). */
(function () {
  'use strict';

  var root = document.querySelector('[data-foms-prod-home]');
  if (!root || root.getAttribute('data-foms-as-done-bound') === '1') { return; }
  root.setAttribute('data-foms-as-done-bound', '1');

  var OFFLINE_TEXT = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var FAIL_TEXT = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
  var statusTimer = 0;

  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); } // 영어 보기 — 표 없으면 받은 글 그대로
  function EN() { var L = window.FomsProdLang; return !!(L && L.on && L.on()); }
  function el(tag, cls, text) {
    var node = document.createElement(tag);
    if (cls) { node.className = cls; }
    if (text !== undefined) { node.textContent = text; }
    return node;
  }
  function two(n) { return (n < 10 ? '0' : '') + n; }
  function nowLabel() { // 줄 서기(끊김 큐)로 넘어갔을 때만 쓰는 기기 시각 — 서버 꼴 "12/22 16:20"
    var d = new Date();
    return two(d.getMonth() + 1) + '/' + two(d.getDate()) + ' ' + two(d.getHours()) + ':' + two(d.getMinutes());
  }
  function setStatus(text, bad) {
    var box = root.querySelector('[data-foms-home-status]');
    if (!box) { return; }
    window.clearTimeout(statusTimer);
    box.classList.remove('is-undo');
    box.textContent = text;
    box.classList.toggle('is-bad', !!bad);
    statusTimer = window.setTimeout(function () {
      if (box.textContent === text) { box.textContent = ''; box.classList.remove('is-bad'); }
    }, bad ? 10000 : 4000);
  }

  // ── 칸 그리기 — state = {by, at_text}(완료) 또는 null(아직). 서버 조각과 같은 꼴(이 파일은 누를 수 있는 사람 화면에만 실린다) ──
  function paint(cell, state) {
    while (cell.firstChild) { cell.removeChild(cell.firstChild); }
    if (state) {
      var ok = el('span', 'fph-asok');
      ok.appendChild(el('b', '', '\u2713 ' + T('생산 완료')));
      var who = el('small', '', (state.by || '') + ' \u00b7 ' + (state.at_text || ''));
      if (EN()) { who.setAttribute('translate', 'no'); }
      ok.appendChild(who);
      var undo = el('button', '', EN() ? T('생산 완료 취소') : '취소');
      undo.setAttribute('type', 'button');
      ok.appendChild(undo);
      cell.appendChild(ok);
      return;
    }
    var btn = el('button', 'fph-asdone');
    btn.setAttribute('type', 'button');
    var svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('aria-hidden', 'true');
    var path = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    path.setAttribute('d', 'm5 12 5 5 9-10');
    svg.appendChild(path);
    btn.appendChild(svg);
    btn.appendChild(document.createTextNode(T('AS 생산 완료')));
    cell.appendChild(btn);
  }

  // ── 보내기 — 공용 쓰기 래퍼(시간 초과 · 끊김 분류 · CSRF)가 있으면 그것, 없으면 fetch(try/catch) ──
  function mutate(orderId, done) {
    var url = '/api/orders/' + encodeURIComponent(orderId) + '/production/as-done';
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ done: done }) };
    if (typeof window.fomsMutationFetch === 'function') { return window.fomsMutationFetch(url, opts); }
    try {
      return window.fetch(url, opts).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (data) {
          return { ok: !!data && res.ok, kind: res.ok ? 'ok' : 'error', status: res.status, data: data || {} };
        });
      }).catch(function () { return { ok: false, kind: 'network', status: 0, data: {} }; });
    } catch (err) {
      return Promise.resolve({ ok: false, kind: 'network', status: 0, data: {} });
    }
  }
  function failText(result) {
    if (!result || result.kind === 'network' || result.kind === 'timeout' || result.status === 0) { return T(OFFLINE_TEXT); }
    var server = result.data && typeof result.data.error === 'string' ? result.data.error : '';
    return server || T(FAIL_TEXT); // 서버 글 그대로(영어 계정은 서버가 영어로) — 없으면 한 가지 글
  }
  function lock(cell, on) {
    [].slice.call(cell.querySelectorAll('button')).forEach(function (b) { b.disabled = on; });
    if (on) { cell.setAttribute('aria-busy', 'true'); } else { cell.removeAttribute('aria-busy'); }
  }

  function send(cell, done) {
    lock(cell, true);
    mutate(cell.getAttribute('data-foms-as-done'), done).then(function (result) {
      if (result && result.ok && result.kind === 'queued') { // 끊긴 사이 줄 서기 — 다시 연결되면 서버로 간다
        lock(cell, false);
        paint(cell, done ? { by: '', at_text: nowLabel() } : null);
        return;
      }
      var body = result && result.data;
      if (!result || !result.ok || !body || body.success !== true) {
        lock(cell, false);
        setStatus(failText(result), true);
        return;
      }
      cell.removeAttribute('aria-busy');
      var data = body.data || {};
      paint(cell, data.as_done || null);
    });
  }

  root.addEventListener('click', function (e) {
    var btn = e.target && e.target.closest ? e.target.closest('[data-foms-as-done] button') : null;
    if (!btn || !root.contains(btn) || btn.disabled) { return; }
    var cell = btn.closest('[data-foms-as-done]');
    if (!cell || cell.getAttribute('aria-busy') === 'true') { return; } // 답을 기다리는 칸의 두 번째 누름은 버린다
    e.preventDefault();
    send(cell, btn.classList.contains('fph-asdone'));
  });
})();
