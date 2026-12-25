/** 제품별 장수 · 평소보다 많이 쓴 주문 · 모델 번호별 사용량 표를 그린다. */
import { byId, el } from '../lib/dom';
import { T, raw } from '../lib/words';
import type { Family, HeavyOrder, ModelUse, Stats } from './types';
import { num, one, pct } from './words';

function emptyRow(body: HTMLElement, cols: number, text: string): void {
  const tr = el('tr');
  const td = el('td', 'fms-empty', text);
  td.colSpan = cols;
  tr.appendChild(td);
  body.appendChild(tr);
}

function cell(tr: HTMLElement, text: string, cls?: string): HTMLElement {
  const td = el('td', cls, text);
  tr.appendChild(td);
  return td;
}

function overPill(over: number | null): HTMLElement {
  if (over == null) return el('span', null, '\u2014');
  if (over === 0) return el('span', 'fms-pill g', T('없음'));
  return el('span', 'fms-pill ' + (over === 1 ? 'a' : 'r'), T('{n}건', { n: over }));
}

function familyHead({ pinned }: Stats): HTMLElement {
  const tr = el('tr');
  const th = (text: string) => el('th', null, text);
  tr.append(
    th(T('제품')),
    th(T('만든 개수')),
    ...pinned.map((m) => raw(th(m.name))),
    th(T('기타')),
    th(T('1m 당 합계')),
    th(T('많이 쓴 주문')),
  );
  return tr;
}

function familyRow(f: Family, { pinned }: Stats): HTMLElement {
  const row = el('tr');
  cell(row, T(f.name));
  cell(row, num(f.sheets));
  for (const m of pinned) cell(row, one(f.per_sheet[String(m.id)]));
  cell(row, one(f.etc));
  cell(row, f.per_meter == null ? '\u2014' : one(f.per_meter));
  cell(row, '').appendChild(overPill(f.over));
  return row;
}

export function drawFamilies(d: Stats, name: string): void {
  byId('fmsFamSub').textContent = T('제품 1개(도면 1장) 기준 평균 · {p}', { p: name });
  const head = byId('fmsFamHead');
  const body = byId('fmsFamBody');
  head.textContent = '';
  body.textContent = '';
  head.appendChild(familyHead(d));
  body.append(...d.families.map((f) => familyRow(f, d)));
  if (!d.families.length) emptyRow(body, d.pinned.length + 5, T('이 기간에 넣은 자재가 없어요.'));
}

function heavyRow(o: HeavyOrder): HTMLElement {
  const row = el('tr', 'warn');
  const a = raw(el('a', 'fms-link', o.customer + ' #' + o.order_id));
  a.href = o.url;
  cell(row, '').appendChild(a);
  cell(row, T(o.family) + (o.drawing_no ? ' \u00b7 ' + T('도면 {n}', { n: o.drawing_no }) : ''), 'l');
  cell(row, num(o.total));
  cell(row, one(o.avg));
  cell(row, pct(o.diff_pct), 'up');
  raw(cell(row, o.by, 'l'));
  return row;
}

export function drawOver(d: Stats): void {
  const body = byId('fmsOverBody');
  body.textContent = '';
  body.append(...d.over.map(heavyRow));
  if (!d.over.length) emptyRow(body, 6, d.families.length ? T('평소보다 많이 쓴 주문이 없어요.') : T('이 기간에 넣은 자재가 없어요.'));
}

function modelPill(m: ModelUse): HTMLElement {
  const label = m.pill_kind === 'add' ? T('추가한 자재') : m.pill_kind === 'etc' ? T('기타') : m.pill;
  const pill = el('span', 'fms-pill ' + m.pill_class, label);
  return m.pill_kind === 'name' ? raw(pill) : pill;
}

function modelRow(m: ModelUse): HTMLElement {
  const row = el('tr');
  cell(row, '').appendChild(modelPill(m));
  raw(cell(row, m.model, 'l'));
  raw(cell(row, num(m.qty) + (m.show_unit ? ' ' + m.unit : '')));
  return row;
}

export function drawModels(d: Stats, name: string): void {
  byId('fmsModelSub').textContent = T('많이 쓴 순 · {p}', { p: name });
  const body = byId('fmsModelBody');
  body.textContent = '';
  body.append(...d.models.map(modelRow));
  if (!d.models.length) emptyRow(body, 3, T('이 기간에 넣은 자재가 없어요.'));
}
