/**
 * 묶음 · 결정 기록 카드 줄. 합치기 카드와 같은 상자 안에 글 줄만 그린다(칩 · 요약 상자 없음).
 *
 * 차례는 결정 내용(결정 기록만) → 연결할 항목 → 연결할 수 없는 항목과 이유(있을 때만). 승인의 뜻 한 줄은 카드 머리 아래에 따로 있다.
 */

import { el } from '../shell/dom';
import type { InboxChange } from './types';

/** 제목 한 줄 + 글 줄들(줄이 없으면 아무것도 넣지 않는다). */
function section(box: HTMLElement, title: string, lines: string[] | undefined, cls?: string): void {
  const rows = (lines || []).filter(function (line) { return line; });
  if (!rows.length) return;
  box.appendChild(el('span', { cls: 'f-h6', text: title }));
  rows.forEach(function (line) { box.appendChild(el('p', { cls: cls || 'f-small', text: line })); });
}

/** 묶음 · 결정 기록 카드가 아니면 null. */
export function block(prop: Partial<InboxChange> | null | undefined): HTMLDivElement | null {
  const bundle = prop && prop.bundle;
  if (!bundle) return null;
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-bundle': '1' } });
  section(box, '결정 내용', [bundle.said || ''], 'f-quote');
  section(box, '연결할 항목', bundle.links);
  section(box, '연결할 수 없는 항목과 이유', bundle.held);
  if (!(bundle.links || []).length) box.appendChild(el('p', { cls: 'f-help', text: '지금은 연결할 지식이 없습니다.' }));
  return box;
}
