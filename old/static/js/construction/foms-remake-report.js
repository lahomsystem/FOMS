/**
 * 폰 시공 탭 [재시공 접수] 바닥 시트(시안 PhoneReport.dc.html 23-65줄). 몸통은 remake_report_sheet.html.
 * 여는 단추 [data-remake-open="<주문 id>"] 문서 위임 하나. 열 때 GET /api/orders/<id>/remake/form 으로 장 목록을 그린다.
 * 접수 = 고른 사진을 시공 첨부로 먼저 올리고(id 모음) POST /api/orders/<id>/remake 뒤 화면을 다시 읽는다.
 */
(function () {
  'use strict';
  if (window.__FOMS_REMAKE_REPORT_BOUND) return;
  window.__FOMS_REMAKE_REPORT_BOUND = true;
  var NET_ERR = '인터넷 연결을 확인해 주세요.';
  var SERVER_ERR = '접수하지 못했습니다. 잠시 뒤 다시 눌러 주세요.';
  var seq = 0;
  var st = { orderId: '', reason: '', rest: true, files: [], busy: false, key: '', opener: null };

  function dimEl() { return document.querySelector('[data-remake-sheet]'); }
  function q(sel) { var d = dimEl(); return d ? d.querySelector(sel) : null; }

  function showMsg(text) {
    var box = q('[data-remake-msg]');
    if (box) { box.textContent = text || ''; box.hidden = !text; }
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

  function errText(res) { return (res && (res.message || res.error)) || SERVER_ERR; }

  function pickedRefs() {
    return Array.prototype.map.call(document.querySelectorAll('[data-remake-sheet] [data-remake-item]:checked'), function (cb) {
      return cb.value;
    });
  }

  function refresh() {
    var send = q('[data-remake-act="submit"]');
    if (send) send.disabled = st.busy || !st.reason || !pickedRefs().length;
    if (send) send.textContent = st.busy ? '접수하는 중…' : '재시공 접수';
    document.querySelectorAll('[data-remake-sheet] [data-remake-reason]').forEach(function (b) {
      b.setAttribute('aria-pressed', b.getAttribute('data-remake-reason') === st.reason ? 'true' : 'false');
    });
    document.querySelectorAll('[data-remake-sheet] [data-remake-rest]').forEach(function (b) {
      b.setAttribute('aria-pressed', (b.getAttribute('data-remake-rest') === '1') === st.rest ? 'true' : 'false');
    });
  }

  function itemLabel(it) {
    var name = String(it.name || '');
    var spec = String(it.spec || '').split(' x ').join(' × ');
    return spec ? name + ' (' + spec + ')' : name;
  }

  function drawItems(items) {
    var box = q('[data-remake-items]');
    if (!box) return;
    box.textContent = '';
    if (!items.length) {
      var none = document.createElement('p');
      none.className = 'fld-rm-wait';
      none.textContent = '이 주문에 고를 장이 없습니다.';
      box.appendChild(none);
      return;
    }
    items.forEach(function (it) {
      var label = document.createElement('label');
      label.className = 'fld-rm-item';
      var cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.value = String(it.ref);
      cb.setAttribute('data-remake-item', '');
      var text = document.createElement('span');
      text.textContent = itemLabel(it);
      label.appendChild(cb);
      label.appendChild(text);
      box.appendChild(label);
    });
  }

  function clearPhotos() {
    st.files.forEach(function (it) { if (it.url) URL.revokeObjectURL(it.url); });
    st.files = [];
    var strip = q('[data-remake-strip]');
    if (strip) strip.querySelectorAll('.fld-rm-photo').forEach(function (n) { n.remove(); });
  }

  async function openSheet(orderId, opener) {
    var dim = dimEl();
    if (!dim || !orderId) return;
    st.orderId = orderId;
    st.reason = '';
    st.rest = true;
    st.busy = false;
    st.key = '';
    st.opener = opener || null;
    clearPhotos();
    var note = q('[data-remake-note]');
    if (note) note.value = '';
    showMsg('');
    var box = q('[data-remake-items]');
    if (box) {
      box.textContent = '';
      var wait = document.createElement('p');
      wait.className = 'fld-rm-wait';
      wait.textContent = '장 목록을 불러오는 중입니다.';
      box.appendChild(wait);
    }
    dim.hidden = false;
    document.body.classList.add('fld-rm-lock');
    refresh();
    var title = q('.fld-rm-sheet__title');
    if (title) { title.setAttribute('tabindex', '-1'); title.focus(); }
    var res = await api('GET', '/api/orders/' + encodeURIComponent(orderId) + '/remake/form');
    if (st.orderId !== orderId) return;
    if (!res.success) { drawItems([]); showMsg(errText(res)); return; }
    drawItems((res.data && res.data.items) || []);
    refresh();
  }

  function closeSheet() {
    var dim = dimEl();
    if (!dim || dim.hidden) return;
    dim.hidden = true;
    document.body.classList.remove('fld-rm-lock');
    clearPhotos();
    st.orderId = '';
    if (st.opener && st.opener.focus) st.opener.focus();
  }

  function onFilesChosen(input) {
    var strip = q('[data-remake-strip]');
    var add = strip && strip.querySelector('.fld-rm-add');
    Array.prototype.forEach.call(input.files || [], function (file) {
      var item = { id: 'rm' + (seq += 1), file: file, url: '' };
      var chip = document.createElement('div');
      chip.className = 'fld-rm-photo';
      chip.setAttribute('data-remake-photo', item.id);
      if (file.type && file.type.indexOf('image/') === 0) {
        item.url = URL.createObjectURL(file);
        var img = document.createElement('img');
        img.src = item.url;
        img.alt = '고른 사진';
        chip.appendChild(img);
      } else {
        var icon = document.createElement('i');
        icon.className = 'fas fa-video';
        icon.setAttribute('aria-hidden', 'true');
        chip.appendChild(icon);
      }
      var del = document.createElement('button');
      del.type = 'button';
      del.className = 'fld-rm-photo__del';
      del.setAttribute('data-remake-act', 'photo-remove');
      del.setAttribute('aria-label', '이 사진 빼기');
      del.textContent = '×';
      chip.appendChild(del);
      st.files.push(item);
      if (strip) strip.insertBefore(chip, add || null);
    });
    input.value = '';
  }

  function removePhoto(btn) {
    var chip = btn.closest('[data-remake-photo]');
    if (!chip) return;
    var id = chip.getAttribute('data-remake-photo');
    st.files = st.files.filter(function (it) {
      if (it.id === id && it.url) URL.revokeObjectURL(it.url);
      return it.id !== id;
    });
    chip.remove();
  }

  // 사진은 시공 첨부로 올리고, 다 올라간 것의 id 만 접수에 묶는다. 못 올린 장 수는 따로 센다.
  async function uploadPhotos(orderId) {
    if (!st.files.length) return { ids: [], failed: 0 };
    if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return { ids: [], failed: st.files.length };
    try {
      var result = await window.fomsUploadOrderAttachmentsBatch({
        orderId: orderId,
        files: st.files.map(function (it) { return it.file; }),
        folder: 'orders/' + orderId + '/attachments',
        category: 'construction',
        sortOrders: st.files.map(function (_it, i) { return i; }),
        useDirectUpload: true
      });
      var ids = [];
      ((result && result.results) || []).forEach(function (r) {
        if (r && r.success && r.attachment && r.attachment.id != null) ids.push(r.attachment.id);
      });
      return { ids: ids, failed: st.files.length - ids.length };
    } catch (err) {
      return { ids: [], failed: st.files.length };
    }
  }

  async function submit() {
    var orderId = st.orderId;
    var refs = pickedRefs();
    if (!orderId || st.busy) return;
    if (!refs.length) { showMsg('다시 만들 장을 골라 주세요.'); return; }
    if (!st.reason) { showMsg('왜 다시 만드는지 골라 주세요.'); return; }
    st.busy = true;
    showMsg('');
    refresh();
    var up = await uploadPhotos(orderId);
    if (up.failed) {
      st.busy = false;
      showMsg('사진 ' + up.failed + '장을 올리지 못했습니다. 사진을 빼거나 다시 눌러 주세요.');
      refresh();
      return;
    }
    if (!st.key) st.key = 'remake-' + orderId + '-' + Date.now() + '-' + (seq += 1);
    var note = q('[data-remake-note]');
    var res = await api('POST', '/api/orders/' + encodeURIComponent(orderId) + '/remake', {
      item_refs: refs,
      reason: st.reason,
      note: note ? note.value.trim() : '',
      photo_ids: up.ids,
      rest_installed: st.rest,
      idempotency_key: st.key
    });
    if (!res.success) {
      st.busy = false;
      showMsg(errText(res));
      refresh();
      return;
    }
    window.location.reload();
  }

  document.addEventListener('click', function (ev) {
    if (!ev.target.closest) return;
    var opener = ev.target.closest('[data-remake-open]');
    if (opener) { ev.preventDefault(); openSheet(opener.getAttribute('data-remake-open'), opener); return; }
    var dim = dimEl();
    if (!dim || dim.hidden) return;
    if (ev.target === dim) { closeSheet(); return; }
    var input = ev.target.closest('[data-remake-file]');
    if (input) {
      if (typeof window.fomsPrepAsPhotoInput === 'function') window.fomsPrepAsPhotoInput(input);
      else input.removeAttribute('capture');
      return;
    }
    var reason = ev.target.closest('[data-remake-reason]');
    if (reason) { st.reason = reason.getAttribute('data-remake-reason'); st.key = ''; showMsg(''); refresh(); return; }
    var rest = ev.target.closest('[data-remake-rest]');
    if (rest) { st.rest = rest.getAttribute('data-remake-rest') === '1'; st.key = ''; refresh(); return; }
    var btn = ev.target.closest('[data-remake-act]');
    if (!btn) return;
    var act = btn.getAttribute('data-remake-act');
    if (act === 'close') { closeSheet(); return; }
    if (act === 'photo-remove') { removePhoto(btn); st.key = ''; return; }
    if (act === 'submit') submit();
  });

  document.addEventListener('change', function (ev) {
    if (!ev.target.matches) return;
    if (ev.target.matches('[data-remake-file]')) { onFilesChosen(ev.target); st.key = ''; return; }
    if (ev.target.matches('[data-remake-item]')) { st.key = ''; showMsg(''); refresh(); }
  });

  document.addEventListener('input', function (ev) {
    if (ev.target.matches && ev.target.matches('[data-remake-note]')) st.key = '';
  });

  document.addEventListener('keydown', function (ev) {
    var dim = dimEl();
    if (!dim || dim.hidden) return;
    if (ev.key === 'Escape') closeSheet();
  });
})();
