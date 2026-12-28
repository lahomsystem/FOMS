/** 설정 화면의 상자들이 함께 쓰는 조각. 칸에 적은 값은 화면이 들고 있고, 저장할 때 `data-ip-*` 표시로 찾아 읽는다. */

import { add, make } from '../dom';
import type { Child } from '../dom';
import { readWon } from '../words';

/** 저장할 항목을 알아보는 열쇠. 새 줄을 만들 때 한 번 정한다. */
export function newKey(): string {
  return `k${Date.now().toString(36)}${Math.floor(Math.random() * 1296).toString(36)}`;
}

/** 설정 화면의 칸으로 꾸미고, 값을 읽을 때 쓸 표시와 읽어 주는 이름을 단다. */
export function marked(box: HTMLInputElement, mark: string, label: string): HTMLInputElement {
  box.classList.add('s-ip-set-in');
  box.setAttribute(mark, '1');
  box.setAttribute('aria-label', label);
  return box;
}

interface ButtonLook {
  tone?: 'pri' | 'sm';
  /** 누르면 칸이 바뀌는 단추. 저장하지 않은 내용이 있다고 알린다. */
  edits?: boolean;
}

export function button(text: string, mark = '', { tone, edits = false }: ButtonLook = {}): HTMLButtonElement {
  const node = make('button', `s-ip-btn${tone ? ` s-ip-btn--${tone}` : ''}`, text);
  node.type = 'button';
  if (mark) node.setAttribute(mark, '1');
  if (edits) node.setAttribute('data-ip-edit', '1');
  return node;
}

/** 제목과 설명이 있는 상자. */
export function settingBox(title: string, lead = '', className = ''): HTMLElement {
  const box = make('section', `s-ip-set-box${className ? ` ${className}` : ''}`);
  return add(box, make('h3', '', title), lead ? make('p', 's-ip-set-lead', lead) : null);
}

/** 제목 줄이 있는 표. 제목 앞에 '#' 을 붙이면 오른쪽에 맞추는 숫자 칸이다. */
export function settingTable(heads: readonly string[], bodyMark = ''): { table: HTMLTableElement; body: HTMLTableSectionElement } {
  const cells = heads.map((head) => make('th', head.startsWith('#') ? 'num' : '', head.replace(/^#/, '')));
  const body = make('tbody');
  if (bodyMark) body.setAttribute(bodyMark, '1');
  return { table: add(make('table', 's-ip-set-tbl'), add(make('thead'), add(make('tr'), ...cells)), body), body };
}

/** 저장할 때 알아볼 표시가 있는 표의 한 줄. */
export function markedRow(mark: string): HTMLTableRowElement {
  const row = make('tr');
  row.setAttribute(mark, '1');
  return row;
}

export function cell(className: string, ...children: readonly Child[]): HTMLTableCellElement {
  return add(make('td', className), ...children);
}

/** 상자 아래의 단추 줄. */
export function actions(...buttons: readonly HTMLElement[]): HTMLDivElement {
  return add(make('div', 's-ip-set-acts'), ...buttons);
}

/** 표시가 붙은 칸의 글. 칸이 없으면 빈 글이다. */
export function valueOf(scope: ParentNode, mark: string): string {
  return scope.querySelector<HTMLInputElement | HTMLSelectElement>(`[${mark}]`)?.value.trim() ?? '';
}

/** 금액 칸의 글을 읽는다. 빈칸은 null 이고, 숫자가 아니면 저장을 멈춘다. */
export function moneyOf(text: string, label: string): number | null {
  const amount = readWon(text);
  if (Number.isNaN(amount)) throw new Error(`${label}을 숫자로 적어 주세요.`);
  return amount;
}
