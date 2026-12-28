import { describe, expect, it } from 'vitest';

import { board, card, row, table } from './pieces';
import { expectSame, json, late, type Options, type Stage } from './support';

const SAVE = 'POST /api/update_order_field';
const VISIT = 'tr [data-field="as_visit_date"]';
const DONE = 'tr [data-field="as_completed_date"]';
const CHIP = '.erp-as-avail-chip';
const POP = '.erp-as-avail-pop';
const DIALOG = '.erp-as-clear-dialog';
const AS = board(table(row(), row({ id: 8 })) + card());
const DONE_AS = board(table(row({ done: '2026-12-10', cycle: 'COMPLETED' })), { tab: 'completed' });
const ELSEWHERE = '<main id="other"><button type="button" id="outside">다른 화면</button></main>';
const saved = (more: object = {}) => json({ success: true, ...more });
const refused = json({ success: false, message: '이미 끝난 건입니다.' });
const kinds = (log: unknown[]) => log.map((one) => (one as unknown[])[0]);
const has = (screen: string | undefined, name: string) => screen?.includes(`class="${name.slice(1)}"`);

describe('저장이 끝나기 전에 화면을 옮기면', () => {
  const answers = (first = saved()): Options['answers'] => ({ [SAVE]: [late(500, first), late(500, saved())] });
  const backAndChange = async ({ put, swap, keep, pass }: Stage): Promise<void> => {
    await put(VISIT, '2026-12-20', 'change');
    await swap(ELSEWHERE);
    await swap(AS);
    keep();
    await put(VISIT, '2026-12-22', 'change');
    keep();
    await pass(500);
    keep();
    await pass(500);
  };

  it.each([['됐다', saved()], ['거절', refused]])('돌아와 같은 날짜를 고쳐도 차례와 남는 값이 같다(앞 저장 %s)', async (_name, first) => {
    const { log } = await expectSame({ html: AS, answers: answers(first) }, backAndChange);
    expect(kinds(log).filter((kind) => kind === SAVE)).toHaveLength(2);
  });

  it('다른 화면에 있는 동안 끝난 저장은 그 화면을 건드리지 않는다', async () => {
    const { screens } = await expectSame({ html: AS, answers: answers() }, async ({ put, swap, pass }) => {
      await put(VISIT, '2026-12-20', 'change');
      await swap(ELSEWHERE);
      await pass(500);
    });
    expect(screens[0]).not.toContain('날짜');
  });

  it('탭을 바꾼 뒤 끝난 저장은 새 탭의 알림 띠에 글을 적지 않는다', async () => {
    const { screens } = await expectSame({ html: AS, answers: answers(refused) }, async ({ put, swap, pass }) => {
      await put(VISIT, '2026-12-20', 'change');
      await swap(AS);
      await pass(500);
    });
    expect(screens[0]).not.toContain('저장 실패');
  });
});

describe('완료일을 저장하는 중에 다른 화면으로 옮기면', () => {
  const SALES = board(table(row()) + card(), { tab: 'sales_delivery' });

  it.each<[string, string, string, string]>([
    ['영업/택배 탭의 표에서 넣기', SALES, DONE, '2026-12-15'],
    ['영업/택배 탭의 카드에서 넣기', SALES, 'article [data-field="as_completed_date"]', '2026-12-15'],
    ['완료 탭의 카드에서 비우기', board(card({ done: '2026-12-10' }), { tab: 'completed' }), 'article [data-field="as_completed_date"]', ''],
  ])('%s: 옮겨 간 화면에 그대로 있다', async (_name, html, field, value) => {
    const act = (leaves: boolean) => async ({ put, press, swap, pass }: Stage): Promise<void> => {
      await put(field, value, 'change');
      const choose = document.querySelector(`${DIALOG} [data-as-clear-choice="reopen"]`);
      if (choose) await press(`${DIALOG} [data-as-clear-choice="reopen"]`);
      if (leaves) await swap(ELSEWHERE);
      await pass(500);
    };
    const answers = { [SAVE]: late(500, saved()) };
    const stayed = await expectSame({ html, answers }, act(false));
    expect(kinds(stayed.log)).toContain('주소 옮김');
    const left = await expectSame({ html, answers }, act(true));
    expect(kinds(left.log)).toContain(SAVE);
    expect(kinds(left.log)).not.toContain('주소 옮김');
    expect(kinds(left.log)).not.toContain('알림');
  });
});

describe('가능시간 창이 떠 있을 때 화면을 옮기면', () => {
  const answers = { [SAVE]: saved({ normalized_value: { days: 'weekend', time: 'any', note: '전화 먼저' } }) };
  const openAndWrite = async ({ press, put }: Stage): Promise<void> => {
    await press(CHIP);
    await put(`${POP}__note`, '전화 먼저', 'input');
  };

  /** 떠난 화면의 알림 띠를 띄우다 멈춰, 창은 저장한 뒤에도 남는다. 옛 화면도 그렇다. */
  const staysOpen = { html: AS, answers, leftOver: ['click', 'keydown'] };

  it('창과 적던 글이 남고, 다른 화면에서도 저장된다', async () => {
    const { log, screens } = await expectSame(staysOpen, async (stage) => {
      await openAndWrite(stage);
      await stage.swap(ELSEWHERE);
      stage.keep();
      await stage.press(`${POP} [data-val="weekend"]`);
      stage.keep();
      await stage.press(`${POP} [data-act="save"]`);
    });
    expect(screens[0]).toContain('전화 먼저');
    expect(kinds(log)).toContain(SAVE);
    expect(kinds(log)).toContain('멈춤');
    expect(has(screens[2], POP)).toBe(true);
  });

  it.each<[string, (stage: Stage) => Promise<unknown>]>([
    ['바깥을 누르면', ({ press }) => press('#outside')],
    ['Esc 를 누르면', ({ key }) => key('#outside', 'Escape')],
  ])('다른 화면에서 %s 닫힌다', async (_name, close) => {
    const { screens } = await expectSame({ html: AS }, async (stage) => {
      await openAndWrite(stage);
      await stage.swap(ELSEWHERE);
      await stage.press(`${POP}__label`);
      stage.keep();
      await close(stage);
    });
    expect(screens.map((screen) => has(screen, POP))).toEqual([true, false]);
  });

  it('돌아와 같은 단추를 누르면 닫히고, 또 누르면 하나만 열린다', async () => {
    const { screens } = await expectSame({ html: AS }, async (stage) => {
      await openAndWrite(stage);
      await stage.swap(ELSEWHERE);
      await stage.swap(AS);
      await stage.press(CHIP);
      stage.keep();
      await stage.press(CHIP);
      stage.keep();
      await stage.press('tr[data-order-id="8"] .erp-as-avail-chip');
      stage.keep();
      await stage.press('#as-row-7');
    });
    expect(screens.map((screen) => screen.split('class="erp-as-avail-pop"').length - 1)).toEqual([0, 1, 1, 0]);
  });

  it('돌아와 저장하면 새 화면의 단추가 바뀐다', async () => {
    const { screens } = await expectSame(staysOpen, async (stage) => {
      await openAndWrite(stage);
      await stage.swap(AS);
      await stage.press(`${POP} [data-act="save"]`);
    });
    expect(screens[0]).toContain('주말·시간무관 (전화 먼저)');
  });
});

describe('완료일을 비울지 묻는 창이 떠 있을 때 화면을 옮기면', () => {
  const ask = ({ put }: Stage): Promise<void> => put(DONE, '', 'change');

  it.each(['reopen', 'cancel'])('창이 남고 "%s"을(를) 고를 수 있다', async (choice) => {
    const { screens } = await expectSame({ html: DONE_AS, answers: { [SAVE]: saved() } }, async (stage) => {
      await ask(stage);
      await stage.swap(ELSEWHERE);
      stage.keep();
      await stage.press(`${DIALOG} [data-as-clear-choice="${choice}"]`);
    });
    expect(screens.map((screen) => has(screen, DIALOG))).toEqual([true, false]);
  });

  it('돌아와서 Esc 를 눌러도 닫힌다', async () => {
    const { screens } = await expectSame({ html: DONE_AS }, async (stage) => {
      await ask(stage);
      await stage.swap(ELSEWHERE);
      await stage.swap(DONE_AS);
      stage.keep();
      await stage.key('#as-row-7', 'Escape');
    });
    expect(screens.map((screen) => has(screen, DIALOG))).toEqual([true, false]);
  });
});

it('되돌렸다는 알림 줄이 떠 있을 때 화면을 옮겨도 새 화면의 줄은 접히지 않는다', async () => {
  const { screens } = await expectSame({ html: DONE_AS, answers: { [SAVE]: saved() } }, async (stage) => {
    await stage.put(DONE, '', 'change');
    await stage.press(`${DIALOG} [data-as-clear-choice="reopen"]`);
    stage.keep();
    await stage.swap(ELSEWHERE);
    await stage.swap(DONE_AS);
    await stage.pass(1500);
  });
  expect(screens[0]).toContain('data-as-moverow="7"');
  expect(screens[1]).not.toContain('erp-as-row--gone');
});
