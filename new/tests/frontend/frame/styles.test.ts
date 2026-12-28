/** 겹쳐 적던 모양을 한 규칙으로 묶은 자리가 다시 갈라지거나 빠지지 않는지 본다. */
import { readFileSync } from 'node:fs';
import { expect, it } from 'vitest';

const FOLDER = 'frontend/frame/styles';
const read = (name: string) => readFileSync(`${FOLDER}/${name}`, 'utf8').replace(/\r\n/g, '\n').replace(/\/\*[\s\S]*?\*\//g, '');

/** 이 선택자가 들어 있는 규칙마다, 함께 적힌 선택자들. */
function partners(name: string, selector: string): string[][] {
  return [...read(name).matchAll(/([^{}]+)\{[^{}]*\}/g)]
    .map((found) => (found[1] ?? '').split(',').map((one) => one.trim()))
    .filter((all) => all.some((one) => one.endsWith(selector)));
}

const shared = (name: string, one: string, other: string) =>
  partners(name, one).some((all) => all.some((each) => each.endsWith(other)));

it.each([
  ['foundation/tablet-1.css', '.foms-tsheet-foot__btn', '.foms-ship-sheet__btn'],
  ['foundation/tablet-2.css', '.foms-ship-sheet__chip', '.foms-ship-sheet__input'],
  ['foundation/tablet-3.css', '#erp-filters-form .form-select', '#erp-filters-form .btn-outline-secondary'],
  ['foundation/tablet-gallery-1.css', '.foms-drawing-gallery-chip', '.foms-drawing-gallery-status'],
  ['foundation/tablet-gallery-1.css', '.foms-drawing-gallery-chip', '.erp-as-dashboard .foms-as-compare-dday'],
  ['foundation/tablet-gallery-3.css', '.foms-drawing-sheet__order-link::after', 'a.foms-as-compare-card__id::after'],
  ['foundation/tablet-construction-2.css', '.foms-cwork-chip', '.foms-cwork-sheet-chip'],
  ['foundation/tablet-construction-2.css', '.foms-cwork-timeline', '.foms-cwork-confirm'],
  ['erp-pro/queues-1.css', '.erp-measurement-mobile-list__count', '.erp-as-mobile-controls__count'],
  ['erp-pro/queues-1.css', '.erp-measurement-mobile-filters__open', '.erp-as-mobile-controls__open'],
])('함께 쓰는 모양은 한 규칙에 적혀 있다 (%s %s)', (name, one, other) => {
  expect(shared(name, one, other)).toBe(true);
});

it('왼쪽 줄 모양은 두 묶음에 모두 실린다', () => {
  for (const [bundle, own] of [['tablet-screens.css', 'tablet-rail.css'], ['phone-split.css', 'split-view.css']]) {
    const text = read(bundle ?? '');
    const common = text.indexOf('foundation/side-tabs.css');
    expect(common).toBeGreaterThan(-1);
    expect(common).toBeLessThan(text.indexOf(`foundation/${own}`));
  }
  expect(shared('foundation/side-tabs.css', '.foms-tablet-rail__item', '.foms-split-side-tab__item')).toBe(true);
});

it('넓은 화면에서 휴대폰 조각을 숨기는 규칙은 하나다', () => {
  const hides = (name: string) =>
    /\(pointer: none\)\) \{\s*body\.erp-mobile-v2-layout \.foms-mobile-v2-dashboard,[^{}]*\{\s*display: none/.test(read(name));
  expect(hides('foundation/phone-only.css')).toBe(true);
  expect(hides('foundation/shell.css')).toBe(false);
});
