/** 새 묶음 하나로 켰을 때: 그림 판을 못 켜는 화면, 마법사가 없는 화면, 조각 하나가 넘어진 화면까지 본다. */
import { expect, onTestFinished, test, vi } from 'vitest';
import { runNew } from './new-wizard';
import { answered, openWizard, runOld } from './old-wizard';
import { listenersOf } from './listeners';
import { photo, SHEETS } from './wire-kit';

const SEND = { user_id: 7, can_transfer: true, hotfix_stage: false, is_partner: false, can_set_factory: false };
const loaded = { state: { v: 1 as const, sheets: SHEETS() }, measure_photos: [photo('p1')] };

/** Konva 를 받지 못한 화면으로 만든다. */
function withoutKonva(): void {
  const real = Reflect.get(window, 'Konva') as unknown;
  vi.stubGlobal('Konva', undefined);
  onTestFinished(() => { Reflect.set(window, 'Konva', real); });
}

test.each(['v1', 'v2'] as const)('그림 판을 받지 못하면 옛것처럼 알리기만 하고 화면 갈아타기는 된다(%s)', async (ui) => {
  const seen: unknown[] = [], wired: string[][] = [];
  for (const isNew of [false, true]) {
    const page = await openWizard({ ui, loaded, config: { save_send: SEND } });
    const real = Reflect.get(window, 'Konva') as unknown;
    const said = vi.spyOn(console, 'error').mockImplementation(() => undefined);
    withoutKonva();
    const heard = (await listenersOf(() => (isNew ? runNew() : runOld(page, { rest: true })))).filter((one) => !one.startsWith('document'));
    wired.push(heard);
    seen.push([[...document.querySelectorAll('.dws-toast')].map((one) => one.textContent), said.mock.calls, page.server.requests, typeof Reflect.get(window, 'FomsWizardCore')]);
    Reflect.set(window, 'Konva', real);
  }
  expect(seen[1]).toEqual(seen[0]);
  // 옛것은 이 화면에서 열릴 일이 없는 저장 창과 자르기 창에도 듣기를 걸었다. 그것만 빼면 거는 것이 같다.
  const left = wired[1]!.slice();
  const dropped = wired[0]!.filter((one) => { const at = left.indexOf(one); if (at >= 0) left.splice(at, 1); return at < 0; });
  expect(left).toEqual([]);
  expect(dropped.filter((one) => !/^#dws-(savesend|crop|mt-crop)/.test(one))).toEqual(['window · keydown (내려가는 길)', 'window · resize', 'window · scroll (내려가는 길)']);
});

test('마법사가 없는 화면에서는 아무것도 묻지 않고, 빈 종이 만들기만 내놓는다', async () => {
  const page = await openWizard({ loaded });
  page.root.remove();
  await runNew();
  expect(page.server.requests).toEqual([]);
  expect(Object.keys(Reflect.get(window, 'FomsBlankSheet') as object).length).toBeGreaterThan(0);
  expect(Reflect.get(window, 'FomsWizardCore')).toBeUndefined();
});

test('조각 하나가 넘어져도 나머지는 켜지고, 까닭이 콘솔에 남는다', async () => {
  const said = vi.fn();
  await openWizard({ ui: 'v2', loaded, config: { save_send: SEND } });
  vi.spyOn(console, 'error').mockImplementation(said);
  vi.doMock('../../../frontend/drawing_wizard/save/send', () => ({ initSaveSend: () => { throw new Error('넘어짐'); } }));
  onTestFinished(() => { vi.doUnmock('../../../frontend/drawing_wizard/save/send'); });
  await runNew();
  await answered();
  expect(said.mock.calls.map((one) => String(one[1]))).toEqual(['Error: 넘어짐']);
  expect(document.querySelectorAll('#dws-tabbar .dws-tab').length).toBe(2);
});

test('화면을 다 읽기 전에 돌면, 뒤에 실린 알림 스크립트까지 돈 다음에 소켓을 한 번 연다', async () => {
  const opened = vi.fn(() => ({ on: vi.fn() })), bound = vi.fn();
  await openWizard({ loaded });
  const reading = vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
  await runNew();
  vi.stubGlobal('io', opened);
  vi.stubGlobal('FOMSDrawingAlert', { bindSocket: bound });
  expect(opened).not.toHaveBeenCalled();
  document.dispatchEvent(new Event('DOMContentLoaded'));
  expect([opened.mock.calls.length, bound.mock.calls.length]).toEqual([1, 1]);
  document.dispatchEvent(new Event('DOMContentLoaded'));
  expect(opened).toHaveBeenCalledTimes(1);
  reading.mockRestore();
});

test('화면을 다 읽은 뒤에 돌면 기다리지 않고 바로 소켓을 연다', async () => {
  const opened = vi.fn(() => ({ on: vi.fn() })), bound = vi.fn();
  await openWizard({ loaded });
  const reading = vi.spyOn(document, 'readyState', 'get').mockReturnValue('complete');
  vi.stubGlobal('io', opened);
  vi.stubGlobal('FOMSDrawingAlert', { bindSocket: bound });
  await runNew();
  expect([opened.mock.calls.length, bound.mock.calls.length]).toEqual([1, 1]);
  reading.mockRestore();
});
