import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import { find } from './home-scene';
import { click, ok, same, sentOf, type Seen, type Step, wait } from './home-screen';

const ROOT = '[data-foms-prod-home]';
const HOLD = '[data-tablet-sheet-action="production-hold"]';
const BOX = '[data-foms-sheet-confirm]';
const YES = '[data-foms-sheet-confirm-yes]';
const OLD = readFileSync('static/js/production/foms-production-sheet-parts.js', 'utf8').replace(/\r\n/g, '\n');

let fresh = '';
let runAgain: () => unknown = () => undefined;

/** 셸처럼 새로 받은 화면으로 바꾸고 알린다. 새 화면의 스크립트는 아직 받는 중이다. */
const swapScreen: Step = () => {
  const holder = document.createElement('div');
  holder.innerHTML = fresh;
  find(ROOT).replaceWith(holder.firstElementChild as Element);
  for (const name of ['foms:main-content-swapped', 'foms:erp-shell-fragment-swapped']) document.dispatchEvent(new CustomEvent(name));
};
const loadScripts: Step = () => runAgain();

const startNew = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/production_floor/screens/step-confirm');
};

/** 보류 중인 주문이 있는 내 공정 탭. [보류 해제]는 모든 화면이 함께 쓰는 스크립트가 듣고 확인 창을 연다. */
function heldOrders(steps: Step[]): Promise<Seen> {
  runAgain = () => { new Function(OLD)(); };
  return same({
    page: 'steps-lead', scripts: ['foms/tablet-domain-sheets.js', 'sheet-parts'], answers: [ok({})], steps,
    swap: { 'sheet-parts': async () => { runAgain = startNew; await startNew(); } },
    before: () => {
      document.querySelectorAll(HOLD).forEach((button) => button.setAttribute('data-hold-active', '1'));
      fresh = find(ROOT).outerHTML;
    },
  });
}

describe('셸이 화면을 갈아 끼운 뒤의 확인 창', () => {
  it('새 스크립트가 돌기 전에 연 창도 돌고 나면 눌린다', async () => {
    const seen = await heldOrders([swapScreen, click(HOLD), loadScripts, wait(500), click(YES)]);
    expect(sentOf(seen)).toEqual([['POST', '/api/orders/14/production/hold', { active: false, reason: '' }]]);
    expect(find(BOX).hidden).toBe(true);
  });

  it('앞 화면에서 창을 연 채 떠났어도 새 화면의 창이 열리고 눌린다', async () => {
    const seen = await heldOrders([click(HOLD), swapScreen, loadScripts, click(HOLD), wait(500), click(YES)]);
    expect(sentOf(seen)).toHaveLength(1);
    expect(find(BOX).hidden).toBe(true);
  });
});
