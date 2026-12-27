/** 옛 코드로 보던 탭에 새 실측 화면이 들어오면, 칸 하나를 두 스크립트가 고치지 않도록 화면을 한 번 새로 읽는지 본다. */

import { readFileSync } from 'node:fs';
import { expect, it, onTestFinished, vi } from 'vitest';

it.each([
  ['표가 있는 화면', '<table class="measurement-table"><tbody></tbody></table>'],
  ['표가 없는 가로 태블릿 화면', ''],
])('%s: 옛 스크립트가 남은 탭이면 시작하지 않고 새로 읽는다', async (_, table) => {
  vi.resetModules();
  Reflect.deleteProperty(window, '__FOMS_MEAS_DASHBOARD_BOUND');
  Reflect.deleteProperty(window, 'MeasurementDashboardApi');
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  onTestFinished(() => { reload.mockRestore(); document.body.innerHTML = ''; });
  document.body.innerHTML = `<div class="erp-pro erp-measurement-dashboard">${table}</div>`;
  for (const name of ['manager-rows', 'dashboard']) new Function(readFileSync(`static/js/measurement/${name}.js`, 'utf8'))();
  document.body.innerHTML = '<div class="erp-pro erp-measurement-dashboard"></div>';
  await import('../../../frontend/measure/main');
  expect(reload).toHaveBeenCalledTimes(1);
  expect((document.body.firstElementChild as HTMLElement).dataset.started).toBeUndefined();
});
