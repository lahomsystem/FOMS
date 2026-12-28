/** 주문서 시작 파일이 두 번 돌 때: 옛 스크립트를 같은 차례로 두 번 돌린 것과 문서 · 창에 거는 듣기가 같은지 본다. */

import { afterEach, describe, expect, it, vi } from 'vitest';
import autosave from '../../../static/js/orders/erp-order-autosave.js?raw';
import cohort from '../../../static/js/orders/erp-order-cohort.js?raw';
import inline from '../../../static/js/foms/inline-edit.js?raw';
import preview from '../../../static/js/orders/estimate-preview.js?raw';
import columns from '../../../static/js/orders/estimate-table-columns.js?raw';
import dateMulti from '../../../static/js/orders/erp-date-multi.js?raw';
import discounts from '../../../static/js/orders/erp-discount-items.js?raw';
import nameChips from '../../../static/js/orders/erp-name-chips.js?raw';
import sendTrace from '../../../static/js/orders/erp-send-trace.js?raw';
import calc from '../../../static/js/orders/erp-spec-calc.js?raw';
import picker from '../../../static/js/orders/erp-spec-picker.js?raw';
import master from '../../../static/js/orders/erp-items-master-detail.js?raw';
import wdc from '../../../static/js/orders/erp-wdc-split.js?raw';
import asDrawing from '../../../static/js/orders/erp-as-drawing-panel.js?raw';
import asReceive from '../../../static/js/orders/as-receive-draft.js?raw';
import asRounds from '../../../static/js/orders/erp-order-as-rounds.js?raw';
import constructionDone from '../../../static/js/orders/erp-item-construction-done.js?raw';
import constructionOnly from '../../../static/js/orders/erp-construction-only.js?raw';
import measureDone from '../../../static/js/orders/erp-measure-done.js?raw';
import pushConfirm from '../../../static/js/orders/erp-channel-push-confirm.js?raw';
import sameCustomer from '../../../static/js/orders/erp-same-customer-notice.js?raw';
import shared from '../../../static/js/orders/erp-order-shared.js?raw';

const BEFORE_SHARED = { cohort, pushConfirm, sendTrace, discounts, nameChips, asReceive, dateMulti, asRounds };
const AFTER_SHARED = {
  sameCustomer, asDrawing, constructionOnly, measureDone, constructionDone, master, autosave, wdc, picker, calc, inline, preview, columns,
};

const bound: { target: EventTarget; type: string; listener: EventListenerOrEventListenerObject; options?: boolean | AddEventListenerOptions }[] = [];
const before = new Set(Object.getOwnPropertyNames(window));

function watch(): void {
  for (const target of [document, window] as EventTarget[]) {
    const real = target.addEventListener.bind(target);
    vi.spyOn(target, 'addEventListener').mockImplementation((type, listener, options) => {
      if (listener) bound.push({ target, type, listener, options });
      real(type, listener, options);
    });
  }
  vi.stubGlobal('fetch', async () => new Response('{}'));
  Reflect.set(window, 'ERP_SPEC_PICKER_ENABLED', true);
}

function clean(): void {
  for (const { target, type, listener, options } of bound) target.removeEventListener(type, listener, options);
  bound.length = 0;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  for (const name of Object.getOwnPropertyNames(window)) if (!before.has(name)) Reflect.deleteProperty(window, name);
}

const names = (from: number): string[] => bound.slice(from).map(({ target, type }) => `${target === document ? 'document' : 'window'}:${type}`).sort();

function runOld(first: boolean): void {
  for (const script of Object.values(BEFORE_SHARED)) (0, eval)(`(function(){${script}\n}).call(window)`);
  // 옛 주문서 스크립트는 맨 위에 let 이 있어 두 번째에는 문법 오류로 아무것도 하지 않는다.
  if (first) (0, eval)(shared);
  for (const script of Object.values(AFTER_SHARED)) (0, eval)(`(function(){${script}\n}).call(window)`);
}

async function runNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/order_edit/main');
}

afterEach(clean);

const SWAPPED = 'document:foms:main-content-swapped';

describe('주문서 시작 파일이 두 번 돌 때', () => {
  it('처음에는 옛것과 같은 듣기를 걸고, 다시 돌면 더 걸지 않는다', async () => {
    watch();
    runOld(true);
    const oldFirst = names(0);
    let from = bound.length;
    runOld(false);
    const oldSecond = names(from);
    clean();

    watch();
    await runNew();
    const newFirst = names(0);
    from = bound.length;
    await runNew();
    // 인감 그림이 깨졌을 때 감추는 일은 옛 화면에서 그림 태그의 onerror 가 했다.
    expect(newFirst).toContain('document:error');
    // 도면 탭의 단추는 옛 화면에서 태그의 onclick 이 이었다. 주문을 갈아 끼울 때마다 새 탭에 다시 잇는다.
    expect(newFirst.filter((name) => name === SWAPPED)).toHaveLength(oldFirst.filter((name) => name === SWAPPED).length + 1);
    const last = newFirst.lastIndexOf(SWAPPED);
    // 결제 확인 단추도 옛 화면에서 태그의 onclick 이 이었다. 문서에 한 번 걸어 두면 주문을 갈아 끼워도 눌린다.
    const click = newFirst.indexOf('document:click');
    expect(click).toBeGreaterThan(-1);
    expect(newFirst.filter((name, at) => name !== 'document:error' && at !== last && at !== click)).toEqual(oldFirst);
    // 옛것은 견적서의 창 너비 듣기를 돌 때마다 하나씩 더 걸어 그림을 여러 번 떴다. 새것은 하나만 둔다.
    expect(oldSecond).toEqual(['window:resize']);
    // 같은 함수를 다시 거는 것이라 겹치지 않고, 이미 다 실린 문서에서는 불리지 않는다.
    expect(names(from)).toEqual(['document:DOMContentLoaded']);
  });

  it('AS 접수 창이 새것으로 바뀌어도 페이지를 벗어날 때의 저장은 하나만 건다', async () => {
    const modal = (): void => { document.body.innerHTML = '<div id="asReceiveModal" class="modal"></div>'; };
    const leaving = (from: number): number => names(from).filter((name) => name === 'window:pagehide').length;
    watch();
    modal();
    runOld(true);
    const from = bound.length;
    modal();
    runOld(false);
    // 옛것은 창이 바뀔 때마다 하나씩 더 걸어, 떠난 화면의 창까지 붙들고 있었다.
    expect(leaving(0)).toBe(leaving(from) + 1);
    expect(leaving(from)).toBe(1);
    clean();

    watch();
    modal();
    await runNew();
    modal();
    await runNew();
    expect(leaving(0)).toBe(1);
    document.body.innerHTML = '';
  });
});
