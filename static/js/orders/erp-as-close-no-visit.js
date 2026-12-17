/**
 * AS [방문 없이 종료] 단추 배선 (시안 C:/tmp/asmock/as-close-no-visit-mockup.html, 사장님 승인 2026-12-17).
 *
 * 단추 = [data-erp-as-close-no-visit][data-order-id][data-visit-date] — 주문 화면 [AS 접수 수정] 창(asReceiveModal) 아래 줄
 * 왼쪽(접수 취소 단추 바로 오른쪽, PC · 휴대폰)과 AS 대시보드 표 완료일 칸 아래. 서버가 열린 AS + 권한일 때만 그린다
 * (Jinja 필터 as_close_no_visit_allowed). data-visit-date = 적어 둔 방문일(YYYY-MM-DD, 없으면 빈 값) — 안내 글에만 쓴다.
 *
 * 흐름: 누름 → (창 안이면 창을 닫고) 사유 묻기 → POST /api/orders/<id>/as/close-no-visit {reason} → 그 AS 를 방문 없이
 * 완료로 닫고 화면을 다시 읽는다. 403 · 409 는 서버가 준 글을 그대로 보인다.
 * - 창을 먼저 닫는 까닭: 열린 Bootstrap 창은 포커스를 창 안에 가둬(focus trap) 창 밖 사유 칸에 글을 쓸 수 없다.
 * - 접수 초안(as-receive-draft.js)을 지우는 까닭: 남기면 다음 접수 · 수정 창에 닫힌 AS 의 옛 글 · 사진이 되살아난다.
 * 사유 창은 공용 사유 시트(window.FomsReasonSheet) — 주문 화면 · AS 화면 둘 다 싣는다.
 * 시트가 아직 안 실린 순간에만 window.prompt 로 묻는다.
 *
 * 문서 위임 + 싱글턴 가드라 셸 조각이 다시 실려도 리스너가 쌓이지 않는다.
 */
(function () {
  'use strict';

  if (window.__FOMS_AS_CLOSE_NO_VISIT_BOUND) {
    return;
  }
  window.__FOMS_AS_CLOSE_NO_VISIT_BOUND = true;

  var BTN_SEL = '[data-erp-as-close-no-visit]';
  var REASON_MAX = 500;
  var DRAFT_CLEAR_WAIT_MS = 1500;
  var FAIL_TEXT = 'AS 를 방문 없이 종료하지 못했습니다.';

  function orderIdOf(btn) {
    var host = btn.hasAttribute('data-order-id') ? btn : btn.closest('[data-order-id]');   // AS 목록 줄은 tr 이 번호를 든다
    var id = parseInt((host && host.getAttribute('data-order-id')) || '', 10);
    return id > 0 ? id : 0;
  }

  /** 방문일(YYYY-MM-DD)을 M/D 로. 날짜 꼴이 아니면 빈 글. */
  function visitLabel(btn) {
    var m = /^\d{4}-(\d{1,2})-(\d{1,2})/.exec(btn.getAttribute('data-visit-date') || '');
    return m ? parseInt(m[1], 10) + '/' + parseInt(m[2], 10) : '';
  }

  /** 사유 창 위 안내 글. **굵게** · 줄바꿈은 공용 사유 시트가 풀어 그린다. */
  function noticeText(visit) {
    var first = '방문하지 않고 이 AS 를 **완료**로 닫습니다.';
    var money = '**시공비 목록에는 들어가지 않습니다.**';
    if (!visit) {
      return first + '\n' + money;
    }
    return first + '\n적어 둔 방문일(' + visit + ')은 기록으로만 남고, ' + money;
  }

  /**
   * 단추가 열린 Bootstrap 창 안에 있으면 그 창을 닫은 뒤 then 을 부른다(창 밖이면 바로).
   * @param {HTMLElement} btn
   * @param {function(): void} then
   */
  function closeHostModal(btn, then) {
    var modalEl = btn.closest ? btn.closest('.modal') : null;
    var api = window.bootstrap && window.bootstrap.Modal;
    var inst = modalEl && api && typeof api.getInstance === 'function' ? api.getInstance(modalEl) : null;
    if (!modalEl || !inst || !modalEl.classList.contains('show')) {
      then();
      return;
    }
    modalEl.addEventListener('hidden.bs.modal', function () { then(); }, { once: true });
    inst.hide();
  }

  /**
   * 사유를 묻는다. 적으면 onReason(사유), 그만두면 아무것도 부르지 않는다.
   * @param {string} visit 적어 둔 방문일(M/D, 없으면 빈 글)
   * @param {function(string): void} onReason
   */
  function askReason(visit, onReason) {
    var notice = noticeText(visit);
    var sheet = window.FomsReasonSheet;
    if (sheet && typeof sheet.open === 'function' && document.querySelector('[data-foms-reason-sheet]')) {
      sheet.open({
        title: '방문 없이 종료',
        actionLabel: '방문 없이 종료',
        notice: notice,
        reasons: null,
        detailLabel: '종료 사유',
        detailPlaceholder: '예) 고객이 직접 고쳤습니다 · 전화로 안내하고 끝났습니다',
        requireDetail: true,
        onSubmit: function (_code, detail) {
          onReason(String(detail || '').trim());
        }
      });
      return;
    }
    var typed = window.prompt(notice.replace(/\*\*/g, '') + '\n\n종료 사유를 적어 주세요.', '');
    if (typed === null) {
      return;
    }
    var reason = String(typed).trim();
    if (!reason) {
      window.alert('종료 사유를 적어 주세요.');
      return;
    }
    onReason(reason);
  }

  /**
   * 그 주문의 AS 접수 초안(모든 창 모드)을 지운다. 초안 저장소가 없는 화면이면 아무것도 안 한다.
   * @param {number} orderId
   * @returns {Promise<void>}
   */
  function clearReceiveDraft(orderId) {
    window.__erpAsReceiveDraftKey = '';
    var store = window.fomsAsReceiveDraft;
    if (!store || typeof store.clear !== 'function') {
      return Promise.resolve();
    }
    var done;
    try {
      done = Promise.resolve(store.clear(orderId)).catch(function () { return null; });
    } catch (_) {
      return Promise.resolve();
    }
    var timeout = new Promise(function (resolve) { setTimeout(resolve, DRAFT_CLEAR_WAIT_MS); });
    return Promise.race([done, timeout]).then(function () { return undefined; });
  }

  /**
   * 종료 요청을 보낸다. 성공하면 초안을 지우고 화면을 다시 읽고, 실패하면 서버 글을 그대로 보인다.
   * @param {HTMLElement} btn
   * @param {number} orderId
   * @param {string} reason
   */
  async function sendClose(btn, orderId, reason) {
    if (btn.getAttribute('data-busy') === '1') {
      return;
    }
    if (reason.length > REASON_MAX) {
      window.alert('종료 사유는 ' + REASON_MAX + '자까지 적을 수 있어요.');
      return;
    }
    btn.setAttribute('data-busy', '1');
    btn.disabled = true;
    try {
      var res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/as/close-no-visit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
        credentials: 'same-origin',
        body: JSON.stringify({ reason: reason })
      });
      var data = null;
      try {
        data = await res.json();
      } catch (_) {
        data = null;
      }
      if (!data || !data.success) {
        throw new Error((data && (data.error || data.message)) || FAIL_TEXT);
      }
      await clearReceiveDraft(orderId);
      window.location.reload();
    } catch (err) {
      window.alert(String((err && err.message) || err || FAIL_TEXT));
      btn.removeAttribute('data-busy');
      btn.disabled = false;
    }
  }

  document.addEventListener('click', function (event) {
    var target = event.target;
    var btn = target && target.closest ? target.closest(BTN_SEL) : null;
    if (!btn) {
      return;
    }
    event.preventDefault();
    var orderId = orderIdOf(btn);
    if (!orderId) {
      return;
    }
    var visit = visitLabel(btn);
    closeHostModal(btn, function () {
      askReason(visit, function (reason) {
        sendClose(btn, orderId, reason);
      });
    });
  });
})();
