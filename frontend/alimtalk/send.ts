/** 저장 안 된 내용을 먼저 저장한 뒤 본문을 보여 주고, 확인을 받아 알림톡을 보낸다. */
import { fillModal, isDirty, reasonLabel, sendModal, setNotice, setStatus } from './send_preview';
import type { LastSend, Level, Preview } from './send_preview';

declare global {
  interface Window {
    ORDER_ID?: number | string | null;
    erpIsDraftBackedOrder?: () => boolean;
    erpSaveStructured?: (options: { redirect: boolean }) => Promise<{ success?: boolean } | null | undefined>;
  }
}

interface Reply<T> {
  success?: boolean;
  data?: T | null;
  error?: string | null;
}

interface SendResult {
  sent?: boolean;
  error?: string | null;
  last?: LastSend | null;
}

export type ShowStatus = (text: string, level?: Level) => void;

let isBusy = false;

/** 지금 주문 번호. 아직 저장하지 않은 주문이면 0 이다. */
function savedOrderId(): number {
  return parseInt(String(window.ORDER_ID || '0'), 10) || 0;
}

/** 저장본이 없어 서버가 보낼 수 있는지 가릴 수 없는 주문인지 본다. 새 주문이거나 임시 저장만 된 주문이다. */
function needsFirstSave(): boolean {
  return !savedOrderId()
    || (typeof window.erpIsDraftBackedOrder === 'function'
      && window.erpIsDraftBackedOrder());
}

/**
 * 보내기 전에 저장한다. 저장하지 못했으면 false 를 돌려주고, 부른 쪽은 보내기를 그만둔다.
 * 본문은 서버가 저장된 주문으로 만들므로, 저장하지 않고 보내면 화면에 보이는 것과 다른 글이 손님에게 나간다.
 * 공유 링크 스크립트도 자기 상태 줄을 넘기며 이 함수를 쓴다.
 */
export async function ensureSaved(showStatus?: ShowStatus): Promise<boolean> {
  const say = typeof showStatus === 'function' ? showStatus : setStatus;
  const dirty = isDirty();
  const needsPersist = needsFirstSave();
  if (!dirty && !needsPersist) return true;
  if (typeof window.erpSaveStructured !== 'function') {
    say('저장되지 않은 변경이 있습니다. 저장 후 발송해주세요.', 'error');
    return false;
  }
  // 이름 · 전화 · 주소 · 제품이 비었는지는 저장 함수가 살핀다. 비었으면 저장이 실패해 여기서 멈춘다.
  say(dirty ? '저장 중…' : '발송 전 주문을 저장합니다…');
  let result = null;
  try {
    result = await window.erpSaveStructured({ redirect: false });
  } catch (e) {
    result = null;
  }
  if (!result || result.success !== true) {
    say('저장 실패 — 저장 후 다시 시도해주세요.', 'error');
    return false;
  }
  return true;
}

/** 방금 남은 기록을 보낸 기록 표시(erp-alimtalk-trace.js)에 넘겨, 서버에 다시 묻지 않고 고치게 한다. */
function publishTrace(record: LastSend | null): void {
  document.dispatchEvent(new CustomEvent('foms:alimtalk-trace-update', {
    detail: { record: record || null },
  }));
}

/** 안내 줄을 먼저 채운다. 그 줄이 보이면 상태 줄 대신 띄우는 확인 창은 나오지 않는다. */
function showFailure(code: string, confirmBtn: HTMLButtonElement | null): void {
  setNotice('발송 실패 — ' + reasonLabel(code));
  setStatus('알림톡 발송 실패 · ' + reasonLabel(code), 'error');
  if (confirmBtn) confirmBtn.disabled = false;
}

function showResult(body: Reply<SendResult> | null, confirmBtn: HTMLButtonElement | null): void {
  const result = body?.data;
  // 기록이 없는 답이면 알리지 않는다. 빈 값을 넘기면 이미 보이던 표시가 지워진다.
  if (result?.last) publishTrace(result.last);
  if (body?.success && result?.sent) {
    const modal = sendModal();
    if (modal) modal.hide();
    setStatus('알림톡 발송 완료', 'done');
    return;
  }
  showFailure(body?.error || result?.error || 'network', confirmBtn);
}

/** 보낸다. 위조 요청을 막는 머리글은 바탕 화면이 fetch 에 붙인다. */
function send(orderId: number): Promise<void> {
  const confirmBtn = document.getElementById('erp-alimtalk-confirm-btn') as HTMLButtonElement | null;
  if (confirmBtn) confirmBtn.disabled = true;
  setStatus('알림톡 발송 중…');

  return fetch('/api/kakao/alimtalk/send-manual/' + orderId, {
    method: 'POST',
    credentials: 'same-origin',
  })
    .then(function (res) {
      return res.json().then(function (body: Reply<SendResult> | null) { return body; });
    })
    .then(function (body) { showResult(body, confirmBtn); })
    .catch(function () { showFailure('network', confirmBtn); });
}

/** 저장된 주문의 본문을 받아 온다. 못 받으면 까닭을 상태 줄에 쓰고 null 을 돌려준다. */
async function readPreview(orderId: number): Promise<Preview | null> {
  setStatus('미리보기 불러오는 중…');
  const res = await fetch('/api/kakao/alimtalk/preview/' + orderId, {
    credentials: 'same-origin',
  });
  const body = await res.json() as Reply<Preview> | null;
  if (!body || !body.success || !body.data) {
    const code = (body && body.error) || 'network';
    setStatus('미리보기 실패 · ' + reasonLabel(code), 'error');
    return null;
  }
  setStatus('');
  return body.data;
}

/** 본문을 창에 띄운다. bootstrap 이 안 실렸으면 본문만 보여 주고 보낼지 바로 묻는다. */
function showPreview(data: Preview, orderId: number): void {
  fillModal(data);
  const modal = sendModal();
  if (modal) {
    modal.show();
    return;
  }
  if (window.confirm(data.text || '')) void send(orderId);
}

/** 보내기 단추를 누르면 저장하고, 본문을 받아 와 창을 연다. */
export async function openSendModal(): Promise<void> {
  if (isBusy) return;
  isBusy = true;
  try {
    if (!(await ensureSaved())) return;
    // 저장하면서 주문이 새로 생기면 번호가 바뀌므로 저장한 뒤에 읽는다.
    const orderId = savedOrderId();
    if (!orderId) {
      setStatus('저장 후 발송할 수 있습니다.', 'error');
      return;
    }
    const data = await readPreview(orderId);
    if (data) showPreview(data, orderId);
  } catch (e) {
    setStatus('미리보기 실패 · ' + reasonLabel('network'), 'error');
  } finally {
    isBusy = false;
  }
}

/** 태블릿 실측 화면의 단추(`data-tmf-alimtalk-send`)는 그 화면이 스스로 받으므로 뺀다. */
export function onSendClick(ev: Event): void {
  const target = ev.target as Element | null;
  if (!target || typeof target.closest !== 'function') return;
  const btn = target.closest('.erp-alimtalk-send-btn:not([data-tmf-alimtalk-send])');
  if (!btn) return;
  ev.preventDefault();
  openSendModal();
}

export function onConfirmClick(ev: Event): void {
  const target = ev.target as Element | null;
  if (!target || typeof target.closest !== 'function') return;
  if (!target.closest('#erp-alimtalk-confirm-btn')) return;
  ev.preventDefault();
  const orderId = savedOrderId();
  if (orderId) void send(orderId);
}
