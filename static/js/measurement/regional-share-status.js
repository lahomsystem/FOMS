/**
 * 지방 주문 대시보드 — 도면·계약서 보냄 확인 창.
 * 단추(.js-regional-share-open)의 data-* 를 읽어 페이지 안 창을 띄우고,
 * [보내기] → POST /api/regional-share/<id>/send, [보내지 않음] → .../dismiss.
 * 보낼지 말지는 서버가 정한다. 이 파일은 화면만 배선한다.
 * defer + 재로드 idempotent (window.__FOMS_REGIONAL_SHARE_BOUND).
 */
(function () {
  'use strict';

  var current = null;
  var busy = false;

  function el(id) { return document.getElementById(id); }

  function showError(text) {
    var box = el('erpRshareError');
    if (!box) return;
    box.textContent = text || '';
    box.hidden = !text;
  }

  function closeModal() {
    var modal = el('erpRshareModal');
    if (modal) modal.hidden = true;
    current = null;
    busy = false;
  }

  function openModal(btn) {
    var modal = el('erpRshareModal');
    if (!modal) return;
    var retry = btn.getAttribute('data-mode') === 'retry';
    var reason = btn.getAttribute('data-reason-label') || '';
    var tail = btn.getAttribute('data-phone-tail') || '';
    var haud = btn.getAttribute('data-haud') === '1';
    var first = btn.getAttribute('data-first-sent') || '';
    var round = parseInt(btn.getAttribute('data-round') || '0', 10);
    var manual = reason.indexOf('직접') === 0;

    current = { orderId: btn.getAttribute('data-order-id'), btn: btn, retry: retry };
    el('erpRshareTitle').textContent = retry
      ? '도면과 계약서를 다시 보낼까요?'
      : (manual ? '직접 올린 도면을 보낼까요?'
        : (first ? '고객에게 고친 도면을 다시 보낼까요?' : '고객에게 도면을 보낼까요?'));
    el('erpRshareCustomer').textContent = btn.getAttribute('data-customer') || '';
    el('erpRshareOrderNo').textContent = current.orderId;
    el('erpRshareHaud').hidden = !haud;
    el('erpRshareFirstRow').hidden = !first;
    el('erpRshareFirst').textContent = first;
    el('erpRshareRoundRow').hidden = !(round > 1);
    el('erpRshareRound').textContent = round > 1 ? ((round - 1) + '번째 수정') : '';
    var note = '보내면 고객 휴대폰' + (tail ? '(끝 ' + tail + ')' : '') +
      '으로 도면+계약서 알림톡이 갑니다.' +
      (haud ? ' 상담은 하우드 채널톡에 열립니다.' : '');
    if (retry && reason) note = '지난번에 못 보낸 이유: ' + reason + '. ' + note;
    el('erpRshareNote').textContent = note;
    el('erpRshareNo').hidden = retry;
    showError('');
    modal.hidden = false;
  }

  async function post(action) {
    if (!current || busy) return;
    busy = true;
    var yes = el('erpRshareYes');
    var no = el('erpRshareNo');
    yes.disabled = true;
    no.disabled = true;
    showError('');
    try {
      var res = await fetch('/api/regional-share/' + encodeURIComponent(current.orderId) + '/' + action, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({})
      });
      var data;
      try {
        data = await res.json();
      } catch (parseError) {
        throw new Error(
          res.redirected || res.status === 401 || res.status === 403
            ? '로그인이 만료되었거나 권한이 없습니다. 새로고침 후 다시 해 주세요.'
            : '서버 응답을 읽을 수 없습니다 (HTTP ' + res.status + ')'
        );
      }
      if (!data || !data.success) {
        throw new Error((data && (data.error || data.message)) || '처리하지 못했습니다.');
      }
      window.location.reload();
    } catch (error) {
      busy = false;
      yes.disabled = false;
      no.disabled = false;
      showError(String((error && error.message) || error || '처리 중 오류가 났습니다.'));
    }
  }

  if (!window.__FOMS_REGIONAL_SHARE_BOUND) {
    window.__FOMS_REGIONAL_SHARE_BOUND = true;
    document.addEventListener('click', function (event) {
      var target = event.target;
      if (!target || !target.closest) return;
      var open = target.closest('.js-regional-share-open');
      if (open) {
        event.preventDefault();
        openModal(open);
        return;
      }
      if (target.closest('#erpRshareYes')) { post('send'); return; }
      if (target.closest('#erpRshareNo')) { post('dismiss'); return; }
      if (target.id === 'erpRshareModal' && !busy) closeModal();
    });
    document.addEventListener('keydown', function (event) {
      if (event.key === 'Escape' && current && !busy) closeModal();
    });
  }
})();
