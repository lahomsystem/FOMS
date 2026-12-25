/** 도면을 확정한 뒤 제품 하나를 취소하는 창. */
import { attr, openerOf, q, setDisabled, show, targetOf, typed } from '../customer/dom';
import { changeOrder, reloadWithToast } from './change-order';

const MODAL_ID = 'dwItemCancelModal';
const ERROR = '[data-item-cancel-error]';
const SUBMIT = '[data-item-cancel-submit]';
const DRAWING = '[data-item-cancel-dw]';

const target = { uid: '', name: '' };
let isBusy = false;

interface CancelBody {
  reason: string;
  note: string | null;
  exclude_drawing_keys?: string[];
}

/** 도면 칸이 없으면 뺄 도면을 적지 않는다. 그러면 서버가 그 제품에 이어진 도면만 뺀다. */
function bodyOf(root: ParentNode, reason: string, note: string): CancelBody {
  const boxes = [...root.querySelectorAll<HTMLInputElement>(DRAWING)];
  const body: CancelBody = { reason, note: note || null };
  if (boxes.length) body.exclude_drawing_keys = boxes.filter((box) => box.checked).map((box) => box.value);
  return body;
}

async function submit(root: Element): Promise<void> {
  if (isBusy || !target.uid) return;
  const reason = q<HTMLInputElement>(root, 'input[name="dw-item-cancel-reason"]:checked')?.value ?? '';
  const note = typed(root, '#dw-item-cancel-note');
  const error = q(root, ERROR);
  if (reason === 'other' && !note) {
    show(error, "'기타' 사유는 메모를 적어 주세요.");
    return;
  }
  const button = q<HTMLButtonElement>(root, SUBMIT);
  isBusy = true;
  setDisabled(button, true);
  show(error, '');
  const url = `/api/orders/${encodeURIComponent(attr(root, 'data-order-id'))}/items/${encodeURIComponent(target.uid)}/cancel`;
  const refused = await changeOrder(url, bodyOf(root, reason, note), attr(root, 'data-mutation-version'), 'dwic');
  if (!refused) {
    reloadWithToast(`${target.name} 취소했어요`);
    return;
  }
  show(error, `취소하지 못했어요 — ${refused}`);
  isBusy = false;
  setDisabled(button, false);
}

/** 이 제품에 이어진 도면은 미리 고른다. 직접 올린 도면은 이어진 제품이 없어 사람이 고른다. */
function pickLinkedDrawings(root: ParentNode): void {
  root.querySelectorAll<HTMLInputElement>(DRAWING).forEach((box) => {
    box.checked = Boolean(target.uid) && attr(box, 'data-item-uids').split(',').includes(target.uid);
  });
}

function prepare(root: Element, opener: Element | null): void {
  target.uid = attr(opener, 'data-item-cancel-uid');
  target.name = attr(opener, 'data-item-cancel-name');
  const title = q(root, '[data-item-cancel-title]');
  if (title) title.textContent = `${target.name || '제품'}을(를) 취소할까요?`;
  const note = q<HTMLInputElement>(root, '#dw-item-cancel-note');
  if (note) note.value = '';
  pickLinkedDrawings(root);
  const first = q<HTMLInputElement>(root, '#dw-item-cancel-customer');
  if (first) first.checked = true;
  setDisabled(q<HTMLButtonElement>(root, SUBMIT), false);
  isBusy = false;
  show(q(root, ERROR), '');
}

export function startItemCancel(): void {
  document.addEventListener('show.bs.modal', (event) => {
    const root = targetOf(event);
    if (root?.id === MODAL_ID) prepare(root, openerOf(event));
  });
  document.addEventListener('click', (event) => {
    if (!targetOf(event)?.closest(SUBMIT)) return;
    event.preventDefault();
    const root = document.getElementById(MODAL_ID);
    if (root) void submit(root);
  });
}
