/** 둘째 줄부터의 추가 항목 칸. 적은 값은 화면의 칸에만 있고 따로 들고 있지 않는다. */
import { linesAfterFirst, storedText, type Line } from './lines';
import { coerce, moneyInput, won } from './money';

const MAX_ROWS = 20;

export const box = (): HTMLElement | null => document.getElementById('erp-extra-items');
const list = (): HTMLElement | null => box()?.querySelector('.order-extras__rows') ?? null;
const cell = (id: string): HTMLInputElement | null => document.querySelector<HTMLInputElement>(`#${id}`);

function inputsOf(row: Element): [HTMLInputElement, HTMLInputElement] {
  return Array.from(row.querySelectorAll('input')) as [HTMLInputElement, HTMLInputElement];
}

function rows(): Element[] {
  return Array.from(list()?.children ?? []);
}

function read(): Line[] {
  return rows().map((row) => {
    const [label, amount] = inputsOf(row);
    return { label: label.value, amount: coerce(amount.value) };
  });
}

/** 잔금을 다시 셈하고 저장할 것이 생겼음을 알린다. 자동 저장과 견적서는 주문서 안의 input 이벤트를 듣는다. */
function changed(from: HTMLElement | null): void {
  from?.dispatchEvent(new Event('input', { bubbles: true }));
}

function recount(): void {
  (window as Window & { erpCalculateRemaining?: () => void }).erpCalculateRemaining?.();
}

function labelInput(value: string): HTMLInputElement {
  const input = document.createElement('input');
  input.type = 'text';
  input.maxLength = 128;
  input.placeholder = '항목명';
  input.className = 'order-extras__cell';
  input.value = value;
  input.setAttribute('aria-label', '항목명');
  return input;
}

function removeButton(row: HTMLElement): HTMLButtonElement {
  const button = document.createElement('button');
  button.type = 'button';
  button.className = 'order-extras__remove';
  button.textContent = '×';
  button.title = '이 항목 지우기';
  button.setAttribute('aria-label', '이 항목 지우기');
  button.addEventListener('click', () => {
    row.remove();
    changed(list());
  });
  return button;
}

/** 줄을 하나 더한다. 더는 못 늘리면 null. */
function append(line: Line): HTMLElement | null {
  const place = list();
  if (!place || place.children.length >= MAX_ROWS) return null;
  const row = document.createElement('div');
  row.className = 'order-extras__row';
  row.append(
    removeButton(row),
    labelInput(line.label),
    moneyInput('order-extras__cell order-extras__cell--amount', line.amount),
  );
  place.append(row);
  return row;
}

export function addEmptyRow(): void {
  const row = append({ label: '', amount: 0 });
  if (row) inputsOf(row)[0].focus();
}

/** 고른 항목을 빈 첫 줄이나 빈 줄에 넣고, 없으면 줄을 더한다. 금액이 정해지지 않은 항목은 금액 칸으로 보낸다. */
export function put(line: Line): void {
  const first: [HTMLInputElement | null, HTMLInputElement | null] = [cell('erp-free-input-text'), cell('erp-free-input-amount')];
  const pairs = [first, ...rows().map(inputsOf)];
  const empty = pairs.find(([label, amount]) => label && amount && !label.value.trim() && !coerce(amount.value));
  const added = empty ? null : append({ label: '', amount: 0 });
  const [label, amount] = empty ?? (added ? inputsOf(added) : [null, null]);
  if (!label || !amount) return;
  label.value = line.label;
  amount.value = line.amount > 0 ? won(line.amount) : '';
  changed(amount);
  if (line.amount <= 0) amount.focus();
}

/** 주문서가 값을 채우고 모을 때 부르는 것. */
export const extraItems = {
  /** 저장된 글로 줄을 다시 그린다. */
  fill(stored: string): void {
    const place = list();
    if (place) place.textContent = '';
    linesAfterFirst(String(stored || '')).forEach(append);
  },
  /** 저장할 글. 첫 줄은 들어 있지 않다. */
  text: (): string => storedText(read()),
  total: (): number => read().reduce((sum, { amount }) => sum + amount, 0),
};

export function startRows(place: HTMLElement): void {
  place.querySelector('[data-extras-add]')?.addEventListener('click', addEmptyRow);
  list()?.addEventListener('input', recount);
}
