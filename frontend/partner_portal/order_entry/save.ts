/** 새 주문을 저장하고 사진을 올린다. */
import { collectItems } from '../items/items';
import type { Collected, ItemData } from '../items/items';
import { afterCreate } from '../order/channel-push';
import type { Created } from '../order/channel-push';
import { need } from '../dom';
import { commonJobs } from '../upload/photos';
import { postJson, setStatus, uploadFiles, withOrderId } from '../upload/send';

const FIELDS = [
  'customer_name', 'customer_phone', 'address', 'measured_on', 'measured_time',
  'requested_construction_date', 'requested_construction_time', 'memo',
] as const;

type Payload = Record<typeof FIELDS[number], string> & { items: ItemData[]; measured_done?: boolean };

function readPayload(form: HTMLFormElement, items: ItemData[]): Payload {
  const values = FIELDS.map((name) => [name, need<HTMLInputElement>(form, `[name="${name}"]`).value.trim()]);
  const payload = { ...Object.fromEntries(values), items } as Payload;
  const done = form.querySelector<HTMLInputElement>('input[name="measured_done"]:checked');
  if (done) payload.measured_done = done.value === 'yes';
  return payload;
}

/** 저장하기 전에 고쳐야 할 것 하나. 없으면 빈 글이다. */
function problemIn(form: HTMLFormElement, payload: Payload, orphanPhotos: number): string {
  // 실측을 마쳤는지에 따라 도면으로 갈지가 갈리므로 꼭 고르게 한다. 실측일과 가로 치수는 서버가 다시 본다.
  if (payload.measured_done === undefined && form.querySelector('input[name="measured_done"]')) return '실측을 마쳤는지 골라 주세요.';
  if (!payload.customer_name || !payload.customer_phone || !payload.address) return '고객 이름 · 연락처 · 현장 주소를 넣어 주세요.';
  if (!payload.items.length) return '제품명을 넣은 제품 항목이 하나 이상 있어야 합니다.';
  if (orphanPhotos) return `제품명이 없는 항목에 사진이 ${orphanPhotos}개 있습니다. 제품명을 넣거나 사진을 공통으로 옮겨 주세요.`;
  return '';
}

async function save(form: HTMLFormElement, payload: Payload, photoJobs: Collected['photoJobs']): Promise<void> {
  const created = await postJson<Created>(form.getAttribute('data-create-url')!, payload);
  const orderId = created.order_id;
  const failed = await uploadFiles(form, withOrderId(form.getAttribute('data-upload-url'), orderId), photoJobs, commonJobs());
  const notes: string[] = [];
  if (failed.length) {
    // 주문은 이미 저장됐다. 다시 저장하면 주문이 둘이 되니, 목록에서 그 주문을 열어 파일만 더 올리게 한다.
    notes.push(`주문은 저장됐지만 일부 파일을 올리지 못했습니다. 목록에서 주문 #${orderId} 을 열어 "실측 사진 더 보내기"로 다시 보내 주세요.\n\n${failed.join('\n')}`);
  }
  // 사진이 없거나 덜 올라갔어도 영발은 보낸다.
  const pushUrl = (form.getAttribute('data-channel-push-url') ?? '').replace('/orders/0/', `/orders/${orderId}/`);
  const note = await afterCreate(pushUrl, created, payload.measured_done, failed.length > 0);
  if (note) notes.push(note);
  if (notes.length) window.alert(notes.join('\n\n'));
  window.location.href = form.getAttribute('data-list-url')!;
}

/** 저장하는 동안과 저장한 뒤에는 다시 누르지 못한다. 실패했을 때만 단추를 풀어 준다. */
export function bindSave(form: HTMLFormElement): void {
  const items = need(form, '[data-pp-items]');
  const button = need<HTMLButtonElement>(form, 'button[type="submit"]');
  let busy = false;
  form.addEventListener('submit', async (ev) => {
    ev.preventDefault();
    if (busy) return;
    const collected = collectItems(items);
    const payload = readPayload(form, collected.items);
    const problem = problemIn(form, payload, collected.orphanPhotos);
    if (problem) { setStatus(problem, true); return; }
    busy = true;
    button.disabled = true;
    setStatus('저장하는 중…');
    try {
      await save(form, payload, collected.photoJobs);
    } catch (error) {
      setStatus((error as Error).message, true);
      busy = false;
      button.disabled = false;
    }
  });
}
