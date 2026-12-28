/** 제품 묶음마다 줄과 금액을 표로 그린다. */
import { el, part } from '../lib/dom';
import { icon } from './icon';
import { openEditor } from './options';
import { mustSaveFirst, won, type Page } from './page';
import { priceCell } from './price';
import { scopeUids } from './scope';
import type { Group, Line } from './types';
import { decorate } from './width';

const HEADS = ['품목', '규격', '수량', '단가', '금액', '계산 근거 · 비고'];

export function drawGroups(page: Page): void {
  const box = part(page.root, '[data-pse-groups]');
  const uids = scopeUids(page);
  box.textContent = '';
  page.stmt.groups.forEach(function (group) {
    const card = box.appendChild(groupCard(page, group));
    card.hidden = !!uids && !uids.includes(group.item_uid as string);
  });
}

function groupCard(page: Page, group: Group): HTMLElement {
  const card = el('section', 'foms-pse__group');
  card.appendChild(el('h2', 'foms-pse__group-title', group.ref + '. ' + group.title + ' · 소계 ' + won(group.subtotal) + '원'));
  const uid = group.item_uid;
  if (page.stmt.status === 'DRAFT' && uid) {
    card.appendChild(icon('pen', '옵션 고치기', async function () {
      if (!mustSaveFirst(page)) await openEditor(page, card, uid);
    }));
  }
  const table = card.appendChild(el('table', 'foms-ps__table'));
  const head = table.appendChild(el('thead')).appendChild(el('tr'));
  HEADS.forEach(function (h) { head.appendChild(el('th', null, h)); });
  const body = table.appendChild(el('tbody'));
  group.lines.forEach(function (line) { addLine(page, line, body); });
  return card;
}

function addLine(page: Page, line: Line, body: HTMLElement): void {
  const tr = body.appendChild(el('tr', line.source === 'custom' ? 'foms-pse__custom' : null));
  tr.appendChild(el('td', null, line.name));
  const spec = tr.appendChild(el('td', null, line.spec || ''));
  const qty = tr.appendChild(el('td', 'foms-ps__num', line.qty + ' ' + (line.unit || '')));
  priceCell(page, line, tr.appendChild(el('td', 'foms-ps__num')));
  tr.appendChild(el('td', 'foms-ps__num', won(line.amount)));
  tr.appendChild(el('td', 'small text-muted', [line.note, line.source === 'custom' ? '' : line.basis].filter(Boolean).join(' · ')));
  const adjust = decorate(page, line, spec, qty);
  if (adjust) body.appendChild(adjust);
}
