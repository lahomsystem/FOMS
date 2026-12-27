/** 양식 칸에 값을 그리고 적은 것을 받기. */
import { markDirty } from './backup';
import { UI } from './config';
import { emitCore } from './core-events';
import { els } from './els';
import { applyFormLayout } from './form-layout';
import { currentSheet, recordUndo } from './history';
import { canSave } from './load';
import { openLogoPopup, renderLogo } from './logo';
import { PART_FRAME, partObjRect } from './part-arrange';
import { wiz } from './state';
import { toast } from './toast';
import type { CheckKey, FormField, Sheet, SheetForm } from './types';

/** 양식에서 글을 적는 칸. */
interface FormCell extends HTMLElement {
  /** 이번에 칸에 들어온 뒤 되돌릴 사본을 이미 남겼는지. */
  _dwsPushed?: boolean;
}

export let suppressLogoHideUntil = 0; // 이 시각까지는 바깥을 눌러도 로고 창을 닫지 않는다. 창을 연 그 누름이 창을 도로 닫지 않게 한다

function formCells(): FormCell[] { return Array.from(els.form.querySelectorAll<FormCell>('[data-dws-form-key]')); }

function checkEls(): HTMLElement[] { return Array.from(els.form.querySelectorAll<HTMLElement>('[data-dws-check]')); }

/** 한 칸에 전화번호가 여럿이면 줄마다 하나씩, 앞의 010 을 빼고 보인다. 서버가 새 도면에 채우는 모양과 같다. */
function splitPhones(v: string): string {
  const parts = v.split(/[\/,;\n]+/).map(function (p) { return p.trim(); }).filter(Boolean);
  if (parts.length < 2) { return v; }
  return parts.map(function (p) {
    const d = p.replace(/[^0-9]/g, '');
    return (d.length === 11 && d.indexOf('010') === 0) ? d.slice(3, 7) + '-' + d.slice(7) : p;
  }).join('\n');
}

/** 칸 크기는 종이 양식에 맞춰 두고, 글이 넘치면 글씨만 줄여 넣는다(7px 까지).
    처음 크기는 표 글자 크기이고, `applyFormLayout` 이 칸에 적어 둔다. */
export function fitCellText(el: HTMLElement): void {
  const base = parseFloat(el.getAttribute('data-dws-base-font') ?? '');
  el.style.fontSize = base ? base + 'px' : '';
  if (!el.clientHeight) { return; }   // 숨은 상태면 잴 수 없다
  let size = parseFloat(getComputedStyle(el).fontSize) || 16;
  while (size > 7 && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) {
    size -= 0.5;
    el.style.fontSize = size + 'px';
  }
}

/** 도면 번호가 비었거나 '-' 면 몇째 시트인지 보인다. 보이는 글만 바꾸고 저장 값은 그대로 둔다.
    번호를 매긴 시트가 하나라도 있으면 손대지 않는다. */
function v2PageText(text: string): string {
  const t = text.trim();
  if (t !== '' && t !== '-') { return text; }
  const numbered = wiz.state.sheets.some(function (s) { return /^\d+$/.test(String(s.form?.page_no ?? '').trim()); });
  return numbered ? text : String(wiz.current + 1);
}

export function renderForm(): void {
  const cs = currentSheet();
  if (!cs) { return; }   // 시트가 하나도 없으면 `renderTabs` 가 안내를 보인다
  const form: Partial<SheetForm> = cs.form || {};
  formCells().forEach(function (el) {
    const k = el.getAttribute('data-dws-form-key') as FormField;
    el.textContent = (form[k] != null) ? String(form[k]) : '';
    if (k === 'phone') { el.textContent = splitPhones(el.textContent ?? ''); }
    if (k === 'page_no' && UI === 'v2') { el.textContent = v2PageText(el.textContent ?? ''); }
  });
  renderChecks();
  renderOrderList(form);
  renderLogo(form.logo);
  applyFormLayout(cs);
}

function renderChecks(): void {
  const cs = currentSheet();
  if (!cs) { return; }
  const checks: SheetForm['checks'] = cs.form?.checks || {};
  checkEls().forEach(function (el) {
    const k = el.getAttribute('data-dws-check') as CheckKey;
    const on = !!checks[k];
    el.textContent = on ? '✓' : '';
    el.classList.toggle('dws-check-on', on);
  });
}

/** 발주 리스트 칸은 켠 시트에서만 보인다. 켜고 끄는 칸은 고칠 수 있는 사람에게만 보인다. */
function renderOrderList(form: Partial<SheetForm>): void {
  if (!els.orderToggle || !document.getElementById('dws-orderbox')) { return; }
  const on = form.order_list_on === '1';
  els.form.classList.toggle('dws-order-on', on);
  els.orderOn.checked = on;
  els.orderToggle.hidden = !canSave;
}

function toggleOrderList(): void {
  const cs = currentSheet();
  if (!canSave || !cs) { renderForm(); return; }
  recordUndo();
  cs.form.order_list_on = els.orderOn.checked ? '1' : '';
  renderForm();
  markDirty();
  emitCore('orderbox', { on: cs.form.order_list_on === '1' });   // 그림을 저절로 놓는 화면(v2)이 이 칸을 비켜 다시 놓는다
  if (UI !== 'v2' && cs.form.order_list_on === '1' && orderBoxCovered(cs) > 0) {   // v1 은 저절로 옮기지 않으니, 그림이 칸을 덮으면 알린다
    toast('그림 ' + orderBoxCovered(cs) + '장이 발주 리스트 칸에 걸려요 — [자동 배치]를 누르면 비켜 놓아요', undefined);
  }
}

/** 발주 리스트 칸에 걸친 그림 수. */
function orderBoxCovered(s: Sheet): number {
  const b = PART_FRAME.orderBox;
  return (s.objects || []).filter(function (o) {
    const r = o.type === 'image' ? partObjRect(o) : null;
    return r && r.x < b.x + b.w && b.x < r.x + r.w && r.y < b.y + b.h && b.y < r.y + r.h;
  }).length;
}

/** 칸에 적은 글을 시트에 옮긴다. */
export function syncEditable(el: HTMLElement): void {
  const k = el.getAttribute('data-dws-form-key') as FormField | null;
  if (!k) { return; }
  fitCellText(el);
  const cs = currentSheet();
  if (!cs) { return; }
  cs.form[k] = el.textContent ?? '';
  markDirty();
}

function toggleCheck(key: CheckKey): void {
  const cs = currentSheet();
  if (!canSave || !cs) { return; }
  recordUndo();
  const checks = cs.form.checks || (cs.form.checks = {});
  checks[key] = !checks[key];
  renderChecks();
  markDirty();
}

/** 양식 칸을 고칠 수 있게 한다. 그림 판이 위를 덮고 있어 누름은 `passthroughToForm` 이 넘겨준다. */
export function wireFormEditing(): void {
  if (!canSave) { return; }
  if (els.form.getAttribute('data-dws-wired') === '1') { return; }
  els.form.setAttribute('data-dws-wired', '1');
  formCells().forEach(function (el) {
    el.setAttribute('contenteditable', 'plaintext-only');
    el.addEventListener('focus', function () { el._dwsPushed = false; });
    el.addEventListener('input', function () {
      if (!el._dwsPushed) { recordUndo(); el._dwsPushed = true; }
      syncEditable(el);
    });
  });
  checkEls().forEach(function (el) {
    el.addEventListener('click', function () { toggleCheck(el.getAttribute('data-dws-check') as CheckKey); });
  });
  els.logoCell.addEventListener('click', function (e) { e.stopPropagation(); openLogoPopup(); });
  if (els.orderOn) { els.orderOn.addEventListener('change', toggleOrderList); }
}

/** 그림 판의 빈 곳을 누르면 그 아래 양식의 칸 · 체크 · 로고로 넘긴다. */
export function passthroughToForm(evt: MouseEvent): void {
  els.anno.style.pointerEvents = 'none';
  const under = document.elementFromPoint(evt.clientX, evt.clientY);
  const range = document.caretRangeFromPoint ? document.caretRangeFromPoint(evt.clientX, evt.clientY) : null;
  els.anno.style.pointerEvents = '';
  if (!under || !els.form.contains(under)) { return; }
  const cell = under.closest<FormCell>('[data-dws-form-key]');
  if (cell) { focusCell(cell, range); return; }
  const interactive = under.closest('[data-dws-check]') || under.closest('#dws-logo-cell');
  if (interactive) { clickInForm(interactive, evt); }
}

/** 칸에 들어가 누른 글자 자리에 커서를 둔다. */
function focusCell(cell: FormCell, range: Range | null): void {
  cell.focus();
  if (!range || !cell.contains(range.startContainer)) { return; }
  try { const sel = window.getSelection()!; sel.removeAllRanges(); sel.addRange(range); } catch (_) { /* 커서를 못 옮겨도 칸에는 들어가 있다 */ }
}

function clickInForm(target: Element, evt: MouseEvent): void {
  if (target.id === 'dws-logo-cell') { suppressLogoHideUntil = Date.now() + 450; }
  target.dispatchEvent(new MouseEvent('click', {
    bubbles: true, cancelable: true, view: window, clientX: evt.clientX, clientY: evt.clientY
  }));
}
