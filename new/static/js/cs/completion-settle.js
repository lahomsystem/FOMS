/**
 * 완료 탭 — 비용 청구. 기존 #erp-settlement-modal 을 열고 POST /api/orders/<id>/settlement/issue 로 보낸다.
 * (옛 completion_scripts.html 안의 코드를 그대로 옮겼다. 모달 마크업은 completion_dashboard_body.html 에 있다.)
 */
(function () {
  'use strict';
  var ns = window.FomsCompletion = window.FomsCompletion || {};
  var DEPTS_WITH_MEMBERS = ['SALES', 'DRAWING', 'PRODUCTION', 'CONSTRUCTION'];

  function byId(id) { return document.getElementById(id); }

  function resetChargeToUser() {
    var chargeToSelect = byId('erp-settlement-charge-to-user');
    var chargeToWrapper = byId('erp-settlement-charge-to-wrapper');
    if (chargeToSelect) {
      chargeToSelect.innerHTML = '<option value="">부서만</option>';
      chargeToSelect.value = '';
    }
    if (chargeToWrapper) chargeToWrapper.classList.add('d-none');
  }

  async function loadTeamMembers(team) {
    var chargeToSelect = byId('erp-settlement-charge-to-user');
    if (!chargeToSelect) return;
    chargeToSelect.innerHTML = '<option value="">부서만</option>';
    try {
      var response = await fetch('/erp/api/users?team=' + encodeURIComponent(team), { credentials: 'same-origin' });
      var teamData = await response.json();
      if (!teamData.success || !Array.isArray(teamData.users)) return;
      teamData.users.forEach(function (user) {
        var option = document.createElement('option');
        option.value = String(user.id);
        option.textContent = user.name || ('#' + user.id);
        chargeToSelect.appendChild(option);
      });
    } catch (err) {
      console.error('settlement team members load error', err);
    }
  }

  function modalInstance(modalEl, create) {
    if (!window.bootstrap || !window.bootstrap.Modal) return null;
    if (!create) return window.bootstrap.Modal.getInstance(modalEl);
    return window.bootstrap.Modal.getOrCreateInstance
      ? window.bootstrap.Modal.getOrCreateInstance(modalEl)
      : new window.bootstrap.Modal(modalEl);
  }

  ns.openSettlement = function (orderId) {
    var modalEl = byId('erp-settlement-modal');
    var orderIdInput = byId('erp-settlement-order-id');
    if (!modalEl || !orderIdInput || !orderId) return;
    bindOnce(modalEl);
    orderIdInput.value = orderId;
    var depSelect = byId('erp-settlement-department');
    if (depSelect) depSelect.value = '';
    byId('erp-settlement-amount').value = '';
    byId('erp-settlement-reason').value = '';
    resetChargeToUser();
    var inst = modalInstance(modalEl, true);
    if (inst) inst.show();
  };

  function bindOnce(modalEl) {
    if (modalEl.dataset.cmpBound === '1') return;
    modalEl.dataset.cmpBound = '1';
    var depSelect = byId('erp-settlement-department');
    var submitBtn = byId('erp-settlement-submit');
    if (depSelect) {
      depSelect.addEventListener('change', function () {
        var department = (depSelect.value || '').trim();
        if (DEPTS_WITH_MEMBERS.indexOf(department) !== -1) {
          var wrapper = byId('erp-settlement-charge-to-wrapper');
          if (wrapper) wrapper.classList.remove('d-none');
          loadTeamMembers(department);
        } else {
          resetChargeToUser();
        }
      });
    }
    if (submitBtn) submitBtn.addEventListener('click', function () { submit(modalEl, submitBtn); });
  }

  async function submit(modalEl, submitBtn) {
    var orderIdInput = byId('erp-settlement-order-id');
    var depSelect = byId('erp-settlement-department');
    var chargeToSelect = byId('erp-settlement-charge-to-user');
    var orderId = orderIdInput.value;
    var department = depSelect ? depSelect.value : '';
    var amount = byId('erp-settlement-amount').value;
    var reason = byId('erp-settlement-reason').value.trim();
    if (!orderId || !department || !amount || !reason) {
      alert('귀속 부서, 금액, 사유를 모두 입력해주세요.');
      return;
    }
    var payload = { department: department, amount: -Math.abs(parseInt(amount, 10) || 0), reason: reason };
    var chargeVal = chargeToSelect ? chargeToSelect.value : '';
    if (chargeVal && /^\d+$/.test(chargeVal)) payload.charge_to_user_id = parseInt(chargeVal, 10);
    submitBtn.disabled = true;
    try {
      var response = await fetch('/api/orders/' + orderId + '/settlement/issue', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });
      var result = await response.json();
      if (!result.success) {
        alert(result.message || '등록에 실패했습니다.');
        return;
      }
      var inst = modalInstance(modalEl, false);
      if (inst) inst.hide();
      alert('비용 청구가 등록되었습니다.');
      orderIdInput.value = '';
    } catch (err) {
      console.error(err);
      alert('요청 중 오류가 발생했습니다.');
    } finally {
      submitBtn.disabled = false;
    }
  }
})();
