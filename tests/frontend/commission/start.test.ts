/** 옛 코드로 보던 탭에 새 화면이 들어오면, 단추 하나에 두 스크립트가 움직이지 않도록 화면을 한 번 새로 읽는지 본다. */

import { readFileSync } from 'node:fs';
import { afterEach, expect, it, vi } from 'vitest';

afterEach(() => { vi.restoreAllMocks(); document.body.innerHTML = ''; });

it.each([
  ['수수료 탭', 'js/settlement/commission-core.js', 'data-foms-settlement-commission', () => import('../../../frontend/commission/main')],
  ['내 수수료', 'js/sales_commission/my-commission-drawings.js', 'class="foms-mc"', () => import('../../../frontend/commission/my')],
])('%s: 옛 스크립트가 남은 탭이면 시작하지 않고 새로 읽는다', async (_screen, oldScript, mark, start) => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => {});
  new Function(readFileSync(`static/${oldScript}`, 'utf8'))();
  document.body.innerHTML = `<div ${mark}></div>`;
  await start();
  expect(reload).toHaveBeenCalledTimes(1);
  expect((document.body.firstElementChild as HTMLElement).dataset.started).toBeUndefined();
});
