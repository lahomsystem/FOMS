/**
 * 폰 시공 탭 AS 방문 현장 상세 — 'AS 처리 완료' 움직임(시안 as-complete-mock ② ~ ⑦). 몸통은 mobile_as_done.html.
 * 단추는 [data-asdone-act] 문서 위임 하나. 완료 = POST /api/orders/<id>/as/installer-done 뒤 받은 log_id 에 사진을 묶는다.
 * 고치기는 미리 그린 묶음을 펼칠 뿐이고, 저장 = PATCH + 지운 사진 DELETE + 새 사진 올리기. 취소는 .../cancel.
 */
(function () {
  'use strict';
  if (window.__FOMS_AS_DONE_BOUND) return;
  window.__FOMS_AS_DONE_BOUND = true;
  var MSG_KEY = 'foms-asdone-msg';
  var NET_ERR = '인터넷 연결을 확인해 주세요.';
  var SERVER_ERR = '저장하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
  var seq = 0;

  function rootOf(el) { return el && el.closest ? el.closest('[data-fld-detail]') : null; }
  function wrapOf(root) { return root ? root.querySelector('[data-asdone]') : null; }

  function showMsg(root, text) {
    var box = root && root.querySelector('[data-asdone-msg]');
    if (box) { box.textContent = text || ''; box.hidden = !text; }
  }

  function reloadDone(note) {
    try { if (note) window.sessionStorage.setItem(MSG_KEY, note); } catch (err) { /* 저장 못 해도 화면은 다시 읽는다 */ }
    var url = new URL(window.location.href);
    url.searchParams.set('tab', 'done');
    window.location.replace(url.toString());
  }

  async function api(method, url, body) {
    try {
      var res = await fetch(url, {
        method: method,
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: body ? JSON.stringify(body) : undefined
      });
      var data = null;
      try { data = await res.json(); } catch (err) { data = null; }
      if (data && typeof data.success === 'boolean') return data;
      return { success: false, error: SERVER_ERR };
    } catch (err) {
      return { success: false, error: NET_ERR };
    }
  }

  function errText(res) { return (res && (res.error || res.message)) || SERVER_ERR; }

  // ---- 사진 · 글 ----------------------------------------------------------
  function stateOf(form) {
    return form.__asdone || (form.__asdone = { files: [], removed: [], busy: false });
  }

  function actBtnFor(root, form) {
    var act = { edit: 'save', new: 'submit' }[form.getAttribute('data-asdone-form')]; // 'left' 단추는 foms-as-left.js 가 맡는다
    return act ? root.querySelector('[data-asdone-act="' + act + '"]') : null;
  }

  function refresh(form) {
    var root = rootOf(form);
    var st = stateOf(form);
    var ta = form.querySelector('[data-asdone-text]');
    var hint = form.querySelector('[data-asdone-hint]');
    var count = form.querySelector('[data-asdone-count]');
    var ready = !!(ta && ta.value.trim());
    if (count) count.textContent = form.querySelectorAll('.fld-asdone__photo').length + '장';
    if (hint) {
      hint.textContent = ready ? form.getAttribute('data-asdone-hint-ready') : '처리 내용을 적으면 완료할 수 있습니다.';
      hint.classList.toggle('fld-asdone__hint--ok', ready);
    }
    var btn = root && actBtnFor(root, form);
    if (btn) btn.disabled = !ready || st.busy;
  }

  function addChip(form, item) {
    var strip = form.querySelector('[data-asdone-strip]');
    var add = strip && strip.querySelector('.fld-asdone__add');
    if (!strip || !add) return;
    var chip = document.createElement('span');
    chip.className = 'fld-asdone__photo' + (item.isVideo ? ' fld-asdone__photo--video' : '');
    chip.setAttribute('data-asdone-new', String(item.id));
    var box = document.createElement('span');
    box.className = 'fld-asdone__thumb';
    var media = document.createElement(item.isVideo ? 'i' : 'img');
    if (item.isVideo) { media.className = 'fas fa-video'; media.setAttribute('aria-hidden', 'true'); }
    else { media.src = item.url; media.alt = '올릴 사진'; }
    box.appendChild(media);
    var x = document.createElement('button');
    x.type = 'button';
    x.className = 'fld-asdone__x';
    x.setAttribute('data-asdone-act', 'photo-remove');
    x.setAttribute('aria-label', '사진 지우기');
    x.textContent = '×';
    chip.appendChild(box);
    chip.appendChild(x);
    strip.insertBefore(chip, add);
  }

  function onFilesChosen(input) {
    var form = input.closest('[data-asdone-form]');
    if (!form) return;
    var st = stateOf(form);
    Array.prototype.forEach.call(input.files || [], function (file) {
      var isVideo = /^video\//.test(file.type || '');
      seq += 1;
      var item = { id: seq, file: file, isVideo: isVideo, url: isVideo ? '' : URL.createObjectURL(file) };
      st.files.push(item);
      addChip(form, item);
    });
    input.value = '';
    refresh(form);
  }

  function removePhoto(btn) {
    var chip = btn.closest('.fld-asdone__photo');
    var form = btn.closest('[data-asdone-form]');
    if (!chip || !form) return;
    var st = stateOf(form);
    var existing = chip.getAttribute('data-asdone-existing');
    if (existing) {
      st.removed.push(existing);
    } else {
      var id = Number(chip.getAttribute('data-asdone-new'));
      st.files = st.files.filter(function (it) {
        if (it.id === id && it.url) URL.revokeObjectURL(it.url);
        return it.id !== id;
      });
    }
    chip.remove();
    refresh(form);
  }

  // ---- 서버 부르기 ---------------------------------------------------------
  async function uploadPhotos(orderId, logId, items, startSort) {
    if (!items.length) return 0;
    if (!logId || typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return items.length;
    try {
      var result = await window.fomsUploadOrderAttachmentsBatch({
        orderId: orderId,
        files: items.map(function (it) { return it.file; }),
        folder: 'orders/' + orderId + '/attachments',
        category: 'as',
        asLogId: logId,
        sortOrders: items.map(function (_it, i) { return startSort + i; }),
        useDirectUpload: true
      });
      return result && typeof result.ok === 'number' ? Math.max(0, result.total - result.ok) : items.length;
    } catch (err) {
      return items.length;
    }
  }

  async function sendForm(root, form, editing) {
    var wrap = wrapOf(root);
    var ta = form.querySelector('[data-asdone-text]');
    var st = stateOf(form);
    var orderId = wrap && wrap.getAttribute('data-order-id');
    var note = ta ? ta.value.trim() : '';
    if (!orderId || !note || st.busy) return;
    var base = '/api/orders/' + encodeURIComponent(orderId) + '/as/installer-done';
    st.busy = true;
    showMsg(root, '');
    refresh(form);
    var logId = wrap.getAttribute('data-asdone-log') || '';
    var kept = form.querySelectorAll('.fld-asdone__photo[data-asdone-existing]').length;
    // 고칠 때는 글이 그대로여도 먼저 PATCH 로 쓴 날 안인지 서버에 가린다. 완료에는 열쇠를 붙인다(글이 바뀌면 새 열쇠).
    if (!editing && (!st.key || st.keyNote !== note)) { st.key = 'asdone-' + orderId + '-' + Date.now() + '-' + (seq += 1); st.keyNote = note; }
    var res = await api(editing ? 'PATCH' : 'POST', base, editing ? { note: note } : { note: note, idempotency_key: st.key });
    if (!res.success) {
      st.busy = false;
      showMsg(root, errText(res));
      refresh(form);
      return;
    }
    logId = (res.data && res.data.log_id) || logId;
    var failed = 0;
    for (var i = 0; i < st.removed.length; i += 1) {
      var del = await api('DELETE', '/api/orders/' + encodeURIComponent(orderId) + '/attachments/' + encodeURIComponent(st.removed[i]));
      if (!del.success) failed += 1;
    }
    failed += await uploadPhotos(orderId, logId, st.files, kept);
    reloadDone(failed ? '사진 ' + failed + '장을 올리지 못했습니다. [고치기]에서 다시 올려 주세요.' : '');
  }

  async function cancelDone(root) {
    var wrap = wrapOf(root);
    var orderId = wrap && wrap.getAttribute('data-order-id');
    if (!orderId) return;
    var dim = root.querySelector('[data-asdone-dialog]');
    var res = await api('POST', '/api/orders/' + encodeURIComponent(orderId) + '/as/installer-done/cancel', {});
    if (res.success) { reloadDone(''); return; }
    if (dim) dim.hidden = true;
    var again = dim && dim.querySelector('[data-asdone-act="cancel-do"]');
    if (again) again.disabled = false;
    showMsg(root, errText(res));
  }

  // ---- 단추 ---------------------------------------------------------------
  function openEdit(root) {
    var view = root.querySelector('[data-asdone-view]');
    var edit = root.querySelector('[data-asdone-edit]');
    var save = root.querySelector('[data-asdone-act="save"]');
    if (!edit) return;
    if (view) view.hidden = true;
    edit.hidden = false;
    if (save) save.hidden = false;
    var form = edit.querySelector('[data-asdone-form]');
    if (form) {
      refresh(form);
      var ta = form.querySelector('[data-asdone-text]');
      if (ta) ta.focus();
    }
  }

  function openDialog(root, opener) {
    var dim = root.querySelector('[data-asdone-dialog]');
    if (!dim) return;
    dim.__asdoneOpener = opener || null;
    dim.hidden = false;
    var keep = dim.querySelector('[data-asdone-act="keep"]');
    if (keep) keep.focus();
  }

  function closeDialog(dim) {
    if (!dim) return;
    dim.hidden = true;
    if (dim.__asdoneOpener && dim.__asdoneOpener.focus) dim.__asdoneOpener.focus();
  }

  function goToDoneTab(root, link) {
    var tab = root.querySelector('[data-fld-tab-key="done"]');
    if (!tab) { window.location.assign(link.getAttribute('href')); return; }
    tab.click();
    var ta = root.querySelector('[data-asdone-form="new"] [data-asdone-text]');
    if (ta) ta.focus();
  }

  document.addEventListener('click', function (ev) {
    var input = ev.target.closest ? ev.target.closest('[data-asdone-file]') : null;
    if (input) {
      if (typeof window.fomsPrepAsPhotoInput === 'function') window.fomsPrepAsPhotoInput(input);
      else input.removeAttribute('capture');
      return;
    }
    var dim = ev.target.closest ? ev.target.closest('[data-asdone-dialog]') : null;
    if (dim && ev.target === dim) { closeDialog(dim); return; }
    var btn = ev.target.closest ? ev.target.closest('[data-asdone-act]') : null;
    if (!btn) return;
    var root = rootOf(btn);
    if (!root) return;
    var act = btn.getAttribute('data-asdone-act');
    if (act === 'go') { ev.preventDefault(); goToDoneTab(root, btn); return; }
    if (act === 'photo-remove') { removePhoto(btn); return; }
    if (act === 'edit') { openEdit(root); return; }
    if (act === 'cancel-ask') { openDialog(root, btn); return; }
    if (act === 'keep') { closeDialog(btn.closest('[data-asdone-dialog]')); return; }
    if (act === 'cancel-do') { btn.disabled = true; cancelDone(root); return; }
    if (act === 'submit' || act === 'save') {
      var form = root.querySelector('[data-asdone-form="' + (act === 'save' ? 'edit' : 'new') + '"]');
      if (form) sendForm(root, form, act === 'save');
    }
  });

  document.addEventListener('change', function (ev) {
    if (ev.target.matches && ev.target.matches('[data-asdone-file]')) onFilesChosen(ev.target);
  });

  document.addEventListener('input', function (ev) {
    if (!ev.target.matches || !ev.target.matches('[data-asdone-text]')) return;
    var form = ev.target.closest('[data-asdone-form]');
    if (form) refresh(form);
  });

  document.addEventListener('keydown', function (ev) {
    var dim = document.querySelector('[data-asdone-dialog]:not([hidden])');
    if (!dim) return;
    if (ev.key === 'Escape') { closeDialog(dim); return; }
    if (ev.key !== 'Tab') return;
    // 창이 열려 있는 동안 Tab 이 창 밖으로 나가지 않게 가둔다.
    var items = Array.prototype.filter.call(dim.querySelectorAll('button:not([disabled])'), function (b) { return !b.hidden; });
    var first = items[0], last = items[items.length - 1] || first;
    var cur = document.activeElement;
    if (!dim.contains(cur)) { ev.preventDefault(); first.focus(); }
    else if (ev.shiftKey && cur === first) { ev.preventDefault(); last.focus(); }
    else if (!ev.shiftKey && cur === last) { ev.preventDefault(); first.focus(); }
  });

  function init() {
    window.fomsAsDone = { api: api, errText: errText, stateOf: stateOf, refresh: refresh, showMsg: showMsg };
    document.querySelectorAll('[data-asdone-form]').forEach(refresh);
    var root = document.querySelector('[data-fld-detail]');
    var note = '';
    try { note = window.sessionStorage.getItem(MSG_KEY) || ''; window.sessionStorage.removeItem(MSG_KEY); } catch (err) { note = ''; }
    if (root && note) showMsg(root, note);
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
