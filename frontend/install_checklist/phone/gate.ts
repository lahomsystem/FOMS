/** 시공 완료 준비 창에 아직 확인하지 않은 줄을 보인다. 남아 있어도 완료는 막지 않는다. */
import { html, setHtml } from '../../shell/html';
import { chip, listOf } from './lists';
import { rowHtml } from './pieces';

const gate = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-foms-cgate-sheet]');

function boxIn(body: Element): HTMLElement {
  const made = body.querySelector<HTMLElement>('[data-cl-gate]');
  if (made) return made;
  const box = document.createElement('div');
  box.className = 'cl';
  box.dataset.clGate = '';
  body.prepend(box);
  return box;
}

export function drawGate(): void {
  const sheet = gate(), body = sheet?.querySelector('.foms-cgate-body');
  if (!sheet || !body || sheet.hidden) return;
  const box = boxIn(body);
  const list = listOf(sheet.dataset.orderId ?? '');
  box.hidden = !list;
  if (!list) return;
  const left = list.sheets.flatMap((each) => each.rows.filter((row) => !row.done).map((row) => rowHtml(list, each, row, true)));
  setHtml(box, html`<div class="cl-h">시공 체크리스트${chip(list.sheets.flatMap((each) => each.rows))}</div>${left}`);
}

/** 창이 열리거나 다른 집으로 바뀌면 다시 그린다. */
export function followGate(): void {
  const sheet = gate();
  if (sheet) new MutationObserver(drawGate).observe(sheet, { attributes: true, attributeFilter: ['hidden', 'data-order-id'] });
}
