import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { settled } from '../support/screen';
import { json, startServer } from '../support/server';
import { build, stepsAt, words } from './rows';

const APPROVE = 'POST /api/orders/9102/quest/approve';

async function press(answer: () => ReturnType<typeof json>) {
  const server = startServer();
  server.on('GET /api/my-tasks', () => json({ success: false, data: null, error: '' }));
  server.on(APPROVE, answer);
  const { askMeasured } = await import('../../../frontend/my_tasks/actions/measured');
  askMeasured(build(stepsAt('measure'), { can_measure: true }), document.body);
  const dialog = document.querySelector<HTMLElement>('[data-mytask-dialog]')!;
  dialog.querySelector<HTMLElement>('[data-mytask-submit]')!.click();
  await settled();
  return { server, dialog };
}

const notice = () => words(document.body);

beforeEach(() => {
  vi.resetModules();
  document.body.innerHTML = '';
  vi.spyOn(console, 'warn').mockImplementation(() => undefined);
});
afterEach(() => { vi.restoreAllMocks(); });

it('실측 완료를 누르면 한 번만 보내고 도면 단계로 넘어갔다고 알린다', async () => {
  const { server } = await press(() => json({ success: true, all_approved: true, next_stage: '도면', missing_team_labels: [] }));
  expect(server.sentTo(APPROVE)).toHaveLength(1);
  expect(notice()).toContain('도면 단계로 넘겼습니다.');
});

it('다른 팀 승인이 남았으면 넘어갔다고 말하지 않는다', async () => {
  await press(() => json({ success: true, all_approved: false, next_stage: null, missing_team_labels: ['CS팀'] }));
  expect(notice()).toContain('실측을 완료했습니다. CS팀 승인까지 끝나면 도면 단계로 넘어갑니다.');
  expect(notice()).not.toContain('도면 단계로 넘겼습니다.');
});

it('거절되면 창을 둔 채 까닭을 적는다', async () => {
  const { dialog } = await press(() => json({ success: false, message: '지정된 담당자만 승인할 수 있습니다.' }, 403));
  expect(words(dialog.querySelector('[data-mytask-error]')!)).toBe('지정된 담당자만 승인할 수 있습니다.');
  expect(dialog.isConnected).toBe(true);
});

it('보류 물음 창을 그냥 닫았으면 창을 둔 채 아무 까닭도 적지 않는다', async () => {
  const { dialog } = await press(() => json({ success: false, message: '넘기지 않고 그대로 두었습니다.', left_as_is: true }, 409));
  expect(words(dialog.querySelector('[data-mytask-error]')!)).toBe('');
  expect(dialog.isConnected).toBe(true);
});
