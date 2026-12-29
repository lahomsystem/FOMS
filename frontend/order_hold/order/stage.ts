/** 주문 화면에서 보류한 주문의 '본공정 단계'를 바로 다음 단계로 바꾸면 물어보고 실제로 넘긴다. 보류하지 않은 주문은 건드리지 않는다. */
import { reasonText, type Envelope } from '../../shell/api';
import type { Frame } from '../dialog/frame';
import { askNext } from '../dialog/next';
import { readHold } from '../lib/server';
import { toast } from '../lib/toast';
import type { Choice, OrderHold } from '../lib/types';
import { changeFields, followVersion, showStage, stageField } from './page';
import { drawSlot, shownOrder } from './slot';

/**
 * 단계마다 바로 다음 단계와 그 이름. 도면과 고객컨펌에서는 도면과 승인을 확인하는 전용 단추로만 넘길 수 있어 여기서 묻지 않는다.
 * 그 단추를 누르면 그때 묻는다.
 */
const NEXT: Record<string, readonly [string, string]> = {
  RECEIVED: ['MEASURE', '실측'], MEASURE: ['DRAWING', '도면'],
  PRODUCTION: ['CONSTRUCTION', '시공'], CONSTRUCTION: ['CS', 'CS'], CS: ['COMPLETED', '완료'],
};

/** 넘기는 주소와 보낼 내용. 완료는 CS 완료 주소로만 할 수 있다. */
const requestFor = (orderId: number, status: string, choice: Choice): [string, object] => (status === 'COMPLETED'
  ? [`/api/orders/${orderId}/cs/complete`, { hold_choice: choice }]
  : ['/api/update_order_status', { order_id: orderId, status, hold_choice: choice }]);

/** 넘긴다. 막혔으면 그 까닭을, 넘겼으면 빈 글을 돌려준다. */
async function move(orderId: number, status: string, choice: Choice): Promise<string> {
  const [url, body] = requestFor(orderId, status, choice);
  try {
    const response = await fetch(url, {
      method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
      body: JSON.stringify(body),
    });
    const answer = await response.json().catch(() => null) as Envelope<unknown> | null;
    if (response.ok && answer?.success) return '';
    return reasonText(answer?.message) || reasonText(answer?.error) || `단계를 넘기지 못했습니다. 잠시 뒤 다시 해 주세요. (${response.status})`;
  } catch {
    return '인터넷 연결이 끊겨 단계를 넘기지 못했습니다. 다시 눌러 주세요.';
  }
}

async function moveAndShow(order: OrderHold, [stage, name]: readonly [string, string], choice: Choice, frame: Frame): Promise<void> {
  const { order_id: orderId } = order;
  frame.lock(true);
  // 넘기는 주소는 새 번호를 알려 주지 않아, 앞뒤로 물어 그사이 오른 번호만 이어받는다.
  const before = await readHold(orderId);
  const refusal = await move(orderId, stage, choice);
  if (refusal) {
    frame.lock(false);
    frame.tell(refusal);
    return;
  }
  const after = await readHold(orderId);
  frame.finish();
  await changeFields(() => showStage(stage));
  if (after.ok) drawSlot(after.order);
  if (before.ok && after.ok) followVersion(orderId, before.order.version, after.order.version);
  toast(`${choice === 'keep' ? '보류한 채' : '보류를 풀고'} ‘${name}’ 단계로 넘겼습니다.`);
  stageField()?.focus({ preventScroll: true });
}

function onChange(event: Event): void {
  const field = event.target;
  const order = shownOrder();
  if (!(field instanceof HTMLSelectElement) || field.id !== 'erp-workflow-stage' || !order?.hold) return;
  const next = NEXT[order.stage];
  if (!next || field.value !== next[0]) return;
  event.stopImmediatePropagation();
  field.value = order.stage;
  askNext({ ...order, hold: order.hold, can_release: order.can_change, next_stage: next[0], next_stage_name: next[1], completes: next[0] === 'COMPLETED' }, {
    returnTo: stageField,
    onChoose: (choice, frame) => { void moveAndShow(order, next, choice, frame); },
    onClosed: () => undefined,
  });
}

/** 강제 변경을 묻는 스크립트가 같은 칸을 듣고 있어, 그보다 먼저 받는다. */
export function watchStage(): void {
  document.addEventListener('change', onChange, true);
}
