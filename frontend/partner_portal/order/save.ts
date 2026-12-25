/** 접수를 확인하는 동안 품목과 주문 정보를 고쳐 저장하고, 보낸 사진을 제품에 잇는다. */
import { collectItems, initItems } from '../items/items';
import { need } from '../statement/dom';
import { filesOf } from '../upload/photos';
import { jsonBody, post, setStatus, uploadFiles } from '../upload/send';
import { teller } from './forms';

const INFO_KEYS = ['customer_name', 'customer_phone', 'address', 'measured_on', 'measured_time'];
const REQUEST_KEYS = ['requested_construction_date', 'requested_construction_time'];

function putJson(url: string, body: object): Promise<unknown> {
  return post(url, { method: 'PUT', ...jsonBody(body) }, (reason) => reason || '저장하지 못했습니다. 잠시 뒤 다시 시도해 주세요.');
}

/** 저장하면 새 주문을 낸 뒤처럼 바로 목록으로 간다. */
export function bindItemsSave(button: HTMLButtonElement): void {
  const container = document.querySelector<HTMLElement>('[data-pp-items]');
  if (!container) return;
  initItems(container, document.querySelectorAll('[data-pp-add-item]'));
  button.addEventListener('click', async () => {
    const { items, photoJobs, orphanPhotos } = collectItems(container);
    if (!items.length) { setStatus('제품명을 넣은 제품 항목이 하나 이상 있어야 합니다.', true); return; }
    if (orphanPhotos) { setStatus('제품명이 없는 항목에 고른 사진이 있습니다. 제품명을 넣어 주세요.', true); return; }
    if (!window.confirm('품목을 이대로 저장할까요? 저희 담당자에게 고친 내용이 알려집니다.')) return;
    button.disabled = true;
    setStatus('저장하는 중…');
    try {
      await putJson(button.getAttribute('data-pp-items-url')!, { items });
      const failed = await uploadFiles(document.createElement('form'), button.getAttribute('data-pp-upload-url')!, photoJobs);
      if (failed.length) window.alert(`품목은 저장됐지만 일부 사진을 올리지 못했습니다.\n\n${failed.join('\n')}`);
      window.location.href = button.getAttribute('data-pp-list-url')!;
    } catch (error) {
      setStatus((error as Error).message, true);
      button.disabled = false;
    }
  });
}

/** 화면에 있는 칸만 모은다. */
function valuesOf(keys: readonly string[]): Record<string, string> {
  const values: Record<string, string> = {};
  for (const key of keys) {
    const field = document.querySelector<HTMLInputElement>(`[data-pp-info-key="${key}"]`);
    if (field) values[key] = field.value.trim();
  }
  return values;
}

/** 고칠 수 있는 묶음(주문 정보 · 희망 시공일)의 칸만 보낸다. 고쳐도 되는지는 서버가 다시 본다. */
export function bindInfoSave(box: HTMLElement): void {
  const groups = (box.getAttribute('data-pp-info-groups') ?? '').split(' ');
  const hasInfo = groups.includes('info');
  const keys = [...(hasInfo ? INFO_KEYS : []), ...(groups.includes('request') ? REQUEST_KEYS : [])];
  const button = need<HTMLButtonElement>(box, '[data-pp-info-save]');
  const say = teller(box.querySelector('[data-pp-info-status]'));
  button.addEventListener('click', async () => {
    const body = valuesOf(keys);
    if (hasInfo && !(body.customer_name && body.customer_phone && body.address)) {
      say('고객 이름 · 연락처 · 현장 주소를 넣어 주세요.', true);
      return;
    }
    button.disabled = true;
    say('저장하는 중…');
    try {
      await putJson(box.getAttribute('data-pp-info-url')!, body);
      say('저장했습니다.'); // 화면을 새로 열면 고른 사진과 고치던 품목이 사라지므로 그대로 둔다
    } catch (error) {
      say((error as Error).message, true);
    }
    button.disabled = false;
  });
}

type LinkControl = HTMLButtonElement | HTMLSelectElement;

/** 고르기만 한 사진은 브라우저에만 있어 화면을 새로 열면 사라진다. 그런 사진이 있으면 먼저 묻는다. */
function mayLosePhotos(): boolean {
  const isPicked = Array.from(document.querySelectorAll('[data-pp-photo-zone]')).some((zone) => filesOf(zone).length > 0);
  return !isPicked || window.confirm('고르고 아직 보내지 않은 사진이 있습니다. 계속하면 다시 골라야 합니다. 계속할까요?');
}

/** 제품에 잇거나(제품의 차례) 공통 사진으로 돌린다(null). */
async function link(root: Element, id: string, itemIndex: number | null, control: LinkControl): Promise<void> {
  if (!mayLosePhotos()) {
    if (control instanceof HTMLSelectElement) control.value = '';
    return;
  }
  control.disabled = true;
  try {
    const url = root.getAttribute('data-url')!.replace(/\/0$/, `/${id}`);
    await post(url, { method: 'PATCH', ...jsonBody({ item_index: itemIndex }) }, (reason) => reason || '사진 자리를 바꾸지 못했습니다.');
    window.location.reload();
  } catch (error) {
    setStatus((error as Error).message, true);
    control.disabled = false;
  }
}

export function bindAttachmentLinks(): void {
  const root = document.getElementById('ppAttUrl');
  if (!root) return;
  document.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLButtonElement>('[data-pp-att-unlink]');
    if (button) void link(root, button.getAttribute('data-pp-att-unlink')!, null, button);
  });
  document.addEventListener('change', (event) => {
    const select = (event.target as Element).closest<HTMLSelectElement>('[data-pp-att-link]');
    if (select && select.value !== '') void link(root, select.getAttribute('data-pp-att-link')!, parseInt(select.value, 10), select);
  });
}
