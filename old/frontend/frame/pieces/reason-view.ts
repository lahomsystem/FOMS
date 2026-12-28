/** 까닭 창의 글과 고를 까닭 목록을 그린다. 받은 글은 textContent 로만 넣는다. */

import { ask } from '../../shell/hub';

interface Lang {
  on?(): boolean;
  text?(source: string): string;
}

/** 생산 화면을 영어로 보는 계정에서만 글을 바꾼다. 그 밖에는 받은 글 그대로다. */
export function translated(text: string): string {
  const lang = ask<Lang>('FomsProdLang');
  return text && lang?.on && lang.on() && lang.text ? lang.text(text) : text;
}

export function setText(sheet: Element, selector: string, value: string): void {
  const element = sheet.querySelector(selector);
  if (element && value) element.textContent = translated(value);
}

export function setError(sheet: Element, message: string): void {
  const element = sheet.querySelector<HTMLElement>('[data-foms-reason-error]');
  if (!element) return;
  element.textContent = message ? translated(message) : '';
  element.hidden = !message;
}

/** 안내 상자. `**굵게**` 와 줄바꿈만 알아듣고 HTML 은 넣지 않는다. */
export function setNotice(sheet: Element, text: string | undefined): void {
  const element = sheet.querySelector<HTMLElement>('[data-foms-reason-notice]');
  if (!element) return;
  element.textContent = '';
  const raw = typeof text === 'string' ? text : '';
  element.hidden = !raw;
  raw.split('\n').forEach((line, row) => {
    if (row > 0) element.appendChild(document.createElement('br'));
    line.split('**').forEach((part, index) => {
      if (!part) return;
      const node = document.createElement(index % 2 ? 'strong' : 'span');
      node.textContent = translated(part);
      element.appendChild(node);
    });
  });
}

function option(item: { code: string; label: string }, first: boolean): HTMLLabelElement {
  const label = document.createElement('label');
  label.className = 'foms-reason-sheet__option';
  if (first) label.classList.add('is-selected');
  const input = document.createElement('input');
  input.type = 'radio';
  input.name = 'foms-reason-sheet-reason';
  input.value = item.code;
  input.setAttribute('data-foms-reason-option', item.code);
  if (first) input.checked = true;
  const span = document.createElement('span');
  span.textContent = translated(item.label);
  label.appendChild(input);
  label.appendChild(span);
  return label;
}

/** 고를 까닭을 다시 그린다. 없으면 칸을 숨긴다. */
export function renderReasons(sheet: Element, reasons: { code: string; label: string }[]): void {
  const box = sheet.querySelector<HTMLElement>('[data-foms-reason-list]');
  if (!box) return;
  const legend = box.querySelector('.foms-reason-sheet__legend');
  while (box.lastChild && box.lastChild !== legend) box.removeChild(box.lastChild);
  box.hidden = !reasons.length;
  reasons.forEach((item, index) => { box.appendChild(option(item, index === 0)); });
}

/** 영어 화면이면 틀에 적혀 온 글(목록 제목 · [취소] · 자리 글)도 바꾼다. */
export function translateShell(sheet: Element): void {
  if (translated('닫기') === '닫기') return;
  setText(sheet, '.foms-reason-sheet__legend', '사유 선택');
  setText(sheet, '[data-foms-reason-close].foms-btn', '닫기');
  const field = sheet.querySelector('[data-foms-reason-detail]');
  const placeholder = field?.getAttribute('placeholder');
  if (placeholder) field!.setAttribute('placeholder', translated(placeholder));
}

/** 고른 칸에 표시를 옮기고 고른 값을 돌려준다. */
export function syncSelection(sheet: Element): string | null {
  let selected: string | null = null;
  sheet.querySelectorAll<HTMLInputElement>('[data-foms-reason-option]').forEach((input) => {
    (input.parentNode as Element | null)?.classList?.toggle('is-selected', input.checked);
    if (input.checked) selected = input.value;
  });
  return selected;
}
