/**
 * 폰 AS 방문 현장 상세 — '추가AS 필요'(사장님 2026-12-22). 몸통은 mobile_as_done.html, 사진 칸 · 글 칸은 foms-as-done.js 가 맡는다.
 * 순서: ① 이번 AS 처리 완료(installer-done) ② 처리한 사진 ③ 남은 곳 사진 ④ 다시 AS 접수(as/register).
 * 중간에 끊기면 끝난 단계를 기억해 두고, 다시 누르면 남은 단계만 한다(두 번 완료 · 두 번 올리기 없음).
 */
(function () {
  'use strict';
  if (window.__FOMS_AS_LEFT_BOUND) return;
  window.__FOMS_AS_LEFT_BOUND = true;
  var HINT_NEED = '처리 내용과 다시 접수할 AS 내용을 적어 주세요.';
  var HINT_OK = '이번 AS는 완료로 남고, 남은 AS는 새로 접수됩니다.';

  function partsOf(el) {
    var root = el && el.closest ? el.closest('[data-fld-detail]') : null;
    var left = root && root.querySelector('[data-asdone-form="left"]');
    if (!left || !window.fomsAsDone) return null;
    return {
      root: root,
      left: left,
      made: root.querySelector('[data-asdone-form="new"]'),
      done: root.querySelector('[data-asdone-act="submit"]'),
      again: root.querySelector('[data-asleft-submit]'),
      orderId: root.querySelector('[data-asdone]').getAttribute('data-order-id')
    };
  }

  function textOf(form) { return form.querySelector('[data-asdone-text]').value.trim(); }

  function refresh(p) {
    var st = window.fomsAsDone.stateOf(p.left);
    var ready = !!(textOf(p.made) && textOf(p.left));
    var hint = p.left.querySelector('[data-asleft-hint]');
    hint.textContent = ready ? HINT_OK : HINT_NEED;
    hint.classList.toggle('fld-asdone__hint--ok', ready);
    p.again.disabled = !ready || st.busy;
  }

  function pick(p, isLeft) {
    p.left.hidden = !isLeft;
    p.again.hidden = !isLeft;
    p.done.hidden = isLeft;
    p.made.querySelector('[data-asdone-phototitle]').textContent = isLeft ? '조치 뒤 사진' : '완결 사진';
    p.made.setAttribute('data-asdone-hint-ready', isLeft ? '처리 내용을 적었습니다.' : '완료할 준비가 끝났습니다.');
    window.fomsAsDone.refresh(p.made);
    refresh(p);
  }

  /** 보내는 동안에는 글 · 사진 · 고르기를 못 바꾸게 잠근다. 이번 AS 가 완료된 뒤에는 처리 내용과 고르기를 계속 잠가 둔다. */
  function lock(p, busy, finished) {
    window.fomsAsDone.stateOf(p.left).busy = busy;
    p.root.querySelectorAll('[data-asleft-pick]').forEach(function (el) { el.disabled = busy || finished; });
    p.made.querySelector('[data-asdone-text]').readOnly = busy || finished;
    p.left.querySelector('[data-asdone-text]').readOnly = busy;
    [p.made, p.left].forEach(function (form) {
      form.querySelectorAll('[data-asdone-file], .fld-asdone__x').forEach(function (el) { el.disabled = busy; });
    });
    refresh(p);
  }

  /** 아직 안 올라간 사진만 올린다. 올라간 사진은 지우기(×)를 뗀다. 못 올린 장수를 돌려준다. */
  async function upload(form, orderId, logId) {
    var all = window.fomsAsDone.stateOf(form).files;
    var todo = all.filter(function (it) { return !it.savedId; });
    if (!todo.length) return 0;
    if (typeof window.fomsUploadOrderAttachmentsBatch !== 'function') return todo.length;
    try {
      var res = await window.fomsUploadOrderAttachmentsBatch({
        orderId: orderId,
        files: todo.map(function (it) { return it.file; }),
        folder: 'orders/' + orderId + '/attachments',
        category: 'as',
        asLogId: logId || null,
        sortOrders: logId ? todo.map(function (it) { return all.indexOf(it); }) : null,
        useDirectUpload: true
      });
      todo.forEach(function (it, i) {
        var one = res && res.results && res.results[i];
        if (!one || !one.success || !one.attachment) return;
        it.savedId = one.attachment.id;
        var x = form.querySelector('[data-asdone-new="' + it.id + '"] .fld-asdone__x');
        if (x) x.remove();
      });
    } catch (err) { /* 못 올린 장수는 아래에서 센다 */ }
    return todo.filter(function (it) { return !it.savedId; }).length;
  }

  function goBack(p, res) {
    var push = res.channel_push;
    if (push && !push.sent) window.alert(push.message);
    if (typeof window.fomsFlashToast === 'function') window.fomsFlashToast('처리한 내용을 올리고 다시 AS 접수했습니다.');
    window.location.assign(p.again.getAttribute('data-back'));
  }

  async function send(p) {
    var core = window.fomsAsDone;
    var st = core.stateOf(p.left);
    var note = textOf(p.made);
    var rest = textOf(p.left);
    if (!note || !rest || st.busy) return;
    var base = '/api/orders/' + encodeURIComponent(p.orderId) + '/as/';
    var stamp = p.orderId + '-' + Date.now();
    core.showMsg(p.root, '');
    lock(p, true, !!st.logId);
    function stop(text) { lock(p, false, !!st.logId); core.showMsg(p.root, text); }

    if (!st.logId) {
      if (st.doneNote !== note) { st.doneKey = 'asleft-done-' + stamp; st.doneNote = note; }
      var fin = await core.api('POST', base + 'installer-done', { note: note, idempotency_key: st.doneKey });
      if (!fin.success) { stop(core.errText(fin)); return; }
      st.logId = fin.data && fin.data.log_id;
    }
    var failed = await upload(p.made, p.orderId, st.logId);
    failed += await upload(p.left, p.orderId, '');
    if (failed) {
      stop('처리한 내용은 저장했습니다. 사진 ' + failed + '장을 올리지 못해 다시 접수는 아직입니다. 아래 단추를 한 번 더 눌러 주세요.');
      return;
    }
    if (st.restNote !== rest) { st.restKey = 'asleft-reg-' + stamp; st.restNote = rest; }
    var res = await core.api('POST', base + 'register', {
      as_content: rest,
      source_screen: 'erp_construction_dashboard',
      idempotency_key: st.restKey,
      reception_attachment_ids: core.stateOf(p.left).files.map(function (it) { return it.savedId; })
    });
    if (!res.success) {
      stop('처리한 내용은 올렸지만 다시 접수하지 못했습니다. 아래 단추를 한 번 더 눌러 주세요. (' + core.errText(res) + ')');
      return;
    }
    goBack(p, res);
  }

  document.addEventListener('change', function (ev) {
    if (!ev.target.matches || !ev.target.matches('[data-asleft-pick]')) return;
    var p = partsOf(ev.target);
    if (p) pick(p, ev.target.value === 'left' && ev.target.checked);
  });

  document.addEventListener('input', function (ev) {
    if (!ev.target.matches || !ev.target.matches('[data-asdone-text]')) return;
    var p = partsOf(ev.target);
    if (p && !p.left.hidden) refresh(p);
  });

  document.addEventListener('click', function (ev) {
    var btn = ev.target.closest ? ev.target.closest('[data-asleft-submit]') : null;
    var p = btn && partsOf(btn);
    if (p) send(p);
  });
})();
