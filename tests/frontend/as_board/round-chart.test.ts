import { describe, expect, it } from 'vitest';

import { board, row, table } from './pieces';
import { cell, chart, entry, html, submit } from './records';
import { cut, expectSame, json, late, page } from './support';

const OPEN = 'GET /erp/as/timeline/7';
const LOG = 'POST /api/orders/7/as/log';
const VERDICT = 'POST /api/orders/7/as/verdict';
const FAULT = 'POST /api/orders/7/as/fault';
const NEW_ROWS = entry('L9', '새로 받은 기록') + entry('L1');
const screen = (records = chart()) => board(table(row({ timeline: cell() })) + records);
const fresh = html(chart(NEW_ROWS, { fault: true }));
const refusals = [
  ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false }, 400)],
  ['로그인 화면', page(200)], ['권한 없는 화면', page(403)], ['끊김', cut],
] as const;

describe('기록 종류 고르기', () => {
  it('고른 종류를 새로 받은 차트에서도 다시 고른다', async () => {
    const answers = { [LOG]: json({ success: true, html: entry('L9', '새로 받은 기록'), entry: { id: 'L9' } }), [OPEN]: fresh };
    const { log, screens } = await expectSame({ html: screen(), answers }, async ({ press, put, keep, send }) => {
      await press('.as-rchart-seg__btn[data-type="plan"]');
      keep();
      await put('.as-rchart-dock .as-timeline__text', '경첩 교체 예정');
      await send('.as-rchart-dock', submit());
    });
    expect(log).toHaveLength(3);
    expect(log[1]).toContainEqual({ type: 'plan', text: '경첩 교체 예정' });
    expect(screens[1]).toContain('새로 받은 기록');
    expect(screens[1]).toMatch(/is-on"[^>]*data-type="plan"|data-type="plan"[^>]*is-on/);
  });

  it('지난번에 고른 종류를 펼칠 때 다시 고른다', async () => {
    const before = (): void => { localStorage.setItem('fomsAsRchartType', 'plan'); };
    await expectSame({ html: board(table(row({ timeline: cell() }))), answers: { [OPEN]: fresh }, before }, ({ press }) => press('.as-tl-cell'));
  });

  it('모르는 종류를 기억하고 있으면 그대로 둔다', async () => {
    const before = (): void => { localStorage.setItem('fomsAsRchartType', 'gone'); };
    await expectSame({ html: board(table(row({ timeline: cell() }))), answers: { [OPEN]: fresh }, before }, ({ press }) => press('.as-tl-cell'));
  });
});

describe('회차 판정', () => {
  const saved = json({ success: true, html: entry('L9', '완결 처리') });

  it.each([['resolved', '  수리 끝  '], ['unresolved', '']])('%s 로 판정하고 차트를 다시 받는다', async (verdict, reason) => {
    const { log, screens } = await expectSame({ html: screen(), reason, answers: { [VERDICT]: saved, [OPEN]: fresh } },
      ({ press }) => press(`[data-verdict="${verdict}"]`));
    expect(log[2]).toContainEqual({ verdict, text: reason.trim() });
    expect(log).toHaveLength(4);
    expect(screens[0]).toContain('새로 받은 기록');
  });

  it('까닭을 묻는 창에서 취소하면 보내지 않는다', async () => {
    const { log } = await expectSame({ html: screen(), reason: null }, ({ press }) => press('[data-verdict="resolved"]'));
    expect(log).toHaveLength(2);
  });

  it.each(refusals)('%s이면 알리고 단추를 되살린다', async (_name, answer) => {
    const { log, screens } = await expectSame({ html: screen(), answers: { [VERDICT]: answer } }, ({ press }) => press('[data-verdict="resolved"]'));
    expect(log[3]).toContain('경고');
    expect(screens[0]).not.toContain('|true"');
  });

  it('저장하는 동안에는 다시 눌러도 묻지 않는다', async () => {
    const answers = { [VERDICT]: late(500, saved), [OPEN]: fresh };
    const { log } = await expectSame({ html: screen(), answers }, async ({ press, pass, keep }) => {
      await press('[data-verdict="resolved"]');
      await press('[data-verdict="resolved"]');
      keep();
      await pass(500);
    });
    expect(log).toHaveLength(4);
  });

  it.each([['오류', page(500)], ['끊김', cut], ['빈 답', html('')]])('차트를 다시 못 받아도(%s) 알리지 않는다', async (_name, answer) => {
    const { log } = await expectSame({ html: screen(), answers: { [VERDICT]: saved, [OPEN]: answer } }, ({ press }) => press('[data-verdict="resolved"]'));
    expect(log).toHaveLength(4);
  });

  it('저장이 끝나기 전에 화면을 옮겨도 새 화면을 건드리지 않는다', async () => {
    const answers = { [VERDICT]: late(500, saved), [OPEN]: fresh };
    await expectSame({ html: screen(), answers }, async ({ press, pass, swap, keep }) => {
      await press('[data-verdict="resolved"]');
      await swap('<main>다른 화면</main>');
      await pass(500);
      keep();
    });
  });

  it('저장이 끝나기 전에 돌아오면 돌아온 차트가 새것으로 바뀐다', async () => {
    const answers = { [VERDICT]: late(500, saved), [OPEN]: fresh };
    const { screens } = await expectSame({ html: screen(), answers }, async ({ press, pass, swap }) => {
      await press('[data-verdict="resolved"]');
      await swap(screen());
      await pass(500);
    });
    expect(screens[0]).toContain('새로 받은 기록');
  });
});

describe('시공 잘못 표시', () => {
  const saved = json({ success: true, data: { cell_html: cell({ recent: '시공 잘못' }) } });

  it.each([false, true])('켜져 있던 값(%s)을 뒤집어 저장한다', async (fault) => {
    const { log, screens } = await expectSame({ html: screen(chart(entry('L1'), { fault })), answers: { [FAULT]: saved, [OPEN]: fresh } },
      ({ press }) => press('.as-fault-toggle'));
    expect(log[1]).toContainEqual({ cycle_id: 'C2', value: !fault });
    expect(screens[0]).toContain('새로 받은 기록');
  });

  it('회차를 모르면 보내지 않는다', async () => {
    const { log } = await expectSame({ html: screen(chart().replace('data-cycle-id="C2"', 'data-cycle-id=""')) }, ({ press }) => press('.as-fault-toggle'));
    expect(log).toHaveLength(1);
  });

  it.each([...refusals, ['error 에 적힌 거절', json({ success: false, error: '이미 닫힌 회차입니다.' }, 409)] as const])('%s이면 알린다', async (_name, answer) => {
    const { log } = await expectSame({ html: screen(), answers: { [FAULT]: answer } }, ({ press }) => press('.as-fault-toggle'));
    expect(log[2]).toContain('경고');
  });
});
