import { afterEach, expect, it, vi } from 'vitest';
import { press } from '../support/screen';
import { json, startServer } from '../support/server';
import { LOGOS, SAVE, screenWith } from './scenes';

afterEach(() => { document.body.innerHTML = ''; });

/** 셸은 화면을 갈아 끼울 때마다 스크립트를 처음부터 다시 돌린다. */
async function runMain(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/ship_setup/main');
}

it('같은 화면에서 스크립트가 두 번 돌아도 저장은 한 번 나가고, 새 화면에서는 다시 켜진다', async () => {
  const server = startServer();
  server.on(`GET ${LOGOS}`, () => json({ success: true, data: { items: [] } }));
  server.on(SAVE, () => json({ success: true, data: { version: 8 } }));
  document.body.innerHTML = screenWith();
  await runMain();
  await runMain();
  await press(document, '#btn-save-settings');
  expect(server.sentTo(SAVE)).toHaveLength(1);

  document.body.innerHTML = screenWith();
  await runMain();
  await press(document, '#btn-save-settings');
  expect(server.sentTo(SAVE)).toHaveLength(2);
  expect(server.sentTo(`GET ${LOGOS}`)).toHaveLength(2);
});

it('출고 설정 화면이 아니면 아무것도 하지 않는다', async () => {
  const server = startServer();
  document.body.innerHTML = '<main>다른 화면</main>';
  await runMain();
  expect(server.requests).toEqual([]);
});
