/**
 * 도면 작업실 'AS 도면' 카드의 파일 올리기 · 빼기 — 다른 프로그램으로 그린 도면을 AS 도면으로 보내는 길.
 * 설계서 docs/specs/2026-12-24-as-request-drawer-flow_SPEC.md §3 · 시안 ②.
 *
 * - [도면 파일 올리기] POST   /api/orders/<id>/drawing/as/files (file 여러 개. 도면이라 줄이지 않고 원본 그대로)
 * - [빼기]             DELETE /api/orders/<id>/drawing/as/files/<file_id>
 * 올린 파일은 [AS 도면 보내기](workbench-as.js)를 눌러야 나간다. 카드 잠금 · 안내 · 새로 읽기는 workbench-as.js 것을 쓴다.
 */
(function () {
  'use strict';
  if (window.__FOMS_DRAWING_AS_FILES_BOUND) return;
  window.__FOMS_DRAWING_AS_FILES_BOUND = true;

  var MAX_FILES = 20;
  var MAX_TOTAL = 50 * 1024 * 1024;   // 서버 요청 한도(request_limits 50MB)와 같다
  var NAME_OK = /\.(png|jpe?g|gif|webp|pdf)$/i;
  var busy = false;
  var lastTry = { sign: '', key: '' };   // 끊겨서 다시 올릴 때 같은 열쇠를 써서 두 번 저장되지 않게 한다

  function ui() { return window.FomsDrawingAsCard; }

  function newKey() {
    if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    return 'asf-' + Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 12);
  }

  async function send(url, options) {
    var data = null;
    try {
      var res = await fetch(url, Object.assign({ credentials: 'same-origin' }, options));
      try { data = await res.json(); } catch (_) { data = null; }
    } catch (e) {
      return { ok: false, message: '인터넷 연결을 확인하고 다시 해 주세요.' };
    }
    if (!data || !data.success) {
      return { ok: false, message: (data && (data.error || data.message)) || '저장하지 못했습니다. 잠시 뒤 다시 해 주세요.' };
    }
    return { ok: true, data: data.data || {} };
  }

  /** 올리기 전에 화면에서 먼저 거른다(서버가 내용까지 다시 본다). 문제가 없으면 빈 글. */
  function problem(files) {
    if (files.length > MAX_FILES) return '한 번에 ' + MAX_FILES + '개까지 올릴 수 있습니다.';
    var total = 0;
    for (var i = 0; i < files.length; i += 1) {
      if (!NAME_OK.test(files[i].name)) return '‘' + files[i].name + '’ 파일은 올릴 수 없습니다. 그림과 PDF만 올려 주세요.';
      if (!files[i].size) return '‘' + files[i].name + '’ 파일은 내용이 비어 있습니다.';
      total += files[i].size;
    }
    if (total > MAX_TOTAL) return '한 번에 50MB까지 올릴 수 있습니다. 나누어 올려 주세요.';
    return '';
  }

  async function upload(files) {
    var bad = problem(files);
    if (bad) {
      ui().setStatus(bad, false);
      return;
    }
    var sign = files.map(function (f) { return [f.name, f.size, f.lastModified].join('|'); }).join('/');
    if (lastTry.sign !== sign) lastTry = { sign: sign, key: newKey() };
    var form = new FormData();
    files.forEach(function (f) { form.append('file', f, f.name); });
    busy = true;
    ui().lock(true);
    ui().setStatus('파일 ' + files.length + '개를 올리고 있습니다…', true);
    var r = await send(ui().base() + '/drawing/as/files', {
      method: 'POST',
      headers: { Accept: 'application/json', 'Idempotency-Key': lastTry.key },
      body: form,
    });
    if (!r.ok) {
      busy = false;
      ui().lock(false);
      ui().setStatus(r.message, false);
      return;
    }
    // 새 그림은 서버가 그린 목록으로 보여 준다. 새로 읽을 때까지 단추는 잠가 둔다.
    ui().setStatus('파일을 올렸습니다.', true);
    ui().reloadSoon(300);
  }

  function showCount(n) {
    ui().card().querySelectorAll('[data-dw-as-send-count]').forEach(function (el) { el.textContent = String(n); });
    var btn = ui().card().querySelector('[data-dw-as-act="transfer"]');
    if (btn) btn.setAttribute('data-count', String(n));
  }

  async function drop(btn) {
    var item = btn.closest('li');
    var list = item && item.parentElement;
    busy = true;
    ui().lock(true);
    var r = await send(ui().base() + '/drawing/as/files/' + encodeURIComponent(btn.getAttribute('data-dw-as-file-drop') || ''), {
      method: 'DELETE',
      headers: { Accept: 'application/json', 'Idempotency-Key': newKey() },
    });
    if (!r.ok) {
      busy = false;
      ui().lock(false);
      ui().setStatus(r.message, false);
      return;
    }
    item.remove();
    var left = list.querySelectorAll('li').length;
    showCount(left);
    ui().setStatus('', true);
    if (!left) {   // 보낼 것이 없으면 단추와 안내가 달라진다 — 서버가 그린 화면으로 맞춘다
      ui().reloadSoon(1);
      return;
    }
    busy = false;
    ui().lock(false);
  }

  document.addEventListener('click', function (ev) {
    var t = ev.target && ev.target.closest ? ev.target : null;
    if (!t || !t.closest('#dw-as-card') || !ui()) return;
    if (t.closest('[data-dw-as-file-pick]')) {
      var input = ui().card().querySelector('[data-dw-as-file-input]');
      if (input && !busy) input.click();
      return;
    }
    var btn = t.closest('[data-dw-as-file-drop]');
    if (btn && !busy) drop(btn);
  });

  document.addEventListener('change', function (ev) {
    var input = ev.target && ev.target.matches && ev.target.matches('[data-dw-as-file-input]') ? ev.target : null;
    if (!input || !ui()) return;
    var files = Array.prototype.slice.call(input.files || []);
    input.value = '';   // 같은 파일을 다시 골라도 바뀐 것으로 알게 한다
    if (files.length && !busy) upload(files);
  });
})();
