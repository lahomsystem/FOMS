/** 무엇을 보낼지 고르는 창. 고르면 창이 닫힌 뒤 그 단추를 다시 눌러, 그 단추를 맡은 스크립트가 받게 한다. */
import { openSendModal } from './send';

declare global {
  interface Window { __ERP_ALIMTALK_PICKER_BOUND?: boolean }
}

/** 고른 단추. 창 둘이 겹치면 뒤에 깔린 어두운 막이 남으므로, 고르는 창이 다 닫힌 뒤에 누른다. */
let pendingChoice: HTMLElement | null = null;

/** 고르는 창의 단추를 한 번만 묶는다. */
export function mountPicker(): void {
  if (window.__ERP_ALIMTALK_PICKER_BOUND) return;
  const modalEl = document.getElementById('erpAlimtalkPickerModal');
  if (!modalEl) return;
  window.__ERP_ALIMTALK_PICKER_BOUND = true; // noqa: FOMS1 — 옛 스크립트와 함께 보는 표시라 두 번 묶이지 않는다

  modalEl.querySelectorAll<HTMLElement>('.erp-channel-push-picker-options .foms-btn').forEach(function (btn) {
    btn.addEventListener('click', function (ev) {
      if (btn.dataset.erpAlimtalkReplay === '1') {
        delete btn.dataset.erpAlimtalkReplay;
        return;
      }
      ev.preventDefault();
      ev.stopPropagation();
      const bsModal = window.bootstrap && window.bootstrap.Modal
        ? window.bootstrap.Modal.getInstance(modalEl)
        : null;
      if (!bsModal) {
        replayChoice(btn);
        return;
      }
      pendingChoice = btn;
      bsModal.hide();
    });
  });

  modalEl.addEventListener('hidden.bs.modal', function () {
    const btn = pendingChoice;
    pendingChoice = null;
    if (btn) replayChoice(btn);
  });
}

/** 표시를 달고 다시 누른다. 이번에는 창이 가로채지 않는다. */
function replayChoice(btn: HTMLElement): void {
  btn.dataset.erpAlimtalkReplay = '1';
  btn.click();
}

/** 고르는 창을 연다. 창이 없는 화면이면 보내기 창으로 바로 간다. */
export function openPicker(): void {
  mountPicker();
  const modalEl = document.getElementById('erpAlimtalkPickerModal');
  if (!modalEl) {
    openSendModal();
    return;
  }
  const bsModal = window.bootstrap && window.bootstrap.Modal
    ? window.bootstrap.Modal.getOrCreateInstance!(modalEl)
    : null;
  if (!bsModal) {
    openSendModal();
    return;
  }
  bsModal.show();
}

export function onPickerClick(ev: Event): void {
  const target = ev.target as Element | null;
  if (!target || typeof target.closest !== 'function') return;
  if (!target.closest('#erp-alimtalk-picker-btn')) return;
  ev.preventDefault();
  openPicker();
}
