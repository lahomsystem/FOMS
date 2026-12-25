import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cut, expectSame, json, page } from './support';

const LINK = 'POST /api/orders/7/as/schedule-link';
const FIELD = 'POST /api/update_order_field';
const button = (hook: string, state = 'ref_moved', date = '2026-12-20', id = '7'): string => `<button type="button" class="erp-as-drift-action ${hook}"
  data-as-order-id="${id}" data-ref-current-date="${date}" data-drift-state="${state}">${hook}</button>`;
const screen = (one: string, visit = '2026-12-16'): string => board(table(row({ visit, timeline: one })));
const saved = json({ success: true });

describe('기준 일정이 바뀌었다는 줄', () => {
  it.each(['ref_moved', 'both_moved'])('새 일정으로 맞춘다(%s)', async (state) => {
    const { log } = await expectSame({ html: screen(button('js-as-drift-relink', state)), answers: { [FIELD]: saved, [LINK]: saved } },
      ({ press }) => press('.js-as-drift-relink'));
    expect(log.slice(-2, -1)[0]).toContainEqual({ action: 'relink' });
    expect(log.slice(-1)[0]).toContain('주소 옮김');
  });

  it('방문일이 이미 새 날짜면 이은 것만 고친다', async () => {
    const { log } = await expectSame({ html: screen(button('js-as-drift-relink'), '2026-12-20'), answers: { [FIELD]: saved, [LINK]: saved } },
      ({ press }) => press('.js-as-drift-relink'));
    expect(log).toHaveLength(3);
  });

  it('덮어쓰지 않겠다고 하면 그대로 둔다', async () => {
    const { log } = await expectSame({ html: screen(button('js-as-drift-relink', 'both_moved')), confirms: [false] }, ({ press }) => press('.js-as-drift-relink'));
    expect(log).toHaveLength(2);
  });

  it.each([
    ['새 날짜를 모름', screen(button('js-as-drift-relink', 'ref_moved', ''))],
    ['방문일 칸이 없음', board(button('js-as-drift-relink'))],
    ['주문 번호가 없음', screen(button('js-as-drift-relink', 'ref_moved', '2026-12-20', ''))],
  ])('%s', async (_name, html) => {
    const { log } = await expectSame({ html }, ({ press }) => press('.js-as-drift-relink'));
    expect(log.length).toBeLessThan(3);
  });

  it('방문일 저장이 거절되면 이은 것은 고치지 않는다', async () => {
    const { log } = await expectSame({ html: screen(button('js-as-drift-relink')), answers: { [FIELD]: json({ success: false, message: '권한이 없습니다.' }, 403) } },
      ({ press }) => press('.js-as-drift-relink'));
    expect(JSON.stringify(log)).not.toContain('schedule-link');
  });

  it.each([
    ['js-as-drift-ack', 'ack'], ['js-as-drift-unlink', 'unlink'],
  ])('%s', async (hook, action) => {
    const { log } = await expectSame({ html: screen(button(hook)), answers: { [LINK]: json({ success: true, message: '그대로 두었습니다.' }) } },
      ({ press }) => press(`.${hook}`));
    expect(JSON.stringify(log)).toContain(`"action":"${action}"`);
  });

  it('풀지 않겠다고 하면 그대로 둔다', async () => {
    const { log } = await expectSame({ html: screen(button('js-as-drift-unlink')), confirms: [false] }, ({ press }) => press('.js-as-drift-unlink'));
    expect(log).toHaveLength(2);
  });

  it.each(['js-as-drift-ack', 'js-as-drift-unlink'].flatMap((hook) => [
    [hook, '까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)] as const, [hook, '까닭 없는 거절', json({ success: false })] as const,
    [hook, '로그인 화면', page(200)] as const, [hook, '끊김', cut] as const,
  ]))('%s: %s이면 알리고 다시 누를 수 있다', async (hook, _name, answer) => {
    const { log } = await expectSame({ html: screen(button(hook)), answers: { [LINK]: answer } }, ({ press }) => press(`.${hook}`));
    expect(log.slice(-1)[0]).toContain('알림');
  });
});
