import { describe, expect, it } from 'vitest';

import { board, card, row, table } from './pieces';
import { cut, expectSame, json, page } from './support';

const SAVE = 'POST /api/update_order_field';
const PENDING = 'tr .as-pending-btn';
const both = (more = {}) => board(table(row(more)) + card(more));
const pending = { as_pending: true, status: 'AS_RECEIVED', status_label: 'AS 접수' };
const answers = [
  ['거절', json({ success: false, message: '권한이 없습니다.' }, 403)],
  ['까닭 없는 거절', json({ success: false })],
  ['로그인 화면', page(200)],
  ['끊김', cut],
] as const;

describe('미결 표시', () => {
  it('누르면 먼저 바꾸고 저장한다', async () => {
    const { log } = await expectSame({ html: both(), answers: { [SAVE]: json({ success: true, ...pending }) } }, async ({ keep, settle }) => {
      document.querySelector<HTMLElement>(PENDING)?.click();
      keep();
      await settle();
    });
    expect(JSON.stringify(log)).toContain('미결로 표시했습니다');
  });

  it('카드에서 눌러도 표가 따라 바뀐다', async () => {
    await expectSame({ html: both(), answers: { [SAVE]: json({ success: true, ...pending }) } }, ({ press }) => press('.erp-as-mobile-card .as-pending-btn'));
  });

  it.each([['', 'AS_RECEIVED', 'AS 접수'], ['2026-12-12', 'AS_COMPLETED', 'AS 완료']])('완료일이 "%s"일 때 풀면 상태 글이 돌아온다', async (done, status, label) => {
    const answer = json({ success: true, as_pending: false, status, status_label: label });
    const { screens } = await expectSame({ html: both({ pending: true, done }), answers: { [SAVE]: answer } }, async ({ keep, settle }) => {
      document.querySelector<HTMLElement>(PENDING)?.click();
      keep();
      await settle();
    });
    expect(screens[0]).toContain(label);
  });

  it.each(answers)('저장 답이 %s이면 되돌린다', async (_name, answer) => {
    await expectSame({ html: both(), answers: { [SAVE]: answer } }, ({ press }) => press(PENDING));
    await expectSame({ html: both({ pending: true }), answers: { [SAVE]: answer } }, ({ press }) => press(PENDING));
  });

  it.each([true, false])('방문일이 생기면 단추를 넣고 없어지면 뺀다(있던 방문일 %s)', async (had) => {
    const html = both({ visit: had ? '2026-12-16' : '' });
    const { screens } = await expectSame({ html, answers: { [SAVE]: json({ success: true }) } }, ({ put }) => put('tr [data-field="as_visit_date"]', had ? '' : '2026-12-20', 'change'));
    expect(screens[0]?.includes('as-pending-btn')).toBe(!had);
  });
});

describe('도면 확인', () => {
  const tick = ({ press }: { press(selector: string): Promise<void> }) => press('tr .as-blueprint-checkbox');

  it.each([true, false])('확인을 받고 저장한다(이미 표시됨 %s)', async (drawing) => {
    const { log } = await expectSame({ html: board(table(row({ drawing }))), answers: { [SAVE]: json({ success: true, as_blueprint: !drawing }) } }, tick);
    expect(log).toHaveLength(4);
  });

  it('확인 창에서 그만두면 되돌린다', async () => {
    const { log } = await expectSame({ html: both(), confirms: [false] }, tick);
    expect(log).toHaveLength(2);
  });

  it.each(answers)('저장 답이 %s이면 되돌린다', async (_name, answer) => {
    await expectSame({ html: both(), answers: { [SAVE]: answer } }, tick);
  });
});
