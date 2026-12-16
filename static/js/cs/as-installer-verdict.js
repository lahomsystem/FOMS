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
    cur = { kind: kind, orderId: pane.dataset.asiOrder, round: round, files: [], urls: [], busy: false };
    var title = sh.querySelector('[data-v-title]');
    title.textContent = name + ' 님 ' + round + '회차 AS 를 ' + v.title;
    title.className = kind;
    sh.querySelector('[data-v-sub]').textContent = v.sub(round);
    sh.querySelector('[data-v-label]').textContent = v.label;
    var ta = sh.querySelector('[data-v-text]');
    ta.value = ''; ta.placeholder = v.ph;
    var save = sh.querySelector('[data-v-save]');
    save.textContent = v.save; save.className = 'vsave ' + kind; save.disabled = false;
    drawThumbs(sh);
    sh.hidden = false;
  };

  function closeSheet() {
    var sh = sheet();
    if (sh) sh.hidden = true;
    if (cur) (cur.urls || []).forEach(function (u) { if (u) URL.revokeObjectURL(u); });
    cur = null;
  }

  async function api(url, body) {
    try {
      var res = await fetch(url, { method: 'POST', credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' }, body: JSON.stringify(body) });
      var data = await res.json().catch(function () { return null; });
      if (!data || typeof data.success !== 'boolean') return { success: false, error: SERVER_ERR };
      return data;
    } catch (err) {
      return { success: false, error: NET_ERR };
    }
  }

  async function upload(orderId, logId, files) {
    if (!files.length || !logId || typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return files.length && logId ? files.length : 0;
    try {
      var r = await window.fomsUploadOrderAttachmentsBatch({ orderId: orderId, files: files,
        folder: 'orders/' + orderId + '/attachments', category: 'as', asLogId: logId,
        sortOrders: files.map(function (_f, i) { return i; }), useDirectUpload: true });
      return r && typeof r.ok === 'number' ? Math.max(0, r.total - r.ok) : files.length;
    } catch (err) {
      return files.length;
    }
  }

  async function save(sh) {
    if (!cur || cur.busy) return;
    var job = cur, btn = sh.querySelector('[data-v-save]');
    job.busy = true; btn.disabled = true;
    var res = await api('/api/orders/' + encodeURIComponent(job.orderId) + '/as/installer-verdict', {
      verdict: V[job.kind].verdict, text: sh.querySelector('[data-v-text]').value.trim(), round: job.round,
      idempotency_key: 'asv-' + job.orderId + '-' + Date.now()
    });
    if (!res.success) {
      job.busy = false; btn.disabled = false;
      toast(res.error || res.message || SERVER_ERR, 'error');
      return;
    }
    var failed = await upload(job.orderId, (res.data || {}).log_id, job.files);
    closeSheet();
    if (ns.closeDetail) ns.closeDetail();
    toast(failed ? (V[job.kind].verdict === 'resolved' ? '완결' : '미결') + '로 저장했습니다. 사진 ' + failed + '장은 올리지 못했습니다.'
      : (job.kind === 'ok' ? '완결로 저장했습니다.' : '미결로 저장했습니다.'), failed ? 'error' : 'success');
    if (ns.reload) ns.reload();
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
