/** 달력의 칸 색 기준을 고치는 시트. */

import { expect, onTestFinished, test, vi } from 'vitest';
import { cut, json } from '../../support/server';
import { need, press, settled, textOf } from '../../support/screen';
import { COLORS, COLORS_SHEET, MONTH, SAVE_COLORS, openTower, swapped } from './tower-screen';

const OPEN = '[data-foms-colors-open]';
const ERROR = '[data-foms-colors-error]';
const YELLOW = '[name="yellow_from"]';
const PINK = '[name="pink_from"]';

async function openColors() {
  const screen = await openTower();
  await press(screen.root, OPEN);
  return screen;
}

async function save(root: HTMLElement, yellow: string, pink: string): Promise<void> {
  need<HTMLInputElement>(root, YELLOW).value = yellow;
  need<HTMLInputElement>(root, PINK).value = pink;
  await press(root, '.foms-tower__colors-save');
}

test('톱니를 누르면 지금 기준을 채워 연다', async () => {
  const { root, server } = await openColors();
  expect(server.sentTo(COLORS)).toHaveLength(1);
  expect(need(root, COLORS_SHEET).hidden).toBe(false);
  expect(document.body.classList.contains('foms-tower-sheet-open')).toBe(true);
  expect(need<HTMLInputElement>(root, YELLOW).value).toBe('500');
  expect(need<HTMLInputElement>(root, PINK).value).toBe('');
  expect(need<HTMLInputElement>(root, '[name="enabled"]').checked).toBe(true);
  expect(document.activeElement).toBe(need(root, YELLOW));
});

test('저장하면 시트를 닫고 보던 달을 다시 받는다', async () => {
  const { root, server } = await openColors();
  server.on(SAVE_COLORS, () => json({ success: true, data: { version: 8 } }));
  await save(root, '1,000', '');

  expect(server.sentTo(SAVE_COLORS).map(({ body }) => body)).toEqual([
    { enabled: true, yellow_from: 1000, pink_from: null, settings_version: 7 },
  ]);
  expect(need(root, COLORS_SHEET).hidden).toBe(true);
  expect(document.body.classList.contains('foms-tower-sheet-open')).toBe(false);
  expect(server.sentTo(MONTH).map(({ query }) => query)).toEqual([{ month: '2026-06' }]);
  expect(need<HTMLButtonElement>(root, '.foms-tower__colors-save').disabled).toBe(false);
});

test('저장 요청에 위조 방지 값을 싣는다', async () => {
  const { root, server } = await openColors();
  server.on(SAVE_COLORS, () => json({ success: true, data: { version: 8 } }));
  vi.stubGlobal('fomsCsrfToken', () => 'token-1');
  const sent = vi.spyOn(window, 'fetch');
  await save(root, '100', '200');
  expect(sent.mock.calls[0]![1]!.headers).toEqual({
    'Content-Type': 'application/json', 'X-Requested-With': 'fetch', 'X-CSRF-Token': 'token-1',
  });
});

test.each([
  ['많이', '', '기준은 0 이상의 숫자로 넣어 주세요.'],
  ['-1', '', '기준은 0 이상의 숫자로 넣어 주세요.'],
  ['500', '500', '분홍 기준은 노랑 기준보다 커야 해요.'],
])('노랑 %s · 분홍 %s 이면 보내지 않고 까닭을 알린다', async (yellow, pink, message) => {
  const { root, server } = await openColors();
  await save(root, yellow, pink);
  expect(textOf(root, ERROR)).toBe(message);
  expect(need(root, ERROR).hidden).toBe(false);
  expect(server.sentTo(SAVE_COLORS)).toEqual([]);
});

test('다른 사람이 먼저 바꿨으면 새 값을 채우고, 다시 저장할 때 새 번호로 보낸다', async () => {
  const { root, server } = await openColors();
  server.on(SAVE_COLORS, () => json({ success: false }, 409));
  server.on(COLORS, () => json({ success: true, data: { version: 9, colors: { yellow_from: 300, pink_from: 900, enabled: false } } }));
  await save(root, '100', '200');
  expect(textOf(root, ERROR)).toBe('다른 사람이 먼저 바꿨어요. 새로 불러왔어요.');
  expect(need<HTMLInputElement>(root, YELLOW).value).toBe('300');

  await press(root, '.foms-tower__colors-save');
  expect(server.sentTo(SAVE_COLORS)[1]!.body).toEqual({ enabled: false, yellow_from: 300, pink_from: 900, settings_version: 9 });
});

test.each([
  ['서버가 까닭을 알려 주면 그 글을', json({ success: false, error: '권한이 없습니다.' }, 403), '권한이 없습니다.'],
  ['까닭이 없으면 정해 둔 글을', json({ success: false }, 500), '저장하지 못했어요.'],
  ['연결이 끊기면 연결을 확인하라는 글을', cut, '저장하지 못했어요. 연결을 확인해 주세요.'],
])('%s 보여 주고 시트를 열어 둔다', async (_name, answer, message) => {
  const { root, server } = await openColors();
  server.on(SAVE_COLORS, () => answer);
  await save(root, '100', '200');
  expect(textOf(root, ERROR)).toBe(message);
  expect(need(root, COLORS_SHEET).hidden).toBe(false);
  expect(need<HTMLButtonElement>(root, '.foms-tower__colors-save').disabled).toBe(false);
  expect(server.sentTo(MONTH)).toEqual([]);
});

test.each([['닫기', false], ['Esc', true]])('%s를 누르면 저장하지 않고 톱니로 돌아간다', async (_name, byKey) => {
  const { root, server } = await openColors();
  if (byKey) document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));
  else await press(root, '[data-foms-colors-close]');
  expect(need(root, COLORS_SHEET).hidden).toBe(true);
  expect(document.activeElement).toBe(need(root, OPEN));
  expect(server.sentTo(SAVE_COLORS)).toEqual([]);
});

test('기준을 받지 못하면 까닭을 알리고, 다시 열면 다시 받는다', async () => {
  const { root, server } = await openTower();
  server.on(COLORS, () => json({ success: false }, 500));
  await press(root, OPEN);
  expect(textOf(root, ERROR)).toBe('기준을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.');
  expect(need(root, COLORS_SHEET).hidden).toBe(false);

  server.on(COLORS, () => json({ success: true, data: { version: 7, colors: { yellow_from: 500 } } }));
  await press(root, OPEN);
  expect(textOf(root, ERROR)).toBe('');
  expect(need<HTMLInputElement>(root, YELLOW).value).toBe('500');
});

test('화면을 여러 번 갈아 끼워도 기준을 한 번만 받는다', async () => {
  const { root, server } = await openTower();
  swapped();
  await press(root, OPEN);
  await settled();
  expect(server.sentTo(COLORS)).toHaveLength(1);
});

test('옛 스크립트가 듣고 있으면 물러나, 저장이 두 번 나가지 않는다', async () => {
  const { root, server } = await openColors();
  Object.assign(window, { __FOMS_TOWER_COLORS_BOUND: true });
  onTestFinished(() => { Reflect.deleteProperty(window, '__FOMS_TOWER_COLORS_BOUND'); });
  root.addEventListener('submit', (event) => event.preventDefault());
  await save(root, '100', '200');
  expect(server.sentTo(SAVE_COLORS)).toEqual([]);
});
