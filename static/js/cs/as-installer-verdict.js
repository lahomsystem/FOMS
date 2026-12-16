/**
 * AS 담당 기사님 폰 AS 탭 — 완결 · 미결 창(시안 mobile-as-installer-tab.html 10판 vsheet 928~942행 · 동작 1003~1041행).
 * 저장 = POST /api/orders/<id>/as/installer-verdict → 돌려받은 log_id 에 사진을 붙인다(기사 'AS 완료'와 같은 올리기 길).
 * 저장 뒤 상세를 닫고 목록을 다시 읽는다.
 */
(function () {
  'use strict';
  var ns = window.FomsAsInstaller = window.FomsAsInstaller || {};
  var NET_ERR = '인터넷 연결을 확인해 주세요.';
  var SERVER_ERR = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
  var V = {
    ok: { verdict: 'resolved', title: '완결로 정할까요?', save: '완결 저장', label: '한 줄 메모 (비워도 됩니다)',
      ph: '예: 경첩 교체, 문 수평 맞춤', sub: function () { return '이번 AS 를 끝냅니다.'; } },
    ng: { verdict: 'unresolved', title: '미결로 정할까요?', save: '미결 저장', label: '다시 가야 하는 까닭 (비워도 됩니다)',
      ph: '예: 문짝 교체 필요, 새 문짝 주문',
      sub: function (r) { return '다시 가야 하는 AS 입니다. ' + (r + 1) + '회차가 열리고, 사무실이 방문 날짜를 잡습니다.'; } }
  };
  var cur = null;
  var seq = 0;

  function sheet() { return document.querySelector('[data-asi-root] [data-asi-vsheet]'); }
  function toast(msg, kind) { if (typeof window.showToast === 'function') window.showToast(msg, kind || 'info'); }

  function drawThumbs(sh) {
    var wrap = sh.querySelector('[data-v-thumbs]');
    (cur.urls || []).forEach(function (u) { if (u) URL.revokeObjectURL(u); });
    cur.urls = cur.files.map(function (f) { return /^image\//.test(f.type) ? URL.createObjectURL(f) : ''; });
    wrap.innerHTML = cur.files.map(function (f, i) {
      var inner = cur.urls[i] ? '<img src="' + cur.urls[i] + '" alt="">' : '영상 ' + (i + 1);
      return '<div class="vthumb">' + inner + '<button type="button" aria-label="사진 빼기" data-v-drop="' + i + '">×</button></div>';
    }).join('');
  }

  ns.openVerdict = function (kind, pane) {
    var sh = sheet(), v = V[kind];
    if (!sh || !v || !pane) return;
    var name = pane.dataset.asiName || '', round = Number(pane.dataset.asiRound) || 1;
    cur = { kind: kind, orderId: pane.dataset.asiOrder, round: round, files: [], urls: [], busy: false, key: '', keyText: '', logId: '', saved: false };
    var title = sh.querySelector('[data-v-title]');
    title.textContent = name + ' 님 ' + round + '회차 AS 를 ' + v.title;
    title.className = kind;
    sh.querySelector('[data-v-sub]').textContent = v.sub(round);
    sh.querySelector('[data-v-label]').textContent = v.label;
    var ta = sh.querySelector('[data-v-text]');
    ta.value = ''; ta.disabled = false; ta.placeholder = v.ph;
    var save = sh.querySelector('[data-v-save]');
    save.textContent = v.save; save.className = 'vsave ' + kind; save.disabled = false;
    drawThumbs(sh);
    sh.hidden = false;
  };

  function closeSheet() {
    var sh = sheet(), saved = !!(cur && cur.saved);
    if (sh) sh.hidden = true;
    if (cur) (cur.urls || []).forEach(function (u) { if (u) URL.revokeObjectURL(u); });
    cur = null;
    if (saved) { if (ns.closeDetail) ns.closeDetail(); refreshBoard(); }
  }

  // 셸이 /erp/as 조각을 5분 캐시한다 — 판정을 저장했으면 그 캐시를 비워 끝낸 건이 진행 중에 다시 보이지 않게 한다.
  function refreshBoard() {
    var shell = window.FOMS_ERP_SHELL;
    try {
      if (shell && typeof shell.invalidateFragmentCache === 'function') shell.invalidateFragmentCache(window.location.origin + '/erp/as');
    } catch (err) { /* 캐시를 못 비워도 아래 다시 읽기로 화면은 맞춘다 */ }
    if (ns.reload) ns.reload();
  }

  async function api(url, body) {
    try {
      var res = await fetch(url, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(body) });
      var data = await res.json().catch(function () { return null; });
      if (!data || typeof data.success !== 'boolean') return { success: false, error: SERVER_ERR, status: res.status };
      data.status = res.status;
      return data;
    } catch (err) {
      return { success: false, error: NET_ERR };
    }
  }

  // 올리지 못한 파일 목록을 돌려준다(없으면 빈 배열) — 창에 남겨 다시 올릴 수 있게.
  async function upload(orderId, logId, files) {
    if (!files.length) return [];
    if (!logId || typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return files.slice();
    var okFiles = [];
    try {
      await window.fomsUploadOrderAttachmentsBatch({ orderId: orderId, files: files,
        folder: 'orders/' + orderId + '/attachments', category: 'as', asLogId: logId,
        sortOrders: files.map(function (_f, i) { return i; }), useDirectUpload: true,
        onFileDone: function (p) {
          if (p && p.result && p.result.success && p.entry) okFiles.push(p.entry.originalFile || p.entry.file);
        } });
    } catch (err) {
      return files.filter(function (f) { return okFiles.indexOf(f) < 0; });
    }
    return files.filter(function (f) { return okFiles.indexOf(f) < 0; });
  }

  async function finishSave(sh, job, btn, failed) {
    var label = V[job.kind].verdict === 'resolved' ? '완결' : '미결';
    job.busy = false; btn.disabled = false;
    if (failed.length) {
      job.files = failed; drawThumbs(sh);
      btn.textContent = '사진 다시 올리기';
      sh.querySelector('[data-v-text]').disabled = true;
      toast(label + '로 저장했습니다. 사진 ' + failed.length + '장은 올리지 못했습니다. [사진 다시 올리기]를 눌러 주세요.', 'error');
      return;
    }
    job.files = [];
    closeSheet();
    toast(label + '로 저장했습니다.', 'success');
  }

  async function save(sh) {
    if (!cur || cur.busy) return;
    var job = cur, btn = sh.querySelector('[data-v-save]');
    job.busy = true; btn.disabled = true;
    if (job.saved) {  // 판정은 이미 저장됨 — 못 올린 사진만 다시 올린다.
      await finishSave(sh, job, btn, await upload(job.orderId, job.logId, job.files));
      return;
    }
    var text = sh.querySelector('[data-v-text]').value.trim();
    // 열쇠는 창을 열 때 하나, 판정 · 글이 바뀔 때만 새로 만든다(같은 내용을 다시 보내면 서버가 처음 결과를 돌려준다).
    var keyBase = V[job.kind].verdict + '|' + text;
    if (!job.key || job.keyText !== keyBase) { job.key = 'asv-' + job.orderId + '-' + Date.now() + '-' + (seq += 1); job.keyText = keyBase; }
    var res = await api('/api/orders/' + encodeURIComponent(job.orderId) + '/as/installer-verdict', {
      verdict: V[job.kind].verdict, text: text, round: job.round, idempotency_key: job.key
    });
    if (!res.success) {
      job.busy = false; btn.disabled = false;
      toast(res.error || res.message || SERVER_ERR, 'error');
      if (res.status === 409) { closeSheet(); if (ns.closeDetail) ns.closeDetail(); refreshBoard(); }  // 이미 정한 건 — 목록을 다시 읽는다
      return;
    }
    job.saved = true; job.logId = (res.data || {}).log_id || '';
    await finishSave(sh, job, btn, await upload(job.orderId, job.logId, job.files));
  }

  document.addEventListener('click', function (e) {
    var sh = sheet();
    if (!sh || sh.hidden || !sh.contains(e.target)) return;
    if (e.target === sh || e.target.closest('[data-v-cancel]')) { if (!(cur && cur.busy)) closeSheet(); return; }
    if (e.target.closest('[data-v-save]')) { save(sh); return; }
    var drop = e.target.closest('[data-v-drop]');
    if (drop && cur) { cur.files.splice(Number(drop.dataset.vDrop), 1); drawThumbs(sh); return; }
    if (e.target.closest('[data-v-photo]')) {
      var input = sh.querySelector('[data-v-file]');
      if (typeof window.fomsPrepAsPhotoInput === 'function') window.fomsPrepAsPhotoInput(input); else input.removeAttribute('capture');
      input.click();
    }
  });
  document.addEventListener('change', function (e) {
    var sh = sheet();
    if (!sh || !cur || !e.target.matches || !e.target.matches('[data-v-file]') || !sh.contains(e.target)) return;
    cur.files = cur.files.concat(Array.prototype.slice.call(e.target.files || []));
    e.target.value = '';
    drawThumbs(sh);
  });
})();
