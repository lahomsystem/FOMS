import { beforeEach, describe, expect, it, vi } from 'vitest';
import type { Server } from '../../support/server';
import { cut, json, page } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { sameAsOld, useHandClock } from '../watched';

useHandClock();

type Start = (root: HTMLElement) => void;
let startFocusMark: Start;
let startChangeAlert: Start;

/** 움직임을 줄여 달라고 해 둔 기기인지. */
let calm = false;

beforeEach(async () => {
  // 짚어 준 주문은 탭이 닫힐 때까지 기억하므로, 탭을 새로 연 것처럼 새 코드를 처음부터 읽는다.
  vi.resetModules();
  ({ startFocusMark } = await import('../../../../frontend/ship_board/board/focus-mark'));
  ({ startChangeAlert } = await import('../../../../frontend/ship_board/change-alert/alert'));
  calm = false;
  window.history.replaceState(null, '', '/erp/shipment');
  vi.spyOn(window, 'matchMedia').mockImplementation(() => ({ matches: calm }) as MediaQueryList);
  // 시험 문서는 자리를 재지 않는다. hidden 안에 든 것만 안 보이는 것으로 친다.
  vi.spyOn(Element.prototype, 'getClientRects').mockImplementation(function rects(this: Element) {
    return (this.closest('[hidden]') ? [] : [{}]) as unknown as DOMRectList;
  });
});

const marker = (id: number, slot = true): string => `<div data-shipment-change data-order-id="${id}">바뀜
  <button class="js-shipment-change-ack" data-order-id="${id}"><i>확인</i></button>${slot ? '<span class="erp-ship-change__msg">앞 글</span>' : ''}</div>`;

const chip = (id: number, where = 'shipment-row-'): string => `<a href="#${where}${id}" data-shipment-change-chip data-order-id="${id}"><b>${id}</b></a>`;

const markup = ({ count = '2', slot = true, banner = true } = {}): string => `<div class="erp-dashboard-shipment">
  ${banner ? `<div data-shipment-change-banner><span data-shipment-change-count>${count}</span>건
    ${chip(1)}${chip(1, 'shipment-tgrid-row-')}${chip(2)}${chip(9, 'no-row-')}<a href="/other" data-shipment-change-chip data-order-id="8">8</a></div>` : ''}
  <div data-ship-rmk><div data-rmk-row data-order="33">재시공</div></div>
  <table id="shipment-dashboard-table"><tbody>
    <tr id="shipment-row-1" data-order-id="1"><td>${marker(1, slot)}</td></tr><tr id="shipment-row-2" data-order-id="2"><td>${marker(2)}</td></tr>
    <tr id="shipment-row-33" data-order-id="33"><td>셋</td></tr></tbody></table>
  <table id="foms-tablet-ship-grid" hidden><tbody><tr id="shipment-tgrid-row-1" data-order-id="1"><td>${marker(1)}</td></tr></tbody></table>
  <div id="phone"><div id="d1" data-ship-ph-row="5" data-ship-ph-sheet="/s?date=2026-12-15"></div><div id="d2" data-ship-ph-row="5" data-ship-ph-sheet="/s?date=2026-12-16"></div></div>
  <div class="erp-shipment-mobile-v2"><article id="card" class="queue-card" data-order-id="6"></article></div>
  <p id="blank">빈 자리</p></div>`;

function run(act: (watch: Watch) => Promise<void>, more: { markup?: string; answers?: (server: Server) => void } = {}): Promise<Seen> {
  return sameAsOld({
    markup: markup(),
    oldScripts: ['static/js/shipment/shipment-focus-mark.js', 'static/js/shipment/shipment-change-alert.js'],
    start: (root) => { startFocusMark(root); startChangeAlert(root); },
    act,
    ...more,
  });
}

const ACK = '#shipment-row-1 .js-shipment-change-ack i';
const ROUTE = 'POST /api/orders/1/shipment/change-ack';

describe('확인 단추', () => {
  it.each([
    ['하나 줄어듦', '2', -1, '1'], ['이미 확인함', '2', 0, '2'], ['값이 없음', '2', undefined, '2'], ['글자로 옴', '2', '-1', '2'],
    ['남은 것이 없음', '1', -1, null], ['수를 못 읽음', '몇', 0, null],
  ])('그 주문의 표시를 모두 지우고 띠의 수를 고친다: %s', async (_, count, hint, left) => {
    const seen = await run((watch) => watch.press(ACK), {
      markup: markup({ count }),
      answers: (server) => server.on(ROUTE, () => json({ success: true, banner_count_hint: hint })),
    });
    expect(seen.requests).toMatchObject([{ body: {} }]);
    expect(seen.html).not.toMatch(/data-shipment-change="" data-order-id="1"|chip="" data-order-id="1"/);
    expect(seen.html).toContain('data-shipment-change="" data-order-id="2"');
    expect(/change-count="">([^<]*)/.exec(seen.html)?.[1] ?? null).toBe(left);
  });

  it('띠가 없어도 표시를 지운다', async () => {
    const seen = await run((watch) => watch.press(ACK), {
      markup: markup({ banner: false }), answers: (server) => server.on(ROUTE, () => json({ success: true, banner_count_hint: -1 })),
    });
    expect(seen.html).not.toContain('data-shipment-change="" data-order-id="1"');
  });

  const FAILURES: [string, () => ReturnType<typeof json>, string][] = [
    ['까닭', () => json({ success: false, error: '권한이 없어요', message: '딴 글' }, 403), '권한이 없어요'],
    ['안내 글', () => json({ success: false, message: '잠겼어요' }, 409), '잠겼어요'],
    ['까닭 없음', () => json({}), '확인 처리 실패'],
    ['오류 화면', () => page(500), 'HTTP 500'],
    ['로그인 화면', () => page(200), '서버 응답 형식 오류'],
    ['null', () => json(null), '서버 응답 형식 오류'],
    ['null 오류', () => json(null, 502), 'HTTP 502'],
    ['끊김', () => cut, '네트워크 오류'],
  ];

  it.each(FAILURES)('못 하면 까닭을 적고 다시 누를 수 있다: %s', async (_, reply, text) => {
    const seen = await run(async (watch) => { await watch.press(ACK); await watch.press(ACK); }, { answers: (server) => server.on(ROUTE, reply) });
    expect(seen.requests).toHaveLength(2);
    expect(seen.html).toContain(`msg">확인 실패: ${text}<`);
    expect(seen.html).not.toContain('disabled');
  });

  it('적을 자리가 없으면 알림 창을 띄운다', async () => {
    const seen = await run((watch) => watch.press(ACK), { markup: markup({ slot: false }), answers: (server) => server.on(ROUTE, () => page(500)) });
    expect(seen.calls.slice(-1)).toEqual([['alert', '확인 실패: HTTP 500']]);
  });
});

describe('알림 띠의 주문', () => {
  const press = (selector: string) => async (watch: Watch): Promise<void> => {
    const click = new MouseEvent('click', { bubbles: true, cancelable: true });
    await watch.step(() => watch.find(selector).dispatchEvent(click));
    watch.note('누름', click.defaultPrevented, window.location.hash);
    window.history.replaceState(null, '', '/erp/shipment');
    await watch.wait(1900);
  };

  it.each([[false, 'smooth'], [true, 'auto']])('누르면 그 줄로 가서 잠깐 깜빡인다 (움직임 줄임 %s)', async (still, behavior) => {
    calm = still;
    const seen = await run(press('[href="#shipment-row-1"] b'));
    expect(seen.calls).toEqual([['scroll', 'shipment-row-1', { behavior, block: 'center' }], ['누름', true, '#shipment-row-1']]);
    expect(seen.steps.map((step) => step.includes('erp-ship-change-flash'))).toEqual([false, !still, false]);
  });

  it('이어 누르면 나중 줄만 깜빡인다', async () => {
    const seen = await run(async (watch) => {
      await watch.press('[href="#shipment-row-1"]');
      await watch.wait(1000);
      await watch.press('[href="#shipment-row-2"]');
      await watch.wait(1000);
      window.history.replaceState(null, '', '/erp/shipment');
      await watch.wait(1000);
    });
    expect(seen.steps.map((step) => /id="shipment-row-(\d)"[^>]*class="erp-ship-change-flash"/.exec(step)?.[1])).toEqual([undefined, '1', '1', '2', '2', undefined]);
  });

  it.each(['[href="#no-row-9"]', '[href="/other"]'])('줄이 없으면 링크에 맡긴다: %s', async (selector) => {
    const seen = await run(press(selector));
    expect(seen.calls.filter(([name]) => name === 'scroll')).toEqual([]);
    expect(seen.calls[0]?.[1]).toBe(false);
  });
});

describe('주소가 가리키는 주문', () => {
  const open = async (address: string): Promise<Seen> => {
    window.history.replaceState(null, '', address);
    return run(async (watch) => { await watch.wait(350); await watch.wait(100); await watch.wait(1900); });
  };
  const went = (seen: Seen): unknown[] => seen.calls.map(([, where]) => where);

  it.each([
    ['?focus_order=2', 'shipment-row-2'], ['?focus_order=%232', 'shipment-row-2'], ['?focus_order=5', 'd1'],
    ['?focus_order=5&date=2026-12-16', 'd2'], ['?focus_order=5&date=2026-12-30', 'd1'], ['?focus_order=6', 'card'],
    ['?focus_order=33', 'shipment-row-33'], ['?focus_order=2&remake=1', 'shipment-row-2'],
  ])('잠시 뒤 그 줄로 가고 테두리를 남긴다: %s', async (query, row) => {
    const seen = await open(`/erp/shipment${query}`);
    expect(went(seen)).toEqual([row]);
    expect(seen.steps.map((step) => step.includes('erp-ship-focus-mark'))).toEqual([false, false, true, true]);
    expect(seen.steps.map((step) => step.includes('erp-ship-change-flash'))).toEqual([false, false, true, false]);
  });

  it.each([[false, 'smooth'], [true, 'auto']])('재시공 알림은 맨 위 재시공 묶음으로 간다 (움직임 줄임 %s)', async (still, behavior) => {
    calm = still;
    const seen = await open('/erp/shipment?focus_order=33&remake=1');
    expect(seen.calls).toMatchObject([['scroll', expect.stringContaining('data-rmk-row'), { behavior }]]);
    expect(seen.html).toMatch(/data-rmk-row="" data-order="33" class="erp-ship-focus-mark"/);
  });

  it.each(['', '?focus_order=', '?focus_order=abc', '?focus_order=77'])('없는 주문이면 가만히 있는다: "%s"', async (query) => {
    const seen = await open(`/erp/shipment${query}`);
    expect(seen.calls).toEqual([]);
    expect(seen.html).not.toContain('erp-ship-focus-mark');
  });

  it.each([['#shipment-row-2', true], ['#shipment-tgrid-row-1', true], ['#card', false], ['#nothing', false], ['#', false]])('줄 이름이 적혀 있으면 깜빡인다: %s', async (hash, flashed) => {
    const seen = await open(`/erp/shipment${hash}`);
    expect(seen.steps.map((step) => step.includes('erp-ship-change-flash'))).toEqual([flashed, flashed, flashed, false]);
  });

  it('움직임을 줄인 기기에서는 줄 이름이 있어도 깜빡이지 않는다', async () => {
    calm = true;
    expect((await open('/erp/shipment#shipment-row-2')).steps.join('')).not.toContain('erp-ship-change-flash');
  });

  it('같은 탭에서 다시 연 화면은 짚지 않는다', async () => {
    let isNew = false;
    window.history.replaceState(null, '', '/erp/shipment?focus_order=2#shipment-row-2');
    const seen = await sameAsOld({
      markup: markup(),
      oldScripts: ['static/js/shipment/shipment-focus-mark.js', 'static/js/shipment/shipment-change-alert.js'],
      start: (root) => { isNew = true; startFocusMark(root); startChangeAlert(root); },
      act: async (watch) => {
        await watch.wait(2500);
        const again = document.createElement('div');
        again.innerHTML = markup();
        watch.root.replaceWith(again.firstElementChild as HTMLElement);
        document.dispatchEvent(new Event('foms:main-content-swapped'));
        document.dispatchEvent(new Event('foms:erp-shell-fragment-swapped'));
        if (isNew) startChangeAlert(document.body.firstElementChild as HTMLElement);
        await watch.wait(500);
      },
    });
    expect(went(seen)).toEqual(['shipment-row-2']);
    expect(seen.html).not.toMatch(/erp-ship-focus-mark|erp-ship-change-flash/);
  });
});

describe('줄 테두리', () => {
  it('다른 줄을 누르면 지워지고, 빈 자리나 그 줄을 누르면 남는다', async () => {
    window.history.replaceState(null, '', '/erp/shipment?focus_order=2');
    const seen = await run(async (watch) => {
      await watch.wait(450);
      for (const place of ['#blank', '#shipment-row-2 td', '#d1']) await watch.press(place);
    });
    expect(seen.steps.map((step) => step.includes('erp-ship-focus-mark'))).toEqual([false, true, true, true, false]);
  });
});
