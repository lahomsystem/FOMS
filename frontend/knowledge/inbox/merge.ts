/** 승인 대기 — 합치기 카드의 줄(남길 내용 · 사용 중지할 지식 · 연결이 어떻게 되는지). */

import { el } from '../shell/dom';
import type { InboxChange } from './types';

/** 연결 묶음 — [재료 칸, 줄 제목]. */
const LINK_PARTS: ['moves' | 'drops' | 'stays', string][] = [['moves', '남길 지식으로 옮길 연결'], ['drops', '남길 지식에 이미 있어서 해제할 연결'],
                  ['stays', '옮기지 못해 사용이 끝난 지식에 그대로 두는 연결']];

/** 제목 한 줄 + 글 줄들(줄이 없으면 아무것도 넣지 않는다). */
function section(box: HTMLElement, title: string, lines: string[] | null | undefined, cls?: string): void {
  const rows = (lines || []).filter(function (line) { return line; });
  if (!rows.length) return;
  box.appendChild(el('span', { cls: 'f-h6', text: title }));
  rows.forEach(function (line) { box.appendChild(el('p', { cls: cls || 'f-small', text: line })); });
}

function retireLine(item: { title?: string; text?: string }): string {
  return (item.title || '') + ': ' + (item.text || '(내용 없음)');
}

export function block(prop: Partial<InboxChange> | null | undefined): HTMLElement | null {
  const merge = prop && prop.merge;
  if (!merge) return null;
  const box = el('div', { cls: 'f-col f-gap4', attrs: { 'data-ds-merge': '1' } });
  section(box, '남길 내용', [merge.keep_text || prop!.sentence || ''], 'f-quote');
  section(box, '사용 중지할 지식', (merge.retire || []).map(retireLine));
  LINK_PARTS.forEach(function (part) { section(box, part[1], merge[part[0]]); });
  const over = Number(merge.overflow) || 0;
  if (over > 0) box.appendChild(el('p', { cls: 'f-help', text: '다른 이름 ' + over + '개는 등록할 수 있는 개수를 넘어 등록하지 못했습니다.' }));
  return box;
}
