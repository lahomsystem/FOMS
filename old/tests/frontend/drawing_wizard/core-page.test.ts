/** 화면에서 찾아 두는 것과 설정이 옛것과 같은지 본다. */
import { expect, test } from 'vitest';
import { exact } from './mixed-values';
import { openWizard, runOld } from './old-wizard';

const UIS = ['v1', 'v2'] as const;

const idsOf = (found: object): Record<string, unknown> => Object.fromEntries(
  Object.entries(found as Record<string, Element | Element[] | null>).map(([name, one]) => [name, Array.isArray(one) ? one.map((each) => each.id) : one?.id ?? null]),
);

test.each(UIS)('%s 화면에서 옛것과 같은 요소를 찾고, 빠진 것이 없다', async (ui) => {
  const old = await runOld(await openWizard({ ui }), { start: false });
  old.call('cacheDom');
  const before = idsOf(old.get('els'));
  await openWizard({ ui });
  const { els, cacheDom } = await import('../../../frontend/drawing_wizard/core/els');
  expect(els).toEqual({});
  cacheDom();
  expect(idsOf(els)).toEqual(before);
  expect(Object.entries(before).filter(([, id]) => !id)).toEqual([]);
});

test.each(UIS)('%s 화면의 설정과 늘 같은 값이 옛것과 같다', async (ui) => {
  const options = { ui, config: { part_memory: { store: true, follow: false, spread: true } } };
  const old = await runOld(await openWizard(options), { start: false });
  await openWizard(options);
  const { root, ...config } = await import('../../../frontend/drawing_wizard/core/config');
  const { wiz } = await import('../../../frontend/drawing_wizard/core/state');
  const names = [...Object.keys(config), ...Object.keys(wiz)];
  const now: Record<string, unknown> = { ...config, ...wiz };
  expect(names.map((name) => [name, exact(now[name])])).toEqual(names.map((name) => [name, exact(old.get(name))]));
  expect(root).toBe(document.getElementById('dws-root'));
});

test.each(['', '{', 'null', '3'])('설정이 "%s" 로 깨져 있어도 옛것처럼 빈 설정으로 본다', async (text) => {
  const spoil = (): void => { document.getElementById('drawing-wizard-config')!.textContent = text; };
  const page = await openWizard();
  spoil();
  const old = await runOld(page, { start: false });
  await openWizard();
  spoil();
  const { CONFIG, UI } = await import('../../../frontend/drawing_wizard/core/config');
  expect(exact([CONFIG, UI])).toBe(exact([old.get('CONFIG'), old.get('UI')]));
});

test('마법사가 아닌 화면에서 불러와도 오류가 없다', async () => {
  await openWizard();
  document.body.innerHTML = '';
  const config = await import('../../../frontend/drawing_wizard/core/config');
  expect([config.root, config.ORDER_ID, config.CONFIG]).toEqual([null, 0, {}]);
});
