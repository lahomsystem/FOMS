/**
 * 도면 작업실 실행판 'AS 도면' 카드(#dw-as-card) — 완료 주문 AS 도면.
 * 설계서 docs/specs/2026-11-11-as-drawing-after-completion_SPEC.md §4.
 *
 * - [AS 도면 시작]   POST /api/orders/<id>/drawing/as/start
 *                    AS 접수가 없으면 접수까지 하고, 체크가 켜져 있으면 채널톡 AS방 접수
 *                    (지금 AS PUSH: POST /api/channel/push-manual push_kind='as')를 잇는다.
 * - [AS 도면 보내기] POST .../drawing/as/transfer (ERP 에서 그린 도면 + 올린 파일. 올리기 · 빼기는 workbench-as-files.js)
 * - [확인했어요]     POST .../drawing/as/confirm
 * - [고쳐 주세요]    POST .../drawing/as/request-revision {reason}
 * - [그만두기]       POST .../drawing/as/cancel
 * 성공하면 화면을 다시 읽는다(카드·목록 칸이 서버 값으로 맞춰진다).
 */
(function () {
  'use strict';
  if (window.__FOMS_DRAWING_AS_BOUND) return;
  window.__FOMS_DRAWING_AS_BOUND = true;

  function card() { return document.getElementById('dw-as-card'); }

  function setStatus(text, ok) {
    var el = card() && card().querySelector('[data-dw-as-status]');
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('d-none', !text);
    el.classList.toggle('text-success', !!ok);
    el.classList.toggle('text-danger', !ok);
  }

  async function post(url, body) {
    var data = {};
    try {
      var res = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(body || {}),
      });
      try { data = await res.json(); } catch (_) { data = {}; }
    } catch (e) {
      data = { success: false, error: '인터넷 연결을 확인해 주세요.' };
    }
    if (!data || !data.success) {
      return { ok: false, message: (data && (data.error || data.message)) || '저장하지 못했어요. 잠시 뒤 다시 해 주세요.' };
    }
    return { ok: true, data: data.data || data };
  }

  function base() {
    var c = card();
    return c ? '/api/orders/' + encodeURIComponent(c.getAttribute('data-order-id') || '') : '';
  }

  /** 저장하는 동안 카드 단추를 모두 잠근다(두 번 눌러도 한 번만 간다). 원래 잠겨 있던 단추는 그대로 둔다. */
  function lock(on) {
    var c = card();
    if (!c) return;
    c.querySelectorAll('button').forEach(function (b) {
      if (on && !b.disabled) { b.disabled = true; b.setAttribute('data-dw-as-locked', '1'); }
      if (!on && b.hasAttribute('data-dw-as-locked')) { b.disabled = false; b.removeAttribute('data-dw-as-locked'); }
    });
  }

  /** 보낸 바로 뒤 — 새로 읽기 전에 머리 상태와 안내부터 바꾼다(시안 2026-12-24 ②). */
  function showSent() {
    var state = card().querySelector('[data-dw-as-state]');
    if (state) {
      state.textContent = '보냈어요 · 확인 기다림';
      state.className = 'dw-as-status is-transferred';
    }
    var note = card().querySelector('[data-dw-as-note]');
    if (note) note.textContent = '보냈습니다. 요청 알림에 ‘완료’로 표시되고, 주문 이미지 섹션 AS와 생산 탭에 나옵니다.';
  }

  function reloadSoon(ms) { window.setTimeout(function () { window.location.reload(); }, ms || 600); }

  /** 시작 창 사진을 방금 만든 AS 접수 기록에 묶어 올린다(도면팀은 이 경우에만 AS 사진을 올릴 수 있다). */
  async function uploadPhotos(files, receptionLogId) {
    var c = card();
    var orderId = c.getAttribute('data-order-id') || '';
    var failed = 0;
    for (var i = 0; i < files.length; i += 1) {
      var file = files[i];
      // AS 사진은 주문 화면과 같은 규칙으로 줄여 올린다(긴 변 1920px, 붙여넣은 큰 PNG 는 JPG)
      if (typeof window.compressImageFile === 'function') {
        try { file = await window.compressImageFile(file, { quality: 0.8, pngToJpeg: true }); } catch (_) { file = files[i]; }
      }
      var fd = new FormData();
      fd.append('file', file, file.name);
      fd.append('category', 'as');
      fd.append('as_log_id', receptionLogId);
      fd.append('sort_order', String(i));
      try {
        var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/attachments',
          { method: 'POST', credentials: 'same-origin', body: fd });
        var data = {};
        try { data = await res.json(); } catch (_) { data = {}; }
        if (!data || !data.success) failed += 1;
      } catch (e) {
        failed += 1;
      }
    }
    return failed;
  }

  async function pushChannel() {
    var c = card();
    var orderId = Number(c.getAttribute('data-order-id') || 0);
    return post('/api/channel/push-manual', { order_id: orderId, push_kind: 'as' });
  }

  async function start(form, btn) {
    var contentEl = form.querySelector('[data-dw-as-content]');
    var memoEl = form.querySelector('[data-dw-as-memo]');
    var channelEl = form.querySelector('[data-dw-as-channel]');
    var body = { memo: memoEl ? memoEl.value.trim() : '' };
    if (contentEl) {
      var content = contentEl.value.trim();
      if (!content) {
        setStatus('AS 내용을 적어 주세요.', false);
        contentEl.focus();
        return;
      }
      body.as_register = { content: content };
    }
    btn.disabled = true;
    setStatus('저장하고 있어요…', true);
    var r = await post(base() + '/drawing/as/start', body);
    if (!r.ok) {
      btn.disabled = false;
      setStatus(r.message, false);
      return;
    }
    var photosEl = form.querySelector('[data-dw-as-photos]');
    var photos = photosEl && photosEl.files ? Array.prototype.slice.call(photosEl.files) : [];
    var photoNote = '';   // 사진 실패 안내는 뒤 안내에 덮이지 않게 끝에 붙인다(스테이징 실화면 11-12)
    if (r.data && r.data.registered_as && photos.length && r.data.reception_log_id) {
      setStatus('사진을 올리고 있어요…', true);
      var failed = await uploadPhotos(photos, r.data.reception_log_id);
      if (failed) photoNote = ' 사진 ' + failed + '장을 못 올렸어요. 주문 화면 AS 칸에서 다시 올려 주세요.';
    }
    if (r.data && r.data.registered_as && channelEl && channelEl.checked) {
      var p = await pushChannel();
      if (!p.ok) {
        setStatus('AS 접수와 도면 시작은 됐어요. 채널톡 AS방 접수는 못 했어요: ' + p.message
          + ' 카드의 [채널톡 AS방에 접수 올리기]로 다시 보내 주세요.' + photoNote, false);
        reloadSoon(photoNote ? 6000 : 3500);
        return;
      }
      setStatus('AS 접수, AS 도면 시작, 채널톡 AS방 접수를 했어요.' + photoNote, !photoNote);
    } else {
      setStatus('AS 도면을 시작했어요. [AS 도면 그리기]로 마법사를 여세요.' + photoNote, !photoNote);
    }
    reloadSoon(photoNote ? 4500 : 1200);
  }

  var ACTIONS = {
    transfer: function (btn) {
      var n = btn.getAttribute('data-count') || '';
      if (!window.confirm('AS 도면 ' + n + '장을 영업 담당과 AS 담당에게 보내요.\n원래 최종 도면은 그대로예요.')) return null;
      return post(base() + '/drawing/as/transfer', {});
    },
    confirm: function () {
      if (!window.confirm('이 AS 도면을 확인했어요. 도면팀에 알려요.')) return null;
      return post(base() + '/drawing/as/confirm', {});
    },
    revision: function () {
      var el = card().querySelector('#dw-as-revision-reason');
      var reason = el ? el.value.trim() : '';
      if (!reason) {
        setStatus('무엇을 고쳐야 하는지 적어 주세요.', false);
        if (el) el.focus();
        return null;
      }
      return post(base() + '/drawing/as/request-revision', { reason: reason });
    },
    cancel: function () {
      if (!window.confirm('AS 도면을 그만둬요. 함께 만든 AS 접수는 남아요.')) return null;
      return post(base() + '/drawing/as/cancel', {});
    },
    channel: function () { return pushChannel(); },
    room: function () {
      if (!window.FomsAsRoomPush) return null;
      var c = card();
      return window.FomsAsRoomPush.send(c.getAttribute('data-order-id'), {
        toast: function (text, o) { setStatus(text, !(o && o.error)); },
      }).then(function (sent) { return sent ? { ok: true, data: {} } : { ok: false, message: '' }; });
    },
  };

  var DONE_TEXT = {
    confirm: '확인했어요.',
    revision: '고쳐 달라고 보냈어요.',
    cancel: 'AS 도면을 그만뒀어요.',
    channel: '채널톡 AS방에 접수를 올렸어요.',
    room: '도면방에 [AS] AS 도면을 보냈어요.',
  };

  async function act(name, btn) {
    if (name === 'revision-open') {
      var form = card().querySelector('[data-dw-as-revision-form]');
      if (form) {
        form.classList.remove('d-none');
        var ta = form.querySelector('textarea');
        if (ta) ta.focus();
      }
      return;
    }
    var run = ACTIONS[name];
    if (!run) return;
    var pending = run(btn);
    if (!pending) return;
    lock(true);
    var r = await pending;
    if (!r.ok) {
      lock(false);
      if (r.message) setStatus(r.message, false);
      return;
    }
    if (name === 'transfer') {
      setStatus('', true);
      showSent();
    } else {
      setStatus(DONE_TEXT[name] || '저장했어요.', true);
    }
    reloadSoon(name === 'transfer' ? 1500 : 900);
  }

  window.FomsDrawingAsCard = { card: card, base: base, lock: lock, setStatus: setStatus, reloadSoon: reloadSoon };

  document.addEventListener('click', function (ev) {
    var t = ev.target && ev.target.closest ? ev.target : null;
    if (!t) return;
    var opener = t.closest('[data-dw-as-start-open]');
    if (opener) {
      var form = card() && card().querySelector('[data-dw-as-start-form]');
      if (!form) return;
      ev.preventDefault();
      form.classList.remove('d-none');
      card().scrollIntoView({ block: 'nearest' });
      var first = form.querySelector('textarea, input');
      if (first) first.focus();
      return;
    }
    var closer = t.closest('[data-dw-as-start-close]');
    if (closer) {
      var f = closer.closest('[data-dw-as-start-form]');
      if (f) f.classList.add('d-none');
      return;
    }
    var media = t.closest('[data-dw-as-media]');
    if (media && media.closest('#dw-as-card')) {
      // AS 사진(설계서 §4.4 2판) — 실행판 이미지 보기를 그대로 쓴다(as_media 묶음 안의 차례).
      ev.preventDefault();
      if (typeof window.openDrawingGatewayImageViewer === 'function') {
        window.openDrawingGatewayImageViewer('as_media', Number(media.getAttribute('data-dw-as-media')) || 0);
      } else {
        window.open(media.getAttribute('data-view-url') || '', '_blank', 'noopener');
      }
      return;
    }
    var btn = t.closest('[data-dw-as-act]');
    if (!btn || !btn.closest('#dw-as-card')) return;
    ev.preventDefault();
    act(btn.getAttribute('data-dw-as-act'), btn);
  });

  document.addEventListener('submit', function (ev) {
    var form = ev.target && ev.target.closest ? ev.target.closest('[data-dw-as-start-form]') : null;
    if (!form) return;
    ev.preventDefault();
    var btn = form.querySelector('button[type="submit"]');
    if (btn && !btn.disabled) start(form, btn);
  });
})();
