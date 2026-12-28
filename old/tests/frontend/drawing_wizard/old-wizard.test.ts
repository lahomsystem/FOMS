/** 옛 마법사를 띄우는 도우미가 제대로 도는지 본다. */
import { expect, test, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { answered, API, openWizard, runOld, stageJson } from './old-wizard';

const STATE = {
  v: 1,
  sheets: [{ id: 's1', name: '붙박이장', objects: [{ id: 'o1', type: 'text', x: 100, y: 200, text: '폭 2400', size: 20 }] }],
};

test.each(['v1', 'v2'] as const)('%s 화면에서 옛 마법사가 저장된 도면을 불러와 그린다', async (ui) => {
  const page = await openWizard({ ui, loaded: { state: STATE } });
  const old = await runOld(page);
  expect(page.server.sentTo(`GET ${API}`)).toHaveLength(1);
  expect(old.get<{ sheets: unknown[] }>('state').sheets).toHaveLength(1);
  expect(textOf(page.root, '#dws-customer')).toBe('(CLAUDE-TEST-손님)');
  expect(stageJson()).toContain('폭 2400');
  vi.advanceTimersByTime(100);
  expect(page.brush.drawn.some((line) => line.includes('폭 2400'))).toBe(true);
  expect(need(page.root, '#dws-form')).toBeTruthy();
});

test('안쪽 이름을 꺼내고 바꾸고 부른다', async () => {
  const old = await runOld(await openWizard());
  expect(old.call('clamp', 5, 0, 3)).toBe(3);
  old.set('current', 4);
  expect(old.get('current')).toBe(4);
});

test('켜지 않고도 셈하는 함수를 부른다', async () => {
  const page = await openWizard();
  const old = await runOld(page, { start: false });
  expect(page.server.requests).toEqual([]);
  expect(old.call('num', 7.5, 1)).toBe(7.5);
});

test('다시 띄우면 앞 화면의 것이 남지 않고, 처음 id 도 같다', async () => {
  const first = await runOld(await openWizard());
  const id = first.call('rid', 'x');
  const second = await runOld(await openWizard());
  expect(second.call('rid', 'x')).toBe(id);
  expect(document.querySelectorAll('#dws-root')).toHaveLength(1);
});

test.each(['v1', 'v2'] as const)('%s 화면의 나머지 스크립트까지 모두 싣는다', async (ui) => {
  const factory = { can_set: true, by_sheet: {} };
  const save_send = { user_id: 1, can_transfer: true, hotfix_stage: true, is_partner: false, can_set_factory: true };
  const page = await openWizard({ ui, config: { factory, save_send }, loaded: { state: STATE } });
  const old = await runOld(page, { rest: true });
  await answered();
  expect(old.get<unknown[]>('selectedIds')).toEqual([]);
  expect(window).toHaveProperty('FomsSaveSend');
});
