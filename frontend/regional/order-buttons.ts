/** 주문 줄의 완료 단추와 도면 단계로 넘기는 단추. 어느 단추를 보일지는 서버가 정하고, 여기서는 누른 일만 보낸다. */

import { listen } from '../shell/listen';

interface Answer {
  success?: boolean;
  code?: string;
  message?: string;
  error?: string;
  auto_transitioned?: boolean;
}

interface Retried {
  ok?: boolean;
  data?: Answer | null;
}

type OldScripts = Window & {
  FomsAdminOverride?: { retry?: (request: object) => Promise<Retried | null> };
  __FOMS_COMPLETE_ORDER_BTN_BOUND?: boolean;
  __FOMS_DRAWING_TRANSFER_BTN_BOUND?: boolean;
};

const page: OldScripts = window;
const HEADERS = { 'Content-Type': 'application/json' };

const post = (url: string, payload: object): Promise<Response> =>
  fetch(url, { method: 'POST', headers: HEADERS, body: JSON.stringify(payload) });

/** 관리자가 업무 규칙에 막혔으면 까닭을 받아 한 번만 다시 보낸다. 그럴 수 없으면 null 이고, 부른 쪽이 처음 받은 까닭을 보인다. */
async function askAdminOverride(url: string, payload: object, refused: Answer | null): Promise<Retried | null> {
  const override = page.FomsAdminOverride;
  if (typeof override?.retry !== 'function') return null;
  return override.retry({
    url,
    method: 'POST',
    headers: HEADERS,
    body: payload,
    code: refused?.code || '',
    message: refused?.message || refused?.error || '',
  });
}

/** 단추에 적힌 값으로 보낼 곳과 보낼 값을 정한다. 본공정 주문의 마지막 완료는 전용 주소로 보낸다. */
function completeRequest(button: HTMLElement, orderId: string): { url: string; payload: object } {
  if (button.dataset.completeEndpoint === 'cs_complete') {
    return { url: `/api/orders/${encodeURIComponent(orderId)}/cs/complete`, payload: {} };
  }
  const { field, value } = button.dataset;
  return {
    url: '/api/update_order_field',
    payload: { order_id: orderId, field_name: field || 'status', new_value: value || 'COMPLETED' },
  };
}

/** 완료로 바꾼다. 거절당했으면 직원에게 보일 까닭을, 바꿨으면 null 을 돌려준다. */
async function sendComplete(url: string, payload: object): Promise<string | null> {
  const response = await post(url, payload);
  const answer = await response.json().catch(() => null) as Answer | null;
  if (answer?.success) return null;
  const retried = await askAdminOverride(url, payload, answer);
  if (retried?.ok) return null;
  const refused = retried?.data || answer;
  return refused?.message || refused?.error || '완료 처리에 실패했습니다.';
}

async function completeOrder(button: HTMLButtonElement): Promise<void> {
  const { orderId, confirm } = button.dataset;
  if (!orderId) return;
  if (!window.confirm(confirm || `주문 #${orderId}을(를) 완료 처리할까요?`)) return;

  const { url, payload } = completeRequest(button, orderId);
  button.disabled = true;
  const refusal = await sendComplete(url, payload).catch(() => '서버 통신 중 오류가 발생했습니다.');
  if (refusal === null) {
    window.location.reload();
    return;
  }
  window.alert(refusal);
  button.disabled = false;
}

/** 로그인이 풀리면 서버가 로그인 화면으로 보내 JSON 이 아닌 답이 온다. */
async function readAnswer(response: Response): Promise<Answer> {
  try {
    return await response.json() as Answer;
  } catch {
    const signedOut = response.redirected || response.status === 401 || response.status === 403;
    throw new Error(signedOut
      ? '로그인이 만료되었습니다. 새로고침 후 다시 시도하세요.'
      : `서버 응답을 읽을 수 없습니다 (HTTP ${response.status})`);
  }
}

/** 실측 단계를 승인해 도면 단계로 넘긴다. 거절당했으면 까닭과 서버 번호를 담아 던진다. */
async function approveMeasure(orderId: string): Promise<Answer | null> {
  const url = `/api/orders/${orderId}/quest/approve`;
  const answer = await readAnswer(await post(url, {}));
  if (answer.success) return answer;
  const retried = await askAdminOverride(url, {}, answer);
  if (retried?.ok) return retried.data ?? null;
  const refused = retried?.data || answer;
  const code = refused.code ? ` (${refused.code})` : '';
  throw new Error((refused.message || refused.error || '도면 전달 실패') + code);
}

async function transferToDrawing(button: HTMLButtonElement): Promise<void> {
  const { orderId, confirm } = button.dataset;
  if (!orderId || button.disabled) return;
  if (confirm && !window.confirm(confirm)) return;

  button.disabled = true;
  try {
    const answer = await approveMeasure(orderId);
    if (!answer?.auto_transitioned) {
      window.alert('승인은 기록됐지만 단계가 넘어가지 않았습니다. 관리자에게 확인하세요.');
    }
    window.location.reload();
  } catch (error) {
    button.disabled = false;
    window.alert(error instanceof Error && error.message ? error.message : '도면 전달 중 오류가 발생했습니다.');
  }
}

function onButton(selector: string, press: (button: HTMLButtonElement) => Promise<void>, leaving: AbortSignal): void {
  listen(leaving, document, 'click', (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>(selector) : null;
    if (!button) return;
    event.preventDefault();
    void press(button);
  });
}

/** 단추를 잇는다. 같은 창에서 먼저 연 옛 화면이 이미 이어 두었으면 두 번 보내지 않게 그대로 둔다. */
export function startOrderButtons(leaving: AbortSignal): void {
  if (!page.__FOMS_COMPLETE_ORDER_BTN_BOUND) onButton('.js-complete-order', completeOrder, leaving);
  if (!page.__FOMS_DRAWING_TRANSFER_BTN_BOUND) onButton('.js-drawing-transfer', transferToDrawing, leaving);
}
