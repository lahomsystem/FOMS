/** 자재 목록 표의 칸. 사람이 적은 글은 textContent 로만 넣는다. */
import { el } from '../lib/dom';
import { mdText } from './api';
import type { AdminState, Material } from './types';

type Field = 'name' | 'category' | 'unit';

/** 옛 값이 고를 목록에 없어도 그대로 보인다. */
export function optionList(values: readonly string[], current: string | undefined, labelOf?: (value: string) => string): HTMLOptionElement[] {
  const list = current === undefined || values.includes(current) ? values : [...values, current];
  return list.map((v) => {
    const o = el('option', '', labelOf ? labelOf(v) : v);
    o.value = v;
    if (v === current) o.selected = true;
    return o;
  });
}

export function field<K extends 'input' | 'select'>(cls: string, tag: K, name: Field): HTMLElementTagNameMap[K] {
  const node = el(tag, 'fpm-cell' + (cls ? ' ' + cls : ''));
  node.setAttribute('data-f', name);
  return node;
}

export function cell(cls: string, child?: Node | string): HTMLTableCellElement {
  const td = el('td', cls);
  if (child) td.appendChild(typeof child === 'string' ? document.createTextNode(child) : child);
  return td;
}

function switchBox(checked: boolean, key: 'pinned' | 'active', name: string, ctx: AdminState, item: Material): HTMLElement {
  const box = el('label', 'fpm-sw');
  const input = el('input');
  input.type = 'checkbox';
  input.checked = !!checked;
  input.setAttribute('aria-label', name);
  input.addEventListener('change', () => ctx.on.patch(item, { [key]: input.checked }));
  box.appendChild(input);
  box.appendChild(el('span'));
  return box;
}

const stateText = (on: boolean): HTMLElement => el('span', on ? 'fpm-pill g' : 'fpm-pill', on ? '켜짐' : '꺼짐');

export function switchCell(key: 'pinned' | 'active', name: string, ctx: AdminState, item: Material): HTMLTableCellElement {
  return cell('', ctx.canEdit ? switchBox(item[key], key, name, ctx, item) : stateText(item[key]));
}

function removeButton(item: Material, index: number, ctx: AdminState): HTMLElement {
  const x = el('button', '', '×');
  x.type = 'button';
  x.setAttribute('aria-label', item.models[index] + ' 빼기');
  x.addEventListener('click', () => ctx.on.patch(item, { models: item.models.filter((_, j) => j !== index) }));
  return x;
}

function addModelInput(item: Material, ctx: AdminState): HTMLElement {
  const add = el('input', 'fpm-cell fpm-addm');
  add.placeholder = '+ 번호 넣고 Enter';
  add.maxLength = 40;
  add.addEventListener('keydown', (e) => {
    const v = add.value.trim();
    if (e.key !== 'Enter' || e.isComposing || !v) return;
    e.preventDefault();
    ctx.on.patch(item, { models: item.models.concat([v]) });
  });
  return add;
}

export function chipsCell(item: Material, ctx: AdminState): HTMLElement {
  const box = el('div', 'fpm-chips');
  item.models.forEach((m, i) => {
    const chip = el('span', 'fpm-mchip', m);
    if (ctx.canEdit) chip.appendChild(removeButton(item, i, ctx));
    box.appendChild(chip);
  });
  if (ctx.canEdit) box.appendChild(addModelInput(item, ctx));
  return box;
}

export function byText(item: Material): string {
  const day = mdText(item.updated_at);
  return (day ? day + ' ' : '') + (item.updated_by_name || '');
}
