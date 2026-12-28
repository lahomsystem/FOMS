/** 탭 안의 단추를 눌렀을 때 고른 것을 바꾼다. */

import { closestTo } from '../lib/dom';
import type { View } from './frame';

export const SEGMENT_KEYS = ['sort', 'ch', 'se', 'tr'] as const;

export function initialView(): View {
  return { choices: { sort: 'expected', ch: 'actual', se: 'actual', tr: 'both' }, freeScale: false, open: new Set() };
}

function inside(event: Event, root: HTMLElement, selector: string): HTMLElement | null {
  const node = closestTo(event, selector);
  return node && root.contains(node) ? node : null;
}

/** 조작 단추를 눌렀으면 `view` 를 바꾸고 true 를 돌려준다. */
export function applyClick(event: Event, root: HTMLElement, view: View): boolean {
  const family = inside(event, root, '[data-products-fam]');
  if (family) {
    const code = family.getAttribute('data-products-fam') ?? '';
    if (!view.open.delete(code)) view.open.add(code);
    return true;
  }
  if (closestTo(event, '[data-products-trscale]')) {
    view.freeScale = !view.freeScale;
    return true;
  }
  for (const key of SEGMENT_KEYS) {
    const button = inside(event, root, `[data-products-${key}]`);
    if (!button) continue;
    // 단추의 속성 값이 곧 고른 값이다.
    Object.assign(view.choices, { [key]: button.getAttribute(`data-products-${key}`) });
    return true;
  }
  return false;
}
