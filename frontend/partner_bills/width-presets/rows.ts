/** 단추 줄의 이름, 폭, 품목 칸. */
import { el, part } from '../lib/dom';

export type Preset = { name?: string; minus?: number | string; product?: string };

const EMPTY = 'foms-pwp__empty';

/** `changed` 는 줄을 지웠을 때 부른다. */
export function addRow(body: HTMLElement, preset: Preset, products: string[], changed: () => void): void {
  const row = el('tr');
  const name = input('data-pwp-name', preset.name || '', '단추 이름');
  name.maxLength = 20;
  const minus = input('data-pwp-minus', String(preset.minus || ''), '빼는 폭(mm)', ' foms-pse__amount');
  minus.inputMode = 'numeric';
  const drop = el('button', 'foms-ps__btn foms-ps__btn--danger');
  drop.type = 'button';
  drop.title = (preset.name || '이 단추') + ' 지우기';
  drop.setAttribute('aria-label', drop.title);
  drop.appendChild(el('i', 'fas fa-trash-can')).setAttribute('aria-hidden', 'true');
  drop.addEventListener('click', function () { row.remove(); changed(); });
  [name, minus, productSelect(preset.product || '', products), drop].forEach(function (node, i) {
    row.appendChild(el('td', i === 1 ? 'foms-ps__num' : '')).appendChild(node);
  });
  body.appendChild(row);
}

function productSelect(value: string, products: string[]): HTMLSelectElement {
  const select = el('select', 'foms-pse__input');
  select.setAttribute('data-pwp-product', '');
  select.setAttribute('aria-label', '어느 품목에');
  select.appendChild(new Option('모든 자 단가 품목', ''));
  products.forEach(function (name) { select.appendChild(new Option(name, name)); });
  if (value && !products.includes(value)) select.appendChild(new Option(value + ' (단가표에 없는 이름)', value));
  select.value = value;
  return select;
}

function input(attr: string, value: string, label: string, extra = ''): HTMLInputElement {
  const node = el('input', 'foms-pse__input' + extra);
  node.type = 'text';
  node.setAttribute(attr, '');
  node.setAttribute('aria-label', label);
  node.value = value;
  return node;
}

export function showEmpty(body: HTMLElement): void {
  const empty = body.appendChild(el('tr', EMPTY));
  empty.appendChild(el('td', 'text-muted small', '만든 단추가 없습니다. [단추 더하기]를 눌러 주세요.')).colSpan = 4;
}

export function hideEmpty(body: HTMLElement): void { body.querySelector('.' + EMPTY)?.remove(); }

export function collect(body: HTMLElement): Preset[] {
  return Array.from(body.querySelectorAll('tr:not(.' + EMPTY + ')'), function (row) {
    return { name: part<HTMLInputElement>(row, '[data-pwp-name]').value,
      minus: part<HTMLInputElement>(row, '[data-pwp-minus]').value,
      product: part<HTMLSelectElement>(row, '[data-pwp-product]').value };
  });
}
