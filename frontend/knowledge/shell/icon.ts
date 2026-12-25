/** 디자인 시스템 아이콘. */
import { el } from './dom';

/** 아이콘 하나(장식). name 은 Blueprint 이름, extra 는 더할 class. */
export function icon(name: string, extra?: string): HTMLSpanElement {
  return el('span', { cls: 'f-i i-' + name + (extra ? ' ' + extra : ''), attrs: { 'aria-hidden': 'true' } });
}
