/** 자재 목록 표 · 종류 거르기 · 공장에서 직접 적은 자재 표를 그린다. */
import { el } from '../lib/dom';
import { color, label, mdText } from './api';
import { byText, cell, chipsCell, field, optionList, switchCell } from './cells';
import type { AdminState, FreeName, Material } from './types';

const MOVES = [['▲', -1, '위로'], ['▼', 1, '아래로']] as const;

function moveCell(item: Material, idx: number, ctx: AdminState): HTMLElement {
  const mv = cell('l');
  for (const [sign, direction, word] of MOVES) {
    const b = el('button', 'fpm-mini', sign);
    b.type = 'button';
    b.setAttribute('aria-label', item.name + ' ' + word);
    b.addEventListener('click', () => ctx.on.move(idx, direction));
    mv.appendChild(b);
  }
  return mv;
}

/** 칸을 비우거나 그대로 두고 나가면 저장하지 않고 원래 값으로 돌린다. */
function saveOnChange(node: HTMLInputElement | HTMLSelectElement, key: 'name' | 'category' | 'unit', item: Material, ctx: AdminState): void {
  node.addEventListener('change', () => {
    const v = node.value.trim();
    if (!v || v === item[key]) {
      node.value = item[key];
      return;
    }
    ctx.on.patch(item, { [key]: v });
  });
}

function editCells(item: Material, idx: number, ctx: AdminState): HTMLElement[] {
  const name = field('', 'input', 'name');
  name.value = item.name;
  name.maxLength = 40;
  const cat = field('', 'select', 'category');
  cat.append(...optionList(ctx.cats, item.category, label));
  const unit = field('sm', 'select', 'unit');
  unit.append(...optionList(ctx.units, item.unit));
  saveOnChange(name, 'name', item, ctx);
  saveOnChange(cat, 'category', item, ctx);
  saveOnChange(unit, 'unit', item, ctx);
  return [moveCell(item, idx, ctx), cell('l', name), cell('l', cat), cell('l', unit)];
}

function readCells(item: Material, idx: number): HTMLElement[] {
  return [
    cell('l', String(idx + 1)),
    cell('l', el('b', '', item.name)),
    cell('l', el('span', 'fpm-pill ' + color(item.category), label(item.category))),
    cell('l', item.unit),
  ];
}

function row(item: Material, idx: number, ctx: AdminState): HTMLElement {
  const tr = el('tr', item.active ? '' : 'off');
  tr.setAttribute('data-material-id', String(item.id));
  tr.append(...(ctx.canEdit ? editCells(item, idx, ctx) : readCells(item, idx)));
  tr.append(
    cell('l', chipsCell(item, ctx)),
    switchCell('pinned', item.name + ' 태블릿에 늘 보이기', ctx, item),
    switchCell('active', item.name + ' 쓰기', ctx, item),
    cell('l fpm-by', byText(item)),
  );
  return tr;
}

export function filterBar(box: HTMLElement, ctx: AdminState): void {
  box.textContent = '';
  for (const c of ['ALL', ...ctx.cats]) {
    const count = ctx.items.filter((p) => p.category === c).length;
    const b = el('button', 'fpm-sel' + (ctx.cat === c ? ' on' : ''), c === 'ALL' ? '전체' : label(c) + ' ' + count);
    b.type = 'button';
    b.addEventListener('click', () => ctx.on.pick(c));
    box.appendChild(b);
  }
}

export function countText(ctx: AdminState): string {
  const on = ctx.items.filter((p) => p.active);
  return on.length + '개 쓰는 중 · 태블릿에 늘 보이는 것 ' + on.filter((p) => p.pinned).length + '개';
}

/** 거른 표에서도 줄 번호는 전체 차례를 쓴다. */
export function table(body: HTMLElement, ctx: AdminState): void {
  body.textContent = '';
  ctx.items.forEach((item, idx) => {
    if (ctx.cat === 'ALL' || item.category === ctx.cat) body.appendChild(row(item, idx, ctx));
  });
}

function promoteCell(x: FreeName, ctx: AdminState): HTMLElement {
  const last = cell('');
  if (!ctx.canEdit) return last;
  const b = el('button', 'fpm-sel on', '목록에 넣기');
  b.type = 'button';
  b.setAttribute('aria-label', x.name + ' 목록에 넣기');
  b.addEventListener('click', () => ctx.on.promote(x));
  last.appendChild(b);
  return last;
}

function freeRow(x: FreeName, ctx: AdminState): HTMLElement {
  const tr = el('tr');
  tr.append(
    cell('l', el('b', '', x.name)),
    cell('l', x.unit),
    cell('', x.count + '번'),
    cell('l', (mdText(x.last_at) + ' ' + (x.last_by_name || '')).trim()),
    promoteCell(x, ctx),
  );
  return tr;
}

export function freeTable(body: HTMLElement, ctx: AdminState): void {
  body.textContent = '';
  for (const x of ctx.free) body.appendChild(freeRow(x, ctx));
  if (!ctx.free.length) messageRow(body, '없어요', 5);
}

/** 표를 비우고 한 줄로 알린다. */
export function messageRow(body: HTMLElement, text: string, columns: number): void {
  const tr = el('tr');
  const td = cell('l', text);
  td.colSpan = columns;
  tr.appendChild(td);
  body.textContent = '';
  body.appendChild(tr);
}
