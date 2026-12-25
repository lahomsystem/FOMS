/** 실측을 끝내고 도면으로 넘긴다. */
import { erpAppendFocusOrderParam, erpSaveStructured } from '../shared/save';

/** 제품명은 있는데 가로 치수 칸이 다 빈 제품 이름들(지금 화면 기준). */
function productsWithoutWidth() {
  const names = [];
  document.querySelectorAll('#erp-items .erp-item-row').forEach(function (row) {
    const nameInput = row.querySelector('[data-erp="product_name"]');
    const name = String((nameInput && nameInput.value) || '').trim();
    if (!name) return;
    const hasWidth = Array.prototype.some.call(row.querySelectorAll('[data-erp="spec_width"]'), function (input) {
      return String(input.value || '').trim() !== '';
    });
    if (!hasWidth) names.push(name);
  });
  return names;
}

async function approveToDrawing(orderId) {
  const res = await fetch('/api/orders/' + orderId + '/quest/approve', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({}),
  });
  let data;
  try {
    data = await res.json();
  } catch (e) {
    throw new Error(res.redirected || res.status === 401 || res.status === 403
      ? '로그인이 만료되었습니다. 새로고침 후 다시 시도하세요.'
      : '서버 응답을 읽을 수 없습니다 (HTTP ' + res.status + ')');
  }
  if (!data.success) {
    const detail = data.code ? ' (' + data.code + ')' : '';
    throw new Error((data.message || data.error || '도면 단계로 넘기지 못했습니다') + detail);
  }
  if (!data.auto_transitioned) throw new Error('승인은 기록됐지만 단계가 넘어가지 않았습니다. 관리자에게 확인하세요.');
}

function goDashboard(orderId) {
  let url = '/erp/dashboard';
  if (typeof window.erpAppendFocusOrderParam === 'function') url = window.erpAppendFocusOrderParam(url, orderId);
  else if (typeof erpAppendFocusOrderParam === 'function') url = erpAppendFocusOrderParam(url, orderId);
  window.location.href = url;
}

async function run(btn) {
  const orderId = btn.getAttribute('data-order-id');
  if (!orderId || btn.disabled) return;
  const missing = productsWithoutWidth();
  const text = (btn.getAttribute('data-confirm') || '실측을 완료하고 도면 단계로 넘길까요?')
    + '\n\n저장하고 도면 단계로 넘긴 뒤 영발방에 보냅니다.'
    + (missing.length ? '\n\n가로 치수가 빈 제품: ' + missing.join(', ') : '');
  if (!window.confirm(text)) return;

  // 영발을 보낸 적 있으면 바뀐 내용을 먼저 묻는다 — 취소하면 아무것도 하지 않는다(저장 · 넘기기 전에).
  let changeNote = null;
  if (typeof window.erpHasPriorChannelPush === 'function' && window.erpHasPriorChannelPush('measurement')
      && typeof window.erpPromptChannelPushResendNote === 'function') {
    changeNote = await window.erpPromptChannelPushResendNote('measurement');
    if (!changeNote) return;
  }

  btn.disabled = true;
  const saved = await erpSaveStructured({ redirect: false });
  if (!saved || saved.success !== true) {
    btn.disabled = false;
    return;
  }
  try {
    await approveToDrawing(orderId);
  } catch (err) {
    btn.disabled = false;
    window.alert('저장은 됐지만 도면 단계로 넘기지 못했습니다.\n' + String((err && err.message) || err));
    return;
  }
  let pushed = false;
  if (typeof window.erpRunChannelPush === 'function') {
    // 세 번째 인자가 있으면 저장을 다시 하지 않는다(방금 저장했다). changeNote 가 있으면 재전송.
    pushed = await window.erpRunChannelPush(btn, 'measurement', { resendRecoveryUsed: false, changeNote: changeNote });
  }
  if (!pushed) window.alert('도면 단계로 넘겼습니다. 영발방 전송은 되지 않았으니 PUSH 에서 영발로 다시 보내 주세요.');
  goDashboard(orderId);
}

/* 단추 묶음 접기(2026-11-02 결정 D1) — 실측 끝 단추가 있을 때만 서버가 손잡이를 그린다(erp_order_tab_mobile.html).
   기본은 접힘, 기억하지 않는다(열 때마다 접힌 채 시작). 손잡이가 aria-expanded 와 몸통 hidden 을 같이 바꾼다. */
function setFold(toggle, open) {
  const body = document.getElementById(toggle.getAttribute('aria-controls'));
  toggle.setAttribute('aria-expanded', open ? 'true' : 'false');
  if (body) body.hidden = !open;
}

/** 손잡이 오른쪽 "발송 N" — 발송 기록 모듈이 다시 그릴 때마다 같은 규칙(erpSendTraceModel)으로 센다. 새 API 없음. */
function updateFoldCount() {
  const count = document.querySelector('[data-erp-action-fold-count]');
  if (!count) return;
  let n = 0;
  if (typeof window.erpSendTraceModel === 'function') {
    try {
      const model = window.erpSendTraceModel(window.__erpLastStructuredData, Date.now());
      n = (model && model.chips) ? model.chips.length : 0;
    } catch (e) {
      n = 0;
    }
  }
  count.textContent = n ? '발송 ' + n : '';
  count.hidden = !n;
}

function bindFoldCount() {
  const slot = document.querySelector('[data-erp-action-fold-body] [data-erp-send-trace="fold"]');
  if (!slot) return;
  updateFoldCount();
  if (typeof MutationObserver === 'function') new MutationObserver(updateFoldCount).observe(slot, { childList: true });
}

export function startMeasureDone(): void {
  if (!window.__FOMS_ERP_MEASURE_DONE_BOUND) {
    window.__FOMS_ERP_MEASURE_DONE_BOUND = true;
    document.addEventListener('click', function (event) {
      var target = event.target && event.target.closest ? event.target : null;
      if (!target) return;
      var toggle = target.closest('[data-erp-action-fold-toggle]');
      if (toggle) {
        event.preventDefault();
        setFold(toggle, toggle.getAttribute('aria-expanded') !== 'true');
        return;
      }
      var btn = target.closest('[data-erp-measure-done]');
      if (!btn) return;
      event.preventDefault();
      run(btn);
    });
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', bindFoldCount);
    else bindFoldCount();
  }
}
