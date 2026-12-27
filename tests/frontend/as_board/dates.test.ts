import { describe, expect, it, vi } from 'vitest';

import { board, card, row, table } from './pieces';
import { cut, expectSame, json, page, type Options, type Stage } from './support';

const SAVE = 'POST /api/update_order_field';
const VISIT = 'tr [data-field="as_visit_date"]';
const DONE = 'tr [data-field="as_completed_date"]';
const saved = (more: object = {}) => json({ success: true, ...more });
const both = board(table(row(), row({ id: 8 })) + card());

const change = (selector: string, value: string) => ({ put }: Stage) => put(selector, value, 'change');
const kinds = (log: unknown[]) => log.map((one) => (one as unknown[])[0]);

describe('방문일 · 완료일 저장', () => {
  it.each(['2026-12-20', '2026-12-01', '2027-01-03', ''])('방문일을 "%s"(으)로 바꾸면 표와 카드가 함께 바뀐다', async (value) => {
    const { log } = await expectSame({ html: both, answers: { [SAVE]: saved() } }, change(VISIT, value));
    expect(kinds(log)).toEqual(['GET /api/erp/shipment-settings', SAVE, '알림']);
  });

  it('카드에서 바꿔도 표가 따라 바뀐다', async () => {
    await expectSame({ html: both, answers: { [SAVE]: saved() } }, change('.erp-as-date-tile--visit input', '2026-12-18'));
  });

  it('완료일을 적으면 저장한다', async () => {
    await expectSame({ html: both, answers: { [SAVE]: saved() } }, change(DONE, '2026-12-15'));
  });

  it('같은 값이면 보내지 않는다', async () => {
    const { log } = await expectSame({ html: both }, change(VISIT, '2026-12-16'));
    expect(log).toHaveLength(1);
  });

  it('보내는 동안 같은 값을 또 넣어도 한 번만 보낸다', async () => {
    const { log } = await expectSame({ html: both, answers: { [SAVE]: saved() } }, async ({ keep, settle }) => {
      const input = document.querySelector<HTMLInputElement>(VISIT);
      if (!input) return;
      input.value = '2026-12-20';
      input.dispatchEvent(new Event('change', { bubbles: true }));
      input.dispatchEvent(new Event('change', { bubbles: true }));
      keep();
      await settle();
    });
    expect(kinds(log).filter((kind) => kind === SAVE)).toHaveLength(1);
  });

  it.each([
    ['거절', json({ success: false, message: '이미 끝난 건입니다.' }, 409)],
    ['까닭 없는 거절', json({ success: false })],
    ['로그인 화면', page(200)],
    ['끊김', cut],
  ])('저장 답이 %s이면 되돌린다', async (_name, answer) => {
    await expectSame({ html: both, answers: { [SAVE]: answer } }, change(VISIT, '2026-12-20'));
  });

  it('완료일을 적은 사람이 있으면 날짜가 달라질 때 지운다', async () => {
    const html = board(table(row({ done: '2026-12-10', doneBy: '김철수', cycle: 'COMPLETED' })));
    const { screens } = await expectSame({ html, answers: { [SAVE]: saved() } }, change(DONE, '2026-12-11'));
    expect(screens[0]).not.toContain('김철수 처리');
  });

  it('영업 택배 탭에서 완료일을 적으면 완료 탭으로 옮긴다', async () => {
    const { log } = await expectSame({ html: board(table(row()), { tab: 'sales_delivery' }), answers: { [SAVE]: saved() } }, change(DONE, '2026-12-15'));
    expect(kinds(log)).toContain('주소 옮김');
  });

  it.each([true, false])('카드의 날짜 칸을 누르면 마우스일 때만 달력을 연다(마우스 %s)', async (mouse) => {
    const opened: number[] = [];
    const before = () => {
      vi.stubGlobal('matchMedia', () => ({ matches: mouse, addEventListener: () => undefined, removeEventListener: () => undefined }));
      const input = document.querySelector<HTMLInputElement>('.erp-as-date-tile__input');
      if (input) input.showPicker = () => { opened.push(1); throw new Error('열 수 없음'); };
    };
    await expectSame({ html: both, before }, ({ press }) => press('.erp-as-date-tile__input'));
    expect(opened).toHaveLength(mouse ? 2 : 0);
  });
});

describe('완료일을 비울 때', () => {
  const finished = (more = {}) => row({ done: '2026-12-10', cycle: 'COMPLETED', ...more });
  const pick = (choice: string) => async ({ keep, put, press }: Stage) => {
    await put(DONE, '', 'change');
    keep();
    await press(`[data-as-clear-choice="${choice}"]`);
    keep();
  };
  const done = (options: Partial<Options> = {}): Options => ({ html: board(table(finished()), { tab: 'completed' }), ...options });

  it.each([['취소하면 되돌린다', 'cancel', false], ['새로 접수로 가면 저장하지 않는다', 'new', true]])('끝난 건에서 %s', async (_name, choice, moved) => {
    const { log } = await expectSame(done(), pick(choice));
    expect(kinds(log)).not.toContain(SAVE);
    expect(kinds(log).includes('주소 옮김')).toBe(moved);
  });

  it('되돌리면 저장하고 옮겨 간다고 알린다', async () => {
    const { screens } = await expectSame(done({ answers: { [SAVE]: saved() } }), async (stage) => {
      await pick('reopen')(stage);
      await stage.pass(1499);
      stage.keep();
      await stage.pass(1);
      stage.keep();
      await stage.pass(1000);
    });
    expect(screens[1]).toContain('data-as-moverow');
  });

  it('안내를 닫을 수 있다', async () => {
    await expectSame(done({ answers: { [SAVE]: saved() } }), async (stage) => {
      await pick('reopen')(stage);
      await stage.press('[data-as-move-close]');
      await stage.pass(3000);
    });
  });

  it('줄이 안 보이면 안내 없이 옮긴다', async () => {
    await expectSame(done({ hidden: true, answers: { [SAVE]: saved() } }), pick('reopen'));
  });

  it.each([['거절', json({ success: false, message: '권한이 없습니다.' })], ['끊김', cut]])('되돌리기가 %s이면 그대로 둔다', async (_name, answer) => {
    await expectSame(done({ answers: { [SAVE]: answer } }), pick('reopen'));
  });

  it('열린 건이면 날짜만 지울지 묻는다', async () => {
    const html = board(table(row({ done: '2026-12-10', cycle: 'IN_PROGRESS' })));
    const { screens } = await expectSame({ html, answers: { [SAVE]: saved() } }, pick('clear'));
    expect(screens[0]).toContain('잘못 남은 완료 날짜');
  });

  it('배경을 누르거나 Esc 를 누르면 취소한다', async () => {
    await expectSame(done(), async ({ keep, put, press, key }) => {
      await put(DONE, '', 'change');
      await press('.erp-as-clear-dialog');
      keep();
      await put(DONE, '', 'change');
      await key('body', 'Escape');
    });
  });

  it('권한이 없으면 새로 접수가 안 나온다', async () => {
    const { screens } = await expectSame(done({ html: board(table(finished({ reintake: false }))) }), pick('cancel'));
    expect(screens[0]).not.toContain('새로 접수');
  });

  it('카드는 묻지 않고 저장한다', async () => {
    const html = board(card({ done: '2026-12-10' }), { tab: 'completed' });
    const { log } = await expectSame({ html, answers: { [SAVE]: saved() } }, change('.erp-as-date-tile--complete input', ''));
    expect(kinds(log)).toContain('주소 옮김');
  });
});
