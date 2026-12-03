/* 생산 불량 알리기 창 — 설계서 docs/specs/2026-12-01-production-defect-board_SPEC.md §2-2(2판) · §2-5 · §3-5 · §4-1 · §4-2
 * (③단계, 사장님 답 132 "사진과 메모 둘 다" · 139 "작은 창에서 한꺼번에" · 162 사진만 못 올라가면 "알리지 않고 창에 남기기" ·
 * 163 알리기가 안 된 채 닫은 사진은 "그대로 두기").
 * 스위치 FOMS_PRODUCTION_DEFECT_EXTRA 를 켰을 때만 서버가 싣는다 — [불량 알리기]가 data-foms-defect-open 으로 그려지고 창 조각
 * (templates/production/partials/defect_report_sheet.html)이 화면에 한 번 있다. 꺼짐이면 이 파일이 없고 [불량 알리기]는 지금처럼
 * 사유 칩 두 번(foms-production-sheet-page.js — 그 파일은 손대지 않았다).
 * 차례: [불량 알리기] → 창(요청 0, 열 때 새 열쇠) → 사유 하나 · (사진 한 장) · (메모 한 줄) → [알리기]
 *   ① 사유가 없으면 요청 0 + "사유를 골라 주세요."
 *   ② 사진이 있으면 먼저 공용 올리기(fomsUploadOrderAttachmentsBatch — 긴 변 1920 · 분류 production · 폴더 orders/<id>/production/defect).
 *      못 올리면 알리지 않고 창에 남는다(답 162) — 다시 누르거나 [빼기] 하고 알린다.
 *   ③ POST /api/orders/<id>/production/defect {reason, memo?, attachment_id?} + Idempotency-Key(창을 열 때 만든 열쇠).
 *      실패하면 창에 남고 글. 다시 누르면 같은 열쇠 · 이미 올린 사진 번호 그대로(사진을 다시 올리지 않는다 — §4-2).
 *   ④ 잘되면 창을 닫고 상태 줄 "불량을 알렸어요" · '최근 불량' 한 줄을 바꾼다(지금 칩 길과 같은 글 · 같은 자리).
 * 창이 뜬 동안 키는 창 밖으로 안 나간다(뒤 작업 시트의 ← → 도면 넘기기 · Esc 들이 같이 움직이지 않게). 펜 찍기(stylus-tap)는 창 단추에도 그대로.
 * 셸 조각 교체로 다시 실행돼도 문서 리스너는 한 번(window.FomsDefectReport). 창은 열 때마다 문서에서 다시 찾는다. */
(function () {
  'use strict';
  if (window.FomsDefectReport) { return; }

  var OFFLINE_TEXT = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
  var TEXT = {
    pick: '사유를 골라 주세요.',
    photoFail: '사진을 올리지 못했어요. 다시 누르거나 사진을 빼고 알려 주세요.',
    photoBad: '사진을 다시 찍어 주세요.',
    again: '이미 알린 불량이에요. 바꾼 내용은 들어가지 않았어요.',
    fail: '알리지 못했어요. 잠시 뒤 다시 눌러 주세요.',
    uploading: '사진 올리는 중…',
    sending: '알리는 중…',
    send: '알리기',
    done: '불량을 알렸어요'
  };
  var MEMO_MAX = 100;
  // 영어 보기(설계서 2026-12-03 §4-4): 글은 띄울 때 바꾼다(표는 화면 몸통 data-foms-prod-words — 없으면 받은 글 그대로)
  function T(s, v) { var L = window.FomsProdLang; return L && L.t ? L.t(s, v) : String(s).replace(/\{(\w+)\}/g, function (m, k) { return v && v[k] != null ? String(v[k]) : m; }); }
  function TX(k) { return T(TEXT[k]); }
  var s = null; // 지금 연 창 {box, page, opener, orderId, key, reason, file, url, uploaded:{file, id}, busy, closed}

  function toArr(x) { return [].slice.call(x || []); }
  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function hm(d) { return pad(d.getHours()) + ':' + pad(d.getMinutes()); }
  function fmtAt(iso) {
    var d = new Date(iso || '');
    return isNaN(d.getTime()) ? '' : (d.getMonth() + 1) + '/' + d.getDate() + ' ' + hm(d);
  }
  function newKey() { var c = window.crypto; return c && typeof c.randomUUID === 'function' ? c.randomUUID() : 'dfx-' + Date.now() + '-' + Math.random().toString(16).slice(2); }
  function q(sel) { return s && s.box ? s.box.querySelector(sel) : null; }

  function setError(text) {
    var el = q('[data-foms-defect-report-error]');
    if (!el) { return; }
    el.textContent = text || '';
    el.hidden = !text;
  }
  function syncSend() {
    var btn = q('[data-foms-defect-report-send]');
    if (!btn) { return; }
    if (s.reason) { btn.removeAttribute('aria-disabled'); } else { btn.setAttribute('aria-disabled', 'true'); }
  }
  function setBusy(label) {
    s.busy = !!label;
    var btn = q('[data-foms-defect-report-send]');
    if (btn) { btn.textContent = label || TX('send'); }
    var panel = q('[role="dialog"]');
    if (panel) { if (label) { panel.setAttribute('aria-busy', 'true'); } else { panel.removeAttribute('aria-busy'); } }
    var memo = q('[data-foms-defect-report-memo]');
    if (memo) { memo.readOnly = !!label; }
  }
  function showPhoto() {
    var prev = q('[data-foms-defect-report-preview]');
    var img = q('[data-foms-defect-report-img]');
    if (prev) { prev.hidden = !s.file; }
    if (img) { if (s.url) { img.src = s.url; } else { img.removeAttribute('src'); } }
  }
  function dropUrl() {
    if (s && s.url && window.URL && typeof window.URL.revokeObjectURL === 'function') { window.URL.revokeObjectURL(s.url); }
    if (s) { s.url = ''; }
  }

  // ── 열기 · 닫기 ──
  function open(btn) {
    var page = btn.closest('[data-foms-prod-sheet-page]');
    var box = document.querySelector('[data-foms-defect-report]');
    if (!page || !box) { return; }
    if (s && !s.closed) { close(); }
    s = { box: box, page: page, opener: btn, orderId: page.getAttribute('data-order-id'), key: newKey(), reason: '', file: null, url: '',
      uploaded: null, busy: false, closed: false };
    var who = q('[data-foms-defect-report-who]');
    if (who) { who.textContent = [btn.getAttribute('data-foms-defect-name') || '', '#' + s.orderId].filter(Boolean).join(' '); }
    toArr(box.querySelectorAll('[data-foms-defect-report-reason]')).forEach(function (c) { c.setAttribute('aria-pressed', 'false'); });
    var memo = q('[data-foms-defect-report-memo]');
    if (memo) { memo.value = ''; }
    var file = q('[data-foms-defect-report-file]');
    if (file) { file.value = ''; }
    setError('');
    setBusy('');
    showPhoto();
    syncSend();
    bindBox(box);
    box.hidden = false;
    box.setAttribute('aria-hidden', 'false');
    if (document.body) { document.body.classList.add('foms-reason-sheet-open'); }
    var first = box.querySelector('[data-foms-defect-report-reason]');
    if (first && typeof first.focus === 'function') { first.focus(); }
  }
  function close() {
    if (!s) { return; }
    var box = s.box;
    var opener = s.opener;
    s.closed = true; // 올리는 중에 닫으면 그 뒤 알리지 않는다(올라간 사진은 주문 첨부 '생산' 칸에 그대로 — 답 163)
    dropUrl();
    box.hidden = true;
    box.setAttribute('aria-hidden', 'true');
    if (document.body) { document.body.classList.remove('foms-reason-sheet-open'); }
    if (opener && document.contains(opener) && typeof opener.focus === 'function') { opener.focus(); }
  }
  function isOpen() { return !!s && !s.closed && !!s.box && !s.box.hidden && document.contains(s.box); }

  // 창 안의 키는 창 밖(문서)으로 보내지 않는다 — Esc = 닫기, Tab = 창 안에서만 돈다
  function bindBox(box) {
    if (box.getAttribute('data-foms-defect-report-bound') === '1') { return; }
    box.setAttribute('data-foms-defect-report-bound', '1');
    box.addEventListener('keydown', function (e) {
      e.stopPropagation();
      if (!isOpen()) { return; }
      if (e.key === 'Escape') { e.preventDefault(); close(); return; }
      if (e.key !== 'Tab') { return; }
      var stops = toArr(box.querySelectorAll('button, input[type="text"]')).filter(function (n) {
        return !n.disabled && !n.closest('[hidden]');
      });
      if (!stops.length) { return; }
      var i = stops.indexOf(document.activeElement);
      e.preventDefault();
      stops[(i + (e.shiftKey ? -1 : 1) + stops.length) % stops.length].focus();
    });
  }

  // ── 고르기 ──
  function pick(chip) {
    if (s.busy) { return; }
    s.reason = chip.getAttribute('data-foms-defect-report-reason') || '';
    toArr(s.box.querySelectorAll('[data-foms-defect-report-reason]')).forEach(function (c) { c.setAttribute('aria-pressed', c === chip ? 'true' : 'false'); });
    setError('');
    syncSend();
  }
  function takeFile(input) {
    var f = input.files && input.files[0];
    input.value = ''; // 같은 사진을 다시 골라도 바뀜이 오게
    if (!f || !s || s.busy) { return; }
    if (f.type && f.type.indexOf('image/') !== 0) { setError(TX('photoBad')); return; }
    dropUrl();
    s.file = f;
    s.url = window.URL && typeof window.URL.createObjectURL === 'function' ? window.URL.createObjectURL(f) : '';
    setError('');
    showPhoto();
  }
  function dropPhoto() {
    if (s.busy) { return; }
    dropUrl();
    s.file = null;
    setError('');
    showPhoto();
  }
  function memoText() {
    var el = q('[data-foms-defect-report-memo]');
    return String((el && el.value) || '').split(/\s+/).filter(Boolean).join(' ').slice(0, MEMO_MAX);
  }

  // ── 보내기 ──
  function upload(state) {
    if (state.uploaded && state.uploaded.file === state.file) { return Promise.resolve(state.uploaded.id); } // 이미 올린 사진 — 다시 안 올림
    var batch = window.fomsUploadOrderAttachmentsBatch;
    if (typeof batch !== 'function') { return Promise.resolve(null); }
    var file = state.file;
    try {
      return Promise.resolve(batch({ orderId: state.orderId, files: [file], category: 'production',
        folder: 'orders/' + state.orderId + '/production/defect', useDirectUpload: true, maxLongSide: 1920 }))
        .then(function (res) {
          var r = res && res.results && res.results[0];
          var id = r && r.success && r.attachment && r.attachment.id;
          if (!id) { return null; }
          state.uploaded = { file: file, id: id };
          return id;
        }, function () { return null; });
    } catch (err) {
      return Promise.resolve(null);
    }
  }
  function post(state, body) {
    var url = '/api/orders/' + encodeURIComponent(state.orderId) + '/production/defect';
    var opts = { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Idempotency-Key': state.key },
      body: JSON.stringify(body) };
    if (typeof window.fomsMutationFetch === 'function') { return window.fomsMutationFetch(url, opts); }
    try {
      return window.fetch(url, opts).then(function (res) {
        return res.json().catch(function () { return null; }).then(function (data) {
          return { ok: !!data && res.ok && data.success !== false, kind: res.ok ? 'ok' : 'error', status: res.status, data: data || {} };
        });
      }).catch(function () { return { ok: false, kind: 'network', status: 0, data: {} }; });
    } catch (err) {
      return Promise.resolve({ ok: false, kind: 'network', status: 0, data: {} });
    }
  }
  function succeeded(r) { return !!r && r.ok && (r.kind === 'queued' || (!!r.data && r.data.success !== false)); }
  function failText(r) {
    if (!r || r.kind === 'network' || r.kind === 'timeout' || r.status === 0) { return T(OFFLINE_TEXT); }
    var d = r.data || {};
    if (d.code === 'IDEMPOTENCY_KEY_CONFLICT') { return TX('again'); } // 앞 누름이 이미 들어갔는데 고른 값을 바꿔 다시 누름
    return typeof d.error === 'string' && d.error ? d.error : TX('fail');
  }
  function netLine(page, bad) {
    var net = page.querySelector('[data-foms-sheet-net]');
    if (!net) { return; }
    net.textContent = bad ? T('연결 끊김') : T('연결 좋음');
    net.classList.toggle('is-ok', !bad);
    net.classList.toggle('is-bad', bad);
  }
  function reported(state, result) {
    var page = state.page;
    var latest = (result.data && result.data.data && result.data.data.latest) || { reason: state.reason };
    var recent = page.querySelector('[data-foms-sheet-defect-recent]');
    if (recent) {
      var who = [String(latest.by_name || '').trim(), fmtAt(latest.at)].filter(Boolean).join(' ');
      recent.textContent = [T('최근 불량') + ' · ' + T(latest.reason || state.reason)].concat(who ? [who] : []).join(' · ');
      recent.hidden = false;
    }
    var status = page.querySelector('[data-foms-sheet-status]');
    if (status) {
      var hasNet = !!page.querySelector('[data-foms-sheet-net]'); // 전체 화면 시트 = "저장됨 HH:MM · 불량을 알렸어요"(지금 칩 길과 같은 글)
      status.textContent = hasNet ? T('저장됨 {hm}', { hm: hm(new Date()) }) + ' · ' + TX('done') : TX('done');
      status.classList.remove('is-bad');
      status.classList.add('is-ok');
    }
    netLine(page, false);
  }
  function submit() {
    if (!s || s.busy) { return; }
    if (!s.reason) { setError(TX('pick')); return; }
    var state = s;
    setError('');
    setBusy(state.file ? TX('uploading') : TX('sending'));
    var photo = state.file ? upload(state) : Promise.resolve(null);
    photo.then(function (id) {
      if (state.closed) { return null; }
      if (state.file && !id) { setBusy(''); setError(TX('photoFail')); return null; } // 답 162 — 알리지 않고 창에 남김
      setBusy(TX('sending'));
      var body = { reason: state.reason };
      var memo = memoText();
      if (memo) { body.memo = memo; }
      if (id) { body.attachment_id = id; }
      return post(state, body).then(function (result) {
        var ok = succeeded(result);
        netLine(state.page, !ok && (!result || result.kind === 'network' || result.kind === 'timeout' || result.status === 0));
        if (ok) { reported(state, result); }
        if (state.closed) { return; }
        setBusy('');
        if (ok) { close(); return; }
        setError(failText(result));
      });
    });
  }

  // ── 문서 리스너(한 번) ──
  document.addEventListener('click', function (e) {
    var t = e.target;
    if (!t || typeof t.closest !== 'function') { return; }
    var opener = t.closest('[data-foms-defect-open]');
    if (opener) { e.preventDefault(); open(opener); return; }
    if (!isOpen() || !s.box.contains(t)) { return; }
    if (t.closest('[data-foms-defect-report-close]')) { close(); return; }
    var chip = t.closest('[data-foms-defect-report-reason]');
    if (chip) { pick(chip); return; }
    if (t.closest('[data-foms-defect-report-pick]')) {
      var input = q('[data-foms-defect-report-file]');
      if (input && !s.busy) { input.click(); }
      return;
    }
    if (t.closest('[data-foms-defect-report-drop]')) { dropPhoto(); return; }
    if (t.closest('[data-foms-defect-report-send]')) { submit(); }
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t && typeof t.closest === 'function' && t.closest('[data-foms-defect-report-file]') && isOpen()) { takeFile(t); }
  });

  window.FomsDefectReport = { open: open, close: close };
})();
