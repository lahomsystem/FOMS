/** 알림톡 보내기: 저장 먼저 하기, 본문 보여 주기, 보내기, 알리는 글이 옛 스크립트와 같은지 견준다. */

import { describe, expect, it } from 'vitest';
import { PREVIEW, READY, SEND, good, only, picked, runNew, runOld, same, type Page, type Situation } from './support';

const open = ({ click }: Page): Promise<void> => click('#pc-send i');
const openAndSend = async ({ click }: Page): Promise<void> => {
  await click('#pc-send');
  await click('#erp-alimtalk-confirm-btn i');
};
const ready = (data: object = {}): Situation => ({ replies: { [PREVIEW]: good({ ...READY, ...data }) } });
const answering = (body: unknown): Situation => ({ replies: { ...ready().replies, [SEND]: body } });
const statuses = (log: unknown[]): unknown[] => picked(log, '글').filter(([where]) => where === 'erp-alimtalk-status').map(([, text]) => text);
const notices = (log: unknown[]): unknown[] => picked(log, '글').filter(([where]) => where === 'erp-alimtalk-notice').map(([, text]) => text);

describe('저장 먼저 하기', () => {
  it('고친 것이 없으면 저장하지 않고 본문을 연다', async () => {
    const log = await same({ ...ready(), dirty: false, draft: false, save: () => ({ success: true }) }, open);
    expect(picked(log, '저장')).toEqual([]);
    expect(picked(log, '요청')).toEqual([[PREVIEW, { credentials: 'same-origin' }]]);
    expect(picked(log, '창 열기')).toEqual([['erpAlimtalkModal']]);
  });

  it('고친 것이 있으면 저장이 끝난 뒤에 본문을 받는다', async () => {
    const log = await same({ ...ready(), dirty: true, save: () => ({ success: true }) }, open);
    expect(log.filter((each) => ['저장', '요청'].includes((each as string[])[0]!)).map((each) => (each as string[])[0])).toEqual(['저장', '요청']);
    expect(picked(log, '저장')).toEqual([[{ redirect: false }]]);
    expect(statuses(log)[0]).toBe('저장 중…');
  });

  it('임시 저장만 된 주문이면 고친 것이 없어도 저장한다', async () => {
    const log = await same({ ...ready(), dirty: false, draft: true, save: () => ({ success: true }) }, open);
    expect(statuses(log)[0]).toBe('발송 전 주문을 저장합니다…');
    expect(picked(log, '저장')).toHaveLength(1);
  });

  it('새 주문이면 저장하면서 생긴 번호로 본문을 받는다', async () => {
    const save = (): object => { (window as Window & { ORDER_ID?: unknown }).ORDER_ID = 7; return { success: true }; };
    const log = await same({ ...ready(), orderId: null, save }, open);
    expect(picked(log, '요청').map(([url]) => url)).toEqual([PREVIEW]);
  });

  it('저장했는데도 번호가 없으면 보내지 않는다', async () => {
    const log = await same({ orderId: '모름', save: () => ({ success: true }) }, open);
    expect(statuses(log).slice(-1)).toEqual(['저장 후 발송할 수 있습니다.']);
    expect(picked(log, '요청')).toEqual([]);
  });

  const failing: Array<[string, Situation['save'], string]> = [
    ['저장 함수가 없으면', undefined, '저장되지 않은 변경이 있습니다. 저장 후 발송해주세요.'],
    ['저장을 거절당하면', () => ({ success: false }), '저장 실패 — 저장 후 다시 시도해주세요.'],
    ['저장이 빈 답이면', () => undefined, '저장 실패 — 저장 후 다시 시도해주세요.'],
    ['답이 1 이면', () => ({ success: 1 }), '저장 실패 — 저장 후 다시 시도해주세요.'],
    ['저장하다 끊기면', () => { throw new Error('끊김'); }, '저장 실패 — 저장 후 다시 시도해주세요.'],
  ];
  it.each(failing)('%s 까닭을 알리고 멈춘다', async (_name, save, text) => {
    for (const statusLine of ['shown', 'hidden', 'none'] as const) {
      const log = await same({ ...ready(), dirty: true, save, statusLine }, open);
      expect(picked(log, '요청')).toEqual([]);
      expect(picked(log, '확인 창')).toEqual(statusLine === 'shown' ? [] : [[text]]);
    }
  });

  it('공유 링크가 넘긴 상태 줄에 말하고, 저장했는지를 돌려준다', async () => {
    for (const success of [true, false]) {
      const log = await same({ dirty: true, save: () => ({ success }) }, async ({ log: seen, names }) => (
        names.fomsErpEnsureSavedForSend((...said: unknown[]) => { seen.push(['공유 줄', ...said]); })
      ));
      expect(picked(log, '돌려준 값')).toEqual([[success]]);
      expect(picked(log, '공유 줄')[0]).toEqual(['저장 중…']);
      expect(statuses(log)).toEqual([]);
    }
  });

  it('함수가 아닌 것을 넘기면 알림톡 상태 줄에 말한다', async () => {
    const log = await same({ dirty: true, save: () => null }, async ({ names }) => names.fomsErpEnsureSavedForSend('줄'));
    expect(statuses(log)).toEqual(['저장 중…', '저장 실패 — 저장 후 다시 시도해주세요.']);
  });
});

describe('본문 보여 주기', () => {
  const REASONS = ['order_not_found', 'partner_order', 'not_configured', 'not_eligible', 'no_valid_phone', 'brand_profile_missing', 'auth',
    'balance', 'template_mismatch', 'invalid_phone', 'length_exceeded', 'network', 'odd', '', null, undefined, 0];

  it('까닭 글이 모두 같다', async () => {
    const log = await same({}, async ({ names }) => REASONS.map((code) => names.erpAlimtalkReasonLabel(code)));
    expect((picked(log, '돌려준 값')[0]![0] as string[]).slice(-6)).toEqual(['전송 중 네트워크 오류가 발생했습니다', 'odd', ...Array(4).fill('알 수 없는 오류')]);
  });

  it.each([
    ['서버 설정이 없으면', { configured: false, eligible: false }, '서버 미설정 — 관리자에게 알림톡 발신 설정을 요청해주세요.'],
    ['보낼 수 없는 주문이면', { eligible: false, ineligible_reason: 'no_valid_phone' }, '발송 불가 — 고객 휴대폰 번호가 올바르지 않습니다'],
    ['까닭이 없으면', { eligible: false }, '발송 불가 — 알 수 없는 오류'],
    ['보낸 적이 있어도 못 보내면', { eligible: false, ineligible_reason: 'odd', last: { sent_at: '2026-01-02 03:04:05' } }, '발송 불가 — odd'],
    ['보낸 적이 있으면', { last: { sent_at: '2026-01-02 03:04:05' } }, '이미 발송 이력이 있습니다. 확인 시 고객에게 다시 발송됩니다.'],
    ['실패한 적이 있으면', { last: { error: 'balance' } }, '이미 발송 이력이 있습니다. 확인 시 고객에게 다시 발송됩니다.'],
    ['빈 기록이면', { last: {}, text: null }, ''],
  ])('%s 안내 줄에 쓴다', async (_name, data, text) => {
    expect(notices(await same(ready(data), open))).toEqual([text]);
  });

  it('보내는 창을 연 사이에 고친 것이 생기면 막는다', async () => {
    let looked = 0;
    const log = await same(ready(), async ({ click }) => {
      looked = 0;
      (window as Window & { fomsErpAutosave?: unknown }).fomsErpAutosave = { isDirty: () => (looked += 1) > 1 };
      await click('#pc-send');
      await click('#erp-alimtalk-confirm-btn');
    });
    expect(notices(log)).toEqual(['저장되지 않은 변경이 있습니다. 저장 후 발송해주세요.']);
    expect(picked(log, '요청')).toHaveLength(1);
  });

  it.each([
    ['2026-01-02T18:04:05', '최근 발송 · 2026-01-03 03:04'],
    ['2026-01-02 18:04:05Z', '최근 발송 · 2026-01-03 03:04'],
    ['2026-01-03T00:04:05+09:00', '최근 발송 · 2026-01-03 00:04'],
    ['날짜T가 아닌 아주 긴 글자입니다', '최근 발송 · 날짜 가 아닌 아주 긴 글자입'],
  ])('보낸 시각 %s 를 한국 시각으로 쓴다', async (sentAt, text) => {
    const log = await same(ready({ last: { sent_at: sentAt } }), open);
    expect(picked(log, '글')).toContainEqual(['erp-alimtalk-last', text]);
  });

  it.each([
    ['거절당하면', { success: false, error: 'order_not_found' }, '미리보기 실패 · 주문을 찾을 수 없습니다'],
    ['값이 없으면', { success: true, data: null }, '미리보기 실패 · 전송 중 네트워크 오류가 발생했습니다'],
    ['빈 답이면', null, '미리보기 실패 · 전송 중 네트워크 오류가 발생했습니다'],
    ['JSON 이 아니면', undefined, '미리보기 실패 · 전송 중 네트워크 오류가 발생했습니다'],
  ])('본문을 %s 알리고, 다시 누를 수 있다', async (_name, body, text) => {
    const log = await same({ replies: { [PREVIEW]: body } }, async (page) => { await open(page); await open(page); });
    expect(statuses(log)).toEqual(['미리보기 불러오는 중…', text, '미리보기 불러오는 중…', text]);
    expect(picked(log, '창 열기')).toEqual([]);
  });

  it('본문을 받는 사이에 또 눌러도 한 번만 받는다', async () => {
    let answer: (body: unknown) => void = () => undefined;
    const slow = (): Promise<unknown> => new Promise((resolve) => { answer = resolve; });
    const log = await same({ replies: { [PREVIEW]: slow } }, async (page) => {
      await open(page);
      await open(page);
      answer(good(READY));
      await page.settle();
    });
    expect(picked(log, '요청')).toHaveLength(1);
    expect(picked(log, '창 열기')).toHaveLength(1);
  });

  it('bootstrap 이나 창이 없으면 본문을 보여 주고 바로 묻는다', async () => {
    for (const confirm of [true, false]) {
      for (const lacking of [{ bootstrap: false }, { windows: false }]) {
        const log = await same({ ...answering(good({ sent: true })), ...lacking, confirm }, open);
        expect(picked(log, '묻는 창')).toEqual([[READY.text]]);
        expect(picked(log, '요청')).toHaveLength(confirm ? 2 : 1);
      }
    }
  });

  it('태블릿 실측 화면의 단추는 받지 않는다', async () => {
    const log = await same(ready(), ({ click }) => click('#tablet-send'));
    expect(log).toEqual([['누름', 'tablet-send', false], ['돌려준 값', undefined]]);
  });
});

describe('보내기', () => {
  const RECORD = { sent_at: '2026-01-02T03:04:05', by: '김철수', message_id: 'm1' };

  it('보냈으면 창을 닫고 방금 기록을 넘긴다', async () => {
    const log = await same(answering(good({ sent: true, last: RECORD })), openAndSend);
    expect(picked(log, '요청')[1]).toEqual([SEND, { method: 'POST', credentials: 'same-origin' }]);
    expect(picked(log, '기록 알림')).toEqual([[{ record: RECORD }]]);
    expect(picked(log, '창 닫기')).toEqual([['erpAlimtalkModal']]);
    expect(statuses(log).slice(-2)).toEqual(['알림톡 발송 중…', '알림톡 발송 완료']);
  });

  it.each([
    ['까닭이 답에 있으면', { success: false, error: 'not_configured', data: null }, '알림톡 서버 설정이 없습니다', 0],
    ['까닭이 값 안에 있으면', good({ sent: false, error: 'balance', last: { error: 'balance' } }), '알림톡 잔액이 부족합니다', 1],
    ['둘 다 있으면 답의 것을', { success: false, error: 'auth', data: { sent: true, error: 'balance' } }, '알림톡 인증 정보가 올바르지 않습니다', 0],
    ['까닭이 없으면', good({ sent: false, last: null }), '전송 중 네트워크 오류가 발생했습니다', 0],
    ['빈 답이면', null, '전송 중 네트워크 오류가 발생했습니다', 0],
    ['JSON 이 아니면', undefined, '전송 중 네트워크 오류가 발생했습니다', 0],
  ])('%s 알리고 다시 누를 수 있다', async (_name, body, reason, told) => {
    const log = await same(answering(body), async (page) => {
      await openAndSend(page);
      await page.click('#erp-alimtalk-confirm-btn');
    });
    expect(notices(log).slice(-1)).toEqual(['발송 실패 — ' + reason]);
    expect(statuses(log).slice(-1)).toEqual(['알림톡 발송 실패 · ' + reason]);
    expect(picked(log, '요청')).toHaveLength(3);
    expect(picked(log, '기록 알림')).toHaveLength(2 * told);
  });

  it('보내는 사이에 또 눌러도 한 번만 보낸다', async () => {
    let answer: (body: unknown) => void = () => undefined;
    const slow = (): Promise<unknown> => new Promise((resolve) => { answer = resolve; });
    const log = await same(answering(slow), async (page) => {
      await openAndSend(page);
      await page.click('#erp-alimtalk-confirm-btn');
      answer(good({ sent: true }));
      await page.settle();
    });
    expect(picked(log, '요청').map(([url]) => url)).toEqual([PREVIEW, SEND]);
  });

  it('휴대폰에서는 보냈다는 말을 토스트로, 토스트가 안 보이면 확인 창으로 알린다', async () => {
    for (const toast of [true, false, undefined]) {
      const log = await same({ ...answering(good({ sent: true })), statusLine: 'hidden', toast }, openAndSend);
      expect(picked(log, toast ? '토스트' : '확인 창')).toEqual([['알림톡 발송 완료']]);
      expect(picked(log, toast ? '확인 창' : '토스트')).toEqual([]);
    }
  });

  it('휴대폰에서 못 보내면 창의 안내 줄로 알리고, 창이 없으면 확인 창을 띄운다', async () => {
    const failed = { ...answering(good({ sent: false, error: 'balance' })), statusLine: 'none' as const };
    expect(picked(await same(failed, openAndSend), '확인 창')).toEqual([]);
    const log = await same({ ...failed, bootstrap: false, confirm: true }, open);
    expect(picked(log, '확인 창')).toEqual([['알림톡 발송 실패 · 알림톡 잔액이 부족합니다']]);
  });

  it('주문 번호가 없으면 확인 단추를 눌러도 보내지 않는다', async () => {
    for (const orderId of [undefined, '0', '모름']) {
      expect(picked(await same({ orderId }, ({ click }) => click('#erp-alimtalk-confirm-btn')), '요청')).toEqual([]);
    }
  });
});

describe('무엇을 보낼지 고르는 창', () => {
  it('고르면 창이 닫힌 뒤 그 단추를 다시 누른다', async () => {
    const log = await same(ready(), async ({ click }) => {
      await click('#erp-alimtalk-picker-btn i');
      await click('#erp-alimtalk-send-btn-sheet');
    });
    expect(picked(log, '창 열기')).toEqual([['erpAlimtalkPickerModal'], ['erpAlimtalkModal']]);
    expect(picked(log, '창 닫기')).toEqual([['erpAlimtalkPickerModal']]);
  });

  it('다른 일을 골라도 그 단추의 누름이 한 번만 나간다', async () => {
    for (const chosen of ['#erp-share-open-btn-sheet', '#erp-alimtalk-trace-open-btn-sheet', '#erp-share-alimtalk-quick-btn-sheet']) {
      const log = await same({}, async ({ click }) => {
        await click('#erp-alimtalk-picker-btn');
        await click(chosen);
        await click('#erp-alimtalk-picker-btn');
        await click(chosen);
      });
      expect(picked(log, '누름').filter(([id]) => `#${id}` === chosen)).toEqual([[chosen.slice(1), false], [chosen.slice(1), false]]);
    }
  });

  it('처음 누름은 막고, 창이 닫힌 뒤 다시 누른 것은 막지 않는다', async () => {
    const log = await same(ready(), async ({ log: seen, click, settle }) => {
      await click('#erp-alimtalk-picker-btn');
      const first = new MouseEvent('click', { bubbles: true, cancelable: true });
      document.querySelector('#erp-share-open-btn-sheet')!.dispatchEvent(first);
      seen.push(['처음 누름을 막았나', first.defaultPrevented]);
      await settle();
    });
    expect(picked(log, '처음 누름을 막았나')).toEqual([[true]]);
    expect(picked(log, '누름')).toContainEqual(['erp-share-open-btn-sheet', false]);
  });

  it('창이나 bootstrap 이 없으면 보내기로 바로 간다', async () => {
    for (const lacking of [{ windows: false }, { bootstrap: false }]) {
      const log = await same({ ...ready(), ...lacking }, ({ click }) => click('#erp-alimtalk-picker-btn'));
      expect(picked(log, '요청').map(([url]) => url)).toEqual([PREVIEW]);
    }
  });

  it('bootstrap 없이 묶어 두고 고르면 바로 다시 누른다', async () => {
    const log = await same({ ...ready(), bootstrap: false }, async ({ names, click }) => {
      names.erpMountAlimtalkPickerModal();
      names.erpMountAlimtalkPickerModal();
      await click('#erp-alimtalk-send-btn-sheet');
    });
    expect(picked(log, '요청').map(([url]) => url)).toEqual([PREVIEW]);
  });

  it('이름으로 불러도 열린다', async () => {
    const log = await same(ready(), async ({ names }) => {
      names.erpOpenAlimtalkPicker();
      await names.erpOpenAlimtalkModal();
    });
    expect(picked(log, '창 열기')).toEqual([['erpAlimtalkPickerModal'], ['erpAlimtalkModal']]);
  });
});

describe('옛 스크립트와 새 스크립트가 섞일 때', () => {
  it.each([
    ['옛것 다음에 새것', [runOld, runNew]],
    ['새것 다음에 옛것', [runNew, runOld]],
    ['새것을 두 번', [runNew, runNew]],
  ])('%s 돌아도 한 번만 보낸다', async (_name, scripts) => {
    const log = await only(async () => { for (const run of scripts) await run(); }, answering(good({ sent: true })), openAndSend);
    expect(picked(log, '요청').map(([url]) => url)).toEqual([PREVIEW, SEND]);
  });
});
