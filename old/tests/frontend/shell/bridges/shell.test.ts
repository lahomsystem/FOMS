/** 셸 가져오기. */

import { afterEach, expect, it, vi } from 'vitest';
import { shell } from '../../../../frontend/shell/bridges/shell';

afterEach(() => { vi.unstubAllGlobals(); });

it('셸이 없는 화면이면 null 이다', () => {
  expect(shell()).toBeNull();
});

it('셸이 늦게 실리거나 다른 스크립트가 함수를 바꿔도 지금 것을 부른다', async () => {
  const [first, wrapped] = [vi.fn(), vi.fn()];
  expect(shell()).toBeNull();
  const real = { navigateByShell: first };
  vi.stubGlobal('FOMS_ERP_SHELL', real);
  void shell()?.navigateByShell('/erp/a');
  real.navigateByShell = wrapped;

  void shell()?.navigateByShell('/erp/b', { bypassCache: true });

  expect(first.mock.calls).toEqual([['/erp/a']]);
  expect(wrapped.mock.calls).toEqual([['/erp/b', { bypassCache: true }]]);
});
