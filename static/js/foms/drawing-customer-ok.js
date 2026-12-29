/**
 * 도면 탭 '고객 OK · 확정' 시트(#dwCustomerOkModal) · [생산으로 넘기기](도면팀) 확인 창(#dwHandoverModal).
 * 설계서 docs/specs/2026-09-29-drawing-tab-send-to-customer_SPEC.md §3.5(나·다) · §3.6.
 *
 * - [생산으로 넘기기]는 확인 창을 연다(시안 Handover, 2026-12-15). 창이 없을 때만 window.confirm 으로 묻는다.
 *   최종 도면을 다 안 올려 409 FINAL_DRAWING_PENDING 이 오면 서버 글을 창 안에 그대로 보인다.
 * - 고객이 어떻게 확인했는지(경로)는 받지 않는다(2026-12-15 사장님 — 메모만 남긴다).
 *
 * - 확정(POST confirm-drawing-receipt)은 고객컨펌 완료까지만 한다. 생산 넘기기(POST quest/approve)는
 *   도면팀이 최종 도면을 올린 뒤 바의 [생산으로 넘기기]로 따로 한다(2026-12-15 사장님).
 * - 어느 경우든 도면 탭에 머문다(/erp/drawing-workbench/<id>?tab=timeline, C14).
 * - 승인 응답 판정: auto_transitioned·next_stage → 생산으로 · all_approved=false → 남은 팀 · 409 ALREADY_TRANSITIONED → 성공.
 * - 관리자 뚫기(FomsAdminOverride)는 붙이지 않는다 — 도면 탭의 확정·컨펌은 정식 경로만.
 * - 수정요청은 출처(고객·영업)를 나누지 않는다(하나의 '수정 요청'). window.fomsDrawingRevisionExtras() 는
 *   빈 객체만 돌려준다 — 인라인 submitRevision 의 typeof 가드가 부르는 자리를 남겨 둔 것.
 */
(function () {
  'use strict';
  if (window.__FOMS_DRAWING_CUSTOMER_OK_BOUND) return;
  window.__FOMS_DRAWING_CUSTOMER_OK_BOUND = true;

  var OK_ID = 'dwCustomerOkModal';
  var HANDOVER_ID = 'dwHandoverModal';
  var PENDING = 'FINAL_DRAWING_PENDING';
  var LEFT_AS_IS = 'LEFT_AS_IS';
  var busy = false;
  // 끝남 신호(drawing-customer-signal.js). 안 실렸으면(옛 화면이 캐시에 남은 경우) 아무도 받지 않은 것으로 본다.
  function signal() { return window.FOMSCustomerDialog || { finished: function () { return false; }, waiting: function () {} }; }

  function q(root, sel) { return root ? root.querySelector(sel) : null; }
  function attr(el, name) { return el ? String(el.getAttribute(name) || '') : ''; }
  function show(el, text) {
    if (!el) return;
    el.textContent = text || '';
    el.classList.toggle('d-none', !text);
  }
  function notify(message) {
    if (typeof window.fomsShowToast === 'function') window.fomsShowToast(message);
    else window.alert(message);
  }
  function stayUrl(orderId) {
    return '/erp/drawing-workbench/' + encodeURIComponent(orderId) + '?tab=timeline';
  }
  function randomKey() {
    try {
      if (window.crypto && typeof window.crypto.randomUUID === 'function') return window.crypto.randomUUID();
    } catch (_) { /* 난수 생성 실패는 아래 대체 값으로 */ }
    return 'dwok-' + Date.now() + '-' + Math.random().toString(36).slice(2, 12);
  }

  /** POST JSON — 예외(연결 끊김)는 {thrown: true}. */
  async function postJson(url, body) {
    try {
      var res = await fetch(url, {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
        body: JSON.stringify(body || {}),
      });
      var data = null;
      try { data = await res.json(); } catch (_) { data = null; }
      return { status: res.status, data: data || {}, thrown: false };
    } catch (_) {
      return { status: 0, data: {}, thrown: true };
    }
  }

  /**
   * 고객컨펌 단계 승인 = 생산으로 넘기기 — 바의 [생산으로 넘기기](도면팀)가 쓴다.
   * @returns {Promise<{ok: boolean, text: string, code: string}>}
   */
  async function approve(orderId) {
    var res = await postJson('/api/orders/' + encodeURIComponent(orderId) + '/quest/approve',
      { idempotency_key: randomKey() });
    var d = res.data;
    if (res.status === 409 && d.code === 'ALREADY_TRANSITIONED') {
      return { ok: true, text: '이미 생산으로 넘어갔어요' };
    }
    if (!res.thrown && d.success && (d.auto_transitioned || d.next_stage)) {
      // 협력사 주문이면 발주방에 보낸 결과가 함께 온다.
      return { ok: true, text: '생산으로 넘겼어요' + (d.push_note ? '. ' + d.push_note : '') };
    }
    if (!res.thrown && d.success && d.all_approved === false) {
      var teams = Array.isArray(d.missing_teams) ? d.missing_teams.join(', ') : '';
      return { ok: true, text: '승인 기록됨 · 남은 팀: ' + (teams || '-') };
    }
    if (!res.thrown && d.success) return { ok: true, text: '고객 컨펌을 승인했어요' };
    if (d.left_as_is) return { ok: false, code: LEFT_AS_IS, text: '' };  // 보류 창을 그냥 닫았다
    return { ok: false, code: String(d.code || ''),
      text: d.message || d.error || (res.thrown ? '네트워크 오류' : ('HTTP ' + res.status)) };
  }

  // ---- 고객 OK 시트 --------------------------------------------------------
  function okMode(root, opener) {
    var mode = attr(opener, 'data-customer-ok-mode') || attr(root, 'data-mode');
    return mode === 'no_customer' ? 'no_customer' : 'customer';
  }

  function resetOk(root, opener) {
    busy = false;
    var mode = okMode(root, opener);
    root.setAttribute('data-mode', mode);
    var title = q(root, '[data-ok-title]');
    if (title) title.textContent = '고객컨펌 완료';
    var note = q(root, '#dw-ok-note');
    if (note) note.value = '';
    var btn = q(root, '[data-ok-submit]');
    if (btn) btn.disabled = false;
    show(q(root, '[data-ok-error]'), '');
    if (window.fomsDrawingOkScope) window.fomsDrawingOkScope.reset(root);
  }

  async function submitOk(root) {
    if (busy) return;
    var orderId = attr(root, 'data-order-id');
    var btn = q(root, '[data-ok-submit]');
    var errEl = q(root, '[data-ok-error]');
    var mode = attr(root, 'data-mode');
    var scope = window.fomsDrawingOkScope ? window.fomsDrawingOkScope.collect(root) : null;
    if (scope && scope.error) { show(errEl, scope.error); return; }
    busy = true;
    if (btn) btn.disabled = true;
    show(errEl, '');
    var body = {
      customer_ok: mode === 'customer',
      customer_ok_note: String((q(root, '#dw-ok-note') || {}).value || '').trim().slice(0, 200) || null,
    };
    if (scope && scope.body) Object.assign(body, scope.body);
    signal().waiting(root, true);
    var res = await postJson('/api/orders/' + encodeURIComponent(orderId) + '/confirm-drawing-receipt', body);
    signal().waiting(root, false);
    if (res.thrown || !res.data.success) {
      // ① 실패 — 아무것도 안 바뀌었다. 사유만 보인다.
      show(errEl, res.data.left_as_is ? '' : '확정하지 못했어요 — ' + (res.data.message || res.data.error || (res.thrown ? '네트워크 오류' : ('HTTP ' + res.status))));
      // 그새 다른 주문의 창으로 갈아 끼웠으면 새 창의 잠금은 풀지 않는다.
      if (document.getElementById(OK_ID) === root) busy = false;
      if (btn) btn.disabled = false;
      return;
    }
    var doneText = '고객컨펌을 마쳤어요. 도면팀이 최종 도면을 올리고 생산으로 넘겨요.';
    if (signal().finished(root, { orderId: orderId, dialog: 'ok', message: doneText })) return;
    notify(doneText);
    window.location.href = stayUrl(orderId);
  }

  /** 실패 글 — 최종 도면이 덜 올라왔으면 서버 글 그대로(남은 장 수가 들어 있다). */
  function failText(result) {
    return result.code === PENDING || result.code === LEFT_AS_IS ? result.text : '생산으로 넘기지 못했어요 — ' + result.text;
  }

  // ---- 생산으로 넘기기 확인 창 ------------------------------------------------
  function openHandover(root) {
    var Modal = window.bootstrap && window.bootstrap.Modal;
    if (!root || !Modal || typeof Modal.getOrCreateInstance !== 'function') return false;
    busy = false;
    var btn = q(root, '[data-handover-submit]');
    if (btn) btn.disabled = false;
    show(q(root, '[data-handover-error]'), '');
    Modal.getOrCreateInstance(root).show();
    return true;
  }

  async function submitHandover(root) {
    if (busy || !root) return;
    var orderId = attr(root, 'data-order-id');
    var btn = q(root, '[data-handover-submit]');
    var errEl = q(root, '[data-handover-error]');
    busy = true;
    if (btn) btn.disabled = true;
    show(errEl, '');
    var result = await approve(orderId);
    if (!result.ok) {
      show(errEl, failText(result));
      busy = false;
      if (btn) btn.disabled = false;
      return;
    }
    notify(result.text);
    window.location.href = stayUrl(orderId);
  }

  async function approveFromBar(btn) {
    if (btn.disabled) return;
    if (openHandover(document.getElementById(HANDOVER_ID))) return;
    if (!window.confirm('최종 도면을 다 올렸나요? 생산으로 넘기면 영업 담당에게 알림이 가요.')) return;
    var orderId = attr(btn, 'data-order-id');
    btn.disabled = true;
    var result = await approve(orderId);
    if (!result.ok) {
      if (result.code !== LEFT_AS_IS) window.alert(failText(result));
      btn.disabled = false;
      return;
    }
    notify(result.text);
    window.location.href = stayUrl(orderId);
  }

  /** 인라인 submitRevision 이 본문에 더하는 값. 수정요청은 출처 구분 없이 하나라 늘 빈 객체다(typeof 가드 호환용). */
  window.fomsDrawingRevisionExtras = function () { return {}; };

  document.addEventListener('show.bs.modal', function (e) {
    var root = e.target;
    if (!root) return;
    if (root.id === OK_ID) resetOk(root, e.relatedTarget);
  });
  document.addEventListener('click', function (e) {
    var t = e.target && e.target.closest ? e.target : null;
    if (!t) return;
    var okBtn = t.closest('[data-ok-submit]');
    if (okBtn) { e.preventDefault(); submitOk(document.getElementById(OK_ID)); return; }
    var goBtn = t.closest('[data-handover-submit]');
    if (goBtn) { e.preventDefault(); submitHandover(document.getElementById(HANDOVER_ID)); return; }
    var approveBtn = t.closest('[data-customer-approve]');
    if (approveBtn) { e.preventDefault(); approveFromBar(approveBtn); }
  });
})();
