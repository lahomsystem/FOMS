import { expect, it } from 'vitest';
import { ADD, type Screen, loadScript, ok, sameInBoth } from './sheet-screen';

const ADDED = { id: 50, name: '새 시트', category: 'ETC', unit: '장', models: [], pinned: false, active: true };

/** 이름을 적고 본사 목록에도 넣는다. */
async function addToList(screen: Screen): Promise<void> {
  await screen.click('#card');
  await screen.click('[data-mat-add]');
  await screen.type('[data-pk-free]', ADDED.name);
  screen.need<HTMLInputElement>('[data-pk-tolist]').checked = true;
  await screen.click('[data-pk-ok]');
}

it('목록에 넣는 답을 기다리다 화면을 옮겼다 돌아와도 새 창에서 바로 넣을 수 있다', async () => {
  const stage = { get replies() { return { [ADD]: [new Promise<never>(() => undefined), ok({ material: ADDED })] }; } };
  const seen = await sameInBoth(stage, async (screen) => {
    const fresh = document.body.innerHTML;
    await addToList(screen);
    document.body.innerHTML = fresh;
    await loadScript(screen.side);
    await addToList(screen);
    expect(screen.texts('.mrow .nm')).toContain(ADDED.name);
  });
  expect(seen.sent.filter((one) => one.init.method === 'POST')).toHaveLength(2);
});
