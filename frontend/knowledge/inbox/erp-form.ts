/**
 * 승인 대기 AI 업무 제안 옆 창의 넣을 값 칸(고쳐서 승인)과 변경 사유.
 *
 * 넣을 값 꼴: date · time_slot · choice · masked_text · users(여러 명 고르기 — 목록은 params[].choices) · flag(켜고 끄기).
 * 꼭 있어야 하는 값이 비면 [승인]이 눌리지 않는다(도면 담당 맡기기는 사람을 고른 뒤에만).
 */

import { el } from '../shell/dom';
import { button } from './erp-card';
import type { ErpDetail, ErpParam, ErpValue } from './erp-types';

const OPTIONAL_KINDS = ['time_slot', 'flag'];

export function block(title: string, children: Node[]): HTMLDivElement {
  return el('div', { cls: 'f-col f-gap4', children: [el('span', { cls: 'f-h6', text: title }) as Node].concat(children) });
}

function isEmpty(value: ErpValue): boolean {
  return value === null || value === undefined || value === '' || (Array.isArray(value) && !value.length);
}

/** 꼭 있어야 하나 — API 가 required 를 주면 그 값, 아니면 시간대 · 켜고 끄기 말고는 꼭. */
function required(param: ErpParam): boolean {
  return param.required !== undefined ? !!param.required : OPTIONAL_KINDS.indexOf(param.kind) < 0;
}

type ControlAttrs = Record<string, string>;

function usersControl(p: ErpParam, attrs: ControlAttrs): HTMLElement {
  const group = el('div', { cls: 'f-col f-gap4', attrs: attrs });
  const picked = Array.isArray(p.value) ? p.value.map(String) : [];
  (p.choices || []).forEach(function (c) {
    const box = el('input', { attrs: { type: 'checkbox', value: c.value } });
    box.checked = picked.indexOf(String(c.value)) >= 0;
    group.appendChild(el('label', { cls: 'f-check', children: [box, el('span', { text: c.label })] }));
  });
  if (!(p.choices || []).length) group.appendChild(el('span', { cls: 'f-help', text: '선택할 수 있는 사람이 없습니다.' }));
  return group;
}

function flagControl(p: ErpParam, attrs: ControlAttrs): HTMLElement {
  const flag = el('input', { attrs: Object.assign({ type: 'checkbox' }, attrs) });
  flag.checked = !!p.value;
  return el('label', { cls: 'f-check', children: [flag, el('span', { text: p.label })] });
}

function selectControl(p: ErpParam, attrs: ControlAttrs): HTMLElement {
  const select = el('select', { cls: 'f-select', attrs: attrs });
  (p.choices || []).forEach(function (c) {
    const opt = el('option', { text: c.label, attrs: { value: c.value } });
    opt.selected = String(c.value) === String(p.value || '');
    select.appendChild(opt);
  });
  return select;
}

function textControl(p: ErpParam, attrs: ControlAttrs, today: string): HTMLElement {
  const input = el('input', { cls: 'f-input', attrs: Object.assign({ type: p.kind === 'date' ? 'date' : 'text',
    min: p.kind === 'date' ? today : null, maxlength: p.kind === 'date' ? null : 500 }, attrs) });
  input.value = p.value === null || p.value === undefined ? '' : String(p.value);
  return input;
}

function control(p: ErpParam, today: string): HTMLElement {
  const attrs = { 'data-erp-param': p.name, 'data-erp-kind': p.kind, 'aria-label': p.label };
  if (p.kind === 'users') return usersControl(p, attrs);
  if (p.kind === 'flag') return flagControl(p, attrs);
  if (p.kind === 'time_slot' || p.kind === 'choice') return selectControl(p, attrs);
  return textControl(p, attrs, today);
}

export function form(d: ErpDetail, today: string, open: boolean): HTMLDivElement {
  const box = el('div', { cls: 'f-col fb-erp-form', attrs: { 'data-erp-form': '1' } });
  (d.params || []).forEach(function (p) {
    const field = control(p, today);
    box.appendChild(p.kind === 'flag' ? field : el('label', { cls: 'f-col f-gap4', children: [
      el('span', { cls: 'f-label', text: p.label + (required(p) ? ' *' : '') }), field] }));
  });
  box.appendChild(button('이 값으로 승인', 'approve-edit', 'f-btn-primary', 'tick'));
  box.hidden = !open;
  return box;
}

export function reasonBox(d: ErpDetail): HTMLDivElement | null {
  const cr = d.change_reason || {};
  if (!cr.required) return null;
  const select = el('select', { cls: 'f-select', attrs: { 'data-erp-reason': 'code', 'aria-label': '변경 사유' } });
  select.appendChild(el('option', { text: '사유를 골라 주세요', attrs: { value: '' } }));
  (cr.codes || []).forEach(function (c) { select.appendChild(el('option', { text: c.label, attrs: { value: c.value } })); });
  const note = el('input', { cls: 'f-input', attrs: { type: 'text', maxlength: 200, 'data-erp-reason': 'note', 'aria-label': '사유 메모' } });
  return block('변경 사유(변경 이력에 남습니다)', [select, note]);
}

/** 칸 하나의 지금 값(꼴대로). node 가 없으면 제안 값. */
function valueOf(node: Element | null, p: ErpParam): ErpValue {
  const field = node ? node.querySelector<HTMLInputElement>('[data-erp-param="' + p.name + '"]') : null;
  if (!field) return p.value;
  if (p.kind === 'users') {
    return Array.from(field.querySelectorAll('input')).filter(function (b) { return b.checked; })
      .map(function (b) { return Number(b.getAttribute('value')); });
  }
  if (p.kind === 'flag') return !!field.checked;
  return String(field.value || '').trim();
}

export function missingParams(d: ErpDetail, node: Element | null): ErpParam[] {
  return (d.params || []).filter(function (p) { return required(p) && isEmpty(valueOf(node, p)); });
}

/** 견주기용 값 — 꼴마다 같은 모양(켜고 끄기는 참 · 거짓, 사람은 번호 글 목록, 그 밖은 글). */
function same(p: ErpParam, value: ErpValue): string {
  if (p.kind === 'flag') return String(!!value);
  if (p.kind === 'users') return (Array.isArray(value) ? value : []).map(String).sort().join(',');
  return value === null || value === undefined ? '' : String(value);
}

/** 고친 값만 — 처음 값과 다른 칸. */
export function edits(node: Element, d: ErpDetail): Record<string, ErpValue> {
  const out: Record<string, ErpValue> = {};
  (d.params || []).forEach(function (p) {
    const now = valueOf(node, p);
    if (same(p, now) !== same(p, p.value)) out[p.name] = now;
  });
  return out;
}

export function reason(node: Element): { code: string; note: string; asked: boolean } {
  const code = node.querySelector<HTMLSelectElement>('[data-erp-reason="code"]');
  const note = node.querySelector<HTMLInputElement>('[data-erp-reason="note"]');
  return { code: code ? code.value : '', note: note ? note.value.trim() : '', asked: !!code };
}

/** 꼭 있는 값 · 까닭이 비면 [승인]을 막고 무엇이 비었는지 한 줄. */
export function refresh(node: Element, d: ErpDetail): void {
  const gaps = missingParams(d, node).map(function (p) { return p.label; });
  const r = reason(node);
  if (r.asked && !r.code) gaps.push('변경 사유');
  node.querySelectorAll<HTMLButtonElement>('[data-erp-act="approve"], [data-erp-act="approve-edit"]').forEach(function (b) {
    b.disabled = gaps.length > 0;
  });
  const line = node.querySelector('[data-erp-missing]');
  if (line) line.textContent = gaps.length ? '다음 값을 입력해야 승인할 수 있습니다: ' + gaps.join(', ') : '';
}

export function showForm(node: Element): HTMLElement | null {
  const box = node.querySelector<HTMLElement>('[data-erp-form]');
  if (box) box.hidden = false;
  return box;
}
