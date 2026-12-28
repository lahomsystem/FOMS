/** 동행 전달 카드의 [전달 완료] 단추와 전달 담당 칸. 실패는 단추 옆에 글로도 남긴다. */

import { listen } from '../../shell/listen';

type Answer = { success?: boolean; message?: string; error?: string; link?: { ref_manager?: string } };

function setMessage(card: Element | null, text: string, isError: boolean): void {
  if (!card) return;
  const slot = card.querySelector('[data-meas-sd-msg]');
  if (!slot) return;
  slot.textContent = text || '';
  slot.classList.toggle('is-error', !!isError);
}

function markDelivered(card: Element | null, button: Element): void {
  const done = document.createElement('span');
  done.className = 'meas-sd-done';
  done.setAttribute('data-meas-sd-done', '');
  done.textContent = '전달 완료됨';
  if (button && button.parentNode) {
    button.parentNode.replaceChild(done, button);
  }
  if (!card) return;
  const state = card.querySelector('.meas-sd-state');
  if (state) {
    state.classList.remove('meas-sd-state--assigned');
    state.classList.add('meas-sd-state--delivered');
    state.textContent = '전달완료';
  }
  setMessage(card, '', false);
}

/** 동행 전달을 고치는 요청. 서버가 거절하거나 답을 읽지 못하면 까닭을 담아 던진다. */
async function sendDelivery(orderId: string, body: object): Promise<Answer> {
  const res = await fetch('/api/orders/' + encodeURIComponent(orderId) + '/sales-delivery', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body)
  });
  let data: Answer | null;
  try {
    data = await res.json() as Answer | null;
  } catch {
    data = null;
  }
  if (!res.ok || !data || data.success !== true) {
    throw new Error((data && (data.message || data.error)) || ('요청 실패 (HTTP ' + res.status + ')'));
  }
  return data;
}

function reasonOf(err: unknown): string {
  return (err instanceof Error && err.message) || '알 수 없는 오류';
}

async function deliver(button: HTMLButtonElement): Promise<void> {
  const card = button.closest('.meas-sd-card');
  const orderId = button.getAttribute('data-meas-sd-deliver');
  if (!orderId || button.disabled) return;
  button.disabled = true;
  setMessage(card, '전달 완료 처리 중...', false);

  try {
    await sendDelivery(orderId, { action: 'deliver' });
    markDelivered(card, button);
  } catch (err) {
    button.disabled = false;
    setMessage(card, '전달 완료 실패: ' + reasonOf(err), true);
  }
}

/** 저장된 담당 이름을 고르는 칸과 카드에 적는다. */
function showSavedManager(card: Element | null, select: HTMLSelectElement, saved: string): void {
  select.setAttribute('data-meas-sd-manager-current', saved);
  const nameEl = card ? card.querySelector('[data-meas-sd-who-name]') : null;
  if (nameEl) nameEl.textContent = saved;
  setMessage(card, '전달 담당을 ' + saved + ' 님으로 바꿨습니다.', false);
}

async function changeManager(select: HTMLSelectElement): Promise<void> {
  const card = select.closest('.meas-sd-card');
  const orderId = select.getAttribute('data-meas-sd-manager-select');
  const before = select.getAttribute('data-meas-sd-manager-current') || '';
  const picked = select.value;
  if (!orderId || !picked || picked === before || select.disabled) return;
  select.disabled = true;
  setMessage(card, '전달 담당 바꾸는 중...', false);
  try {
    const data = await sendDelivery(orderId, { action: 'set_manager', manager_name: picked });
    showSavedManager(card, select, data.link?.ref_manager || picked);
  } catch (err) {
    select.value = before;
    if (select.value !== before) select.value = '';
    setMessage(card, '전달 담당 변경 실패: ' + reasonOf(err), true);
  } finally {
    select.disabled = false;
  }
}

/** 휴대폰 카드와 표가 함께 쓰므로 문서에서 듣는다. 화면을 떠나면 그만 듣는다. */
export function startSalesDelivery(leaving: AbortSignal): void {
  listen(leaving, document, 'change', function (evt) {
    const target = evt.target;
    if (!(target instanceof Element)) return;
    const select = target.closest<HTMLSelectElement>('[data-meas-sd-manager-select]');
    if (select) void changeManager(select);
  });

  listen(leaving, document, 'click', function (evt) {
    const target = evt.target;
    if (!(target instanceof Element)) return;
    const button = target.closest<HTMLButtonElement>('[data-meas-sd-deliver]');
    if (!button) return;
    evt.preventDefault();
    void deliver(button);
  });
}
