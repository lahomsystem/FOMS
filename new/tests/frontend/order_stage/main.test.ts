/** 단계를 강제로 바꾸는 창의 시작 파일: 스위치를 켜기 전에 연 탭에서 옛 스크립트가 새 창의 단추를 잡지 않는지 본다. */
import { afterEach, expect, it, vi } from 'vitest';

const PAGE = '<div id="erpStageOverrideModal"><button type="button" id="erp-stage-override-submit">변경</button></div>';

const runMain = async (): Promise<void> => {
  vi.resetModules();
  await import('../../../frontend/order_stage/main');
};
const taken = (): string | null => document.querySelector('#erp-stage-override-submit')!.getAttribute('data-bound');

afterEach(() => {
  document.body.innerHTML = '';
  ['fomsHub', 'FOMS_STAGE_OVERRIDE', '__FOMS_STAGE_OVERRIDE_BOUND'].forEach((name) => Reflect.deleteProperty(window, name));
  vi.restoreAllMocks();
});

it('옛 스크립트가 돌던 탭이면 한 번 새로 읽고, 그 전에는 단추를 맡지 않는다', async () => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  Reflect.set(window, 'FOMS_STAGE_OVERRIDE', { openModal: () => undefined });
  document.body.innerHTML = PAGE;
  await runMain();

  expect([reload.mock.calls.length, taken()]).toEqual([1, null]);
});

it('새 스크립트만 돌던 탭이면 다시 돌아도 새로 읽지 않고 새 창의 단추를 맡는다', async () => {
  const reload = vi.spyOn(window.location, 'reload').mockImplementation(() => undefined);
  for (let screen = 0; screen < 2; screen += 1) {
    document.body.innerHTML = PAGE;
    await runMain();
    expect(taken()).toBe('1');
  }
  expect(reload).not.toHaveBeenCalled();
});
