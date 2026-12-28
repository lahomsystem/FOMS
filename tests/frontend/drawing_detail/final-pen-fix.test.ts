/** 생산 · 시공 단계에서 최종 도면을 펜으로 이어서 고치고 공장에 보내기. 옛 스크립트와 새 엔트리를 견준다. */

import { describe, expect, it } from 'vitest';
import { calm } from './document';
import { line, only, reply, samePen, savedReply, sheet, sheetsReply, URL_7, type PenPage } from './pen-screen';

const LIST = `GET ${URL_7}`;
const SAVE = `PUT ${URL_7}`;
const PREVIEW = 'GET /api/orders/7/drawing/fix/progress?pick=k2';
const FIX = { isFix: true };
const WORKED = { ident: 's2', text: '긴 글', short: '도면 2는 이미 재단 작업 중입니다 · 김재단', line: '진행 줄' };
const SAVE_BUTTON = '[data-pp-pen="save"]';

const note = (page: PenPage, what: unknown): void => { page.log.push(['본다', what]); };
const texts = (selector: string): string[] => Array.from(document.querySelectorAll(selector), (node) => node.textContent ?? '');
const seen = (page: PenPage): void => note(page, texts('dialog[open] .dfx-warn__text, dialog[open] .dfx-warn__line'));
const write = (page: PenPage, text: string): void => { (page.el('dialog textarea') as HTMLTextAreaElement).value = text; };
const plan = (...warnings: object[]): Response => reply({ success: true, data: { plan: { warnings } } });

async function openFix(page: PenPage, ...warnings: object[]): Promise<void> {
  page.on(LIST, () => sheetsReply(sheet(1), sheet(2, { saved: true }), sheet(3)));
  page.on(PREVIEW, () => plan(...warnings));
  await page.open();
  page.look('연 모습');
}

describe('최종 도면을 이어서 고치기', () => {
  it('가리킨 장만 열고, 메모를 받아 그림과 함께 보낸 뒤 화면을 새로 읽는다', async () => {
    const log = await samePen(async (page) => {
      await openFix(page, WORKED);
      note(page, [texts('[data-dw-fp-sheet]'), page.el(SAVE_BUTTON).textContent]);
      page.ink().write(line(1));
      await page.press(SAVE_BUTTON);
      seen(page);
      await page.press('dialog .dfx-btn--go');
      note(page, page.el('dialog .dfx-error').hidden);
      write(page, ' 깊이를 600으로 ');
      page.on(SAVE, () => savedReply());
      await page.press('dialog .dfx-btn--go');
      note(page, page.el('[data-pp-ptoast]').textContent);
    }, FIX);
    expect(only(log, '본다')).toEqual([
      [['도면 2'], '저장하고 공장에 보내기'], [WORKED.short], false, '공장에 보냈습니다. 화면을 새로 읽습니다.',
    ]);
    const sent = (only(log, '보낸다') as unknown[][]).filter(([route]) => route === SAVE);
    expect(sent).toHaveLength(1);
    expect(sent[0]?.[4]).toMatchObject({ payload: { key: 'k2', objects: [line(1)], note: '깊이를 600으로', ack_worked: ['s2'], ack_order_made: false } });
    expect(only(log, '새로 읽는다')).toHaveLength(1);
  });

  it('[계속 고치기]나 Esc 로 창을 닫으면 보내지 않고, 적던 메모와 쓰던 것이 남는다', async () => {
    const log = await samePen(async (page) => {
      await openFix(page);
      page.ink().write(line(1));
      await page.press(SAVE_BUTTON);
      seen(page);
      write(page, '적던 글');
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      note(page, page.el('[data-pp-pask]').hidden);
      await page.press('dialog .dfx-btn--cancel');
      page.look('계속 고친다');
      await page.press(SAVE_BUTTON);
      note(page, (page.el('dialog textarea') as HTMLTextAreaElement).value);
      await page.press('dialog .dfx-btn--cancel');
    }, FIX);
    expect(only(log, '본다')).toEqual([[], true, '적던 글']);
    expect((only(log, '보낸다') as unknown[][]).filter(([route]) => route === SAVE)).toEqual([]);
  });

  it('그사이 공장 작업이 나아가 서버가 되물으면 그 글로 다시 묻고, 알고 보냈다고 싣는다', async () => {
    const log = await samePen(async (page) => {
      await openFix(page);
      await page.press(SAVE_BUTTON);
      write(page, '메모');
      page.on(SAVE, () => reply({ success: false, data: { code: 'WORKED_DRAWING', warnings: [WORKED, { text: '다 만든 주문', order_made: true }] } }, 409));
      await page.press('dialog .dfx-btn--go');
      seen(page);
      page.on(SAVE, () => savedReply());
      await page.press('dialog .dfx-btn--go');
    }, FIX);
    expect(only(log, '본다')).toEqual([[WORKED.short, '다 만든 주문']]);
    const [, second] = (only(log, '보낸다') as unknown[][]).filter(([route]) => route === SAVE);
    expect(second?.[4]).toMatchObject({ payload: { note: '메모', ack_worked: ['s2'], ack_order_made: true } });
  });

  it('고쳐도 보내지 못하는 주문이면 까닭을 알리고 열지 않는다', async () => {
    const log = await samePen(async (page) => {
      page.on(LIST, () => reply({ success: true, data: { sheets: [sheet(2)], blocked: '공장 요청에 먼저 답해 주세요.' } }));
      await page.open();
      await calm();
      note(page, page.el('[data-dw-final-pen]').hidden);
    }, FIX);
    expect(only(log, '알림 창')).toEqual(['공장 요청에 먼저 답해 주세요.']);
    expect(only(log, '본다')).toEqual([true]);
  });
});
