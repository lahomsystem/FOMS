/** 단가 칸. 초안이면 커스텀 줄은 금액을 적고, 자동 줄은 연필을 눌러 단가와 이유를 고친다. */
import { el } from '../lib/dom';
import { icon } from './icon';
import { input, won, type Page } from './page';
import type { Edit, Line } from './types';

export function priceCell(page: Page, line: Line, td: HTMLElement): void {
  const edit = page.edits[line.ref];
  if (line.source === 'custom' && page.stmt.status === 'DRAFT') td.appendChild(amountInput(page, line, edit));
  else if (edit) priceInputs(line, edit, td);
  else priceText(page, line, td);
}

function amountInput(page: Page, line: Line, edit?: Edit): HTMLElement {
  const amount = input('foms-pse__amount', edit ? edit.amount : line.amount, line.name + ' 금액');
  amount.inputMode = 'numeric';
  amount.placeholder = '금액';
  amount.addEventListener('input', function () { page.edits[line.ref] = { ref: line.ref, amount: amount.value }; });
  return amount;
}

function priceText(page: Page, line: Line, td: HTMLElement): void {
  td.appendChild(el('span', null, won(line.unit_price)));
  if (line.source === 'custom') return;
  if (line.source === 'edited') td.appendChild(el('div', 'foms-pse__orig', '원래 ' + won(line.orig_unit_price) + ' · ' + (line.reason || '')));
  if (page.stmt.status !== 'DRAFT') return;
  td.appendChild(icon('pen', '단가 고치기', function () {
    page.edits[line.ref] = { ref: line.ref, unit_price: line.unit_price, reason: line.reason || '' };
    page.draw();
  }));
}

function priceInputs(line: Line, edit: Edit, td: HTMLElement): void {
  const price = input('foms-pse__amount', edit.unit_price, line.name + ' 단가');
  price.inputMode = 'numeric';
  const reason = input('foms-pse__reason', edit.reason, line.name + ' 단가를 바꾼 이유');
  reason.placeholder = '바꾼 이유 (협력사에게 보임)';
  price.addEventListener('input', function () { edit.unit_price = price.value; });
  reason.addEventListener('input', function () { edit.reason = reason.value; });
  td.appendChild(price);
  td.appendChild(reason);
}
