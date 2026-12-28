/** 긴급 호출 창: 옛 스크립트와 화면 · 보내는 값 · 알림이 같은지 본다. */

import { describe, expect, it } from 'vitest';
import { AT, both, CALL, PEOPLE, picked, runNew, runOld, same, TARGETS, type Act, type Reply, type Situation } from './call_support';

const OK: Reply = { body: { success: true, message: '긴급 호출을 보냈습니다.' } };
const sending = (...replies: Reply[]): Situation => ({ replies: { [CALL]: replies } });
const fill: Act = async ({ click, type }) => {
  await click(AT.open);
  await click(AT.person(1));
  await type(AT.message, ' 지금 봐 주세요 ');
};
const fillAndSend: Act = async (page) => { await fill(page); await page.click(AT.send); };

describe('창 열기', () => {
  const pages: Array<[string, string, string | null]> = [
    ['주문이 없는 화면', '', null],
    ['화면이 적어 둔 주문', '<p data-urgent-context-order-id="7" data-urgent-context-order-label="#7 홍길동"></p>', '#7 홍길동'],
    ['이름은 모르는 주문', '<p data-urgent-context-order-id="7"></p>', '#7'],
    ['번호가 빈 화면에서 펼쳐 둔 주문', '<p data-urgent-context-order-id=""></p><div class="collapse show" id="order-detail-collapse-12"></div>', '#12'],
    ['접어 둔 주문', '<div class="collapse" id="order-detail-collapse-12"></div>', null],
  ];
  it.each(pages)('맨 위 줄의 단추: %s', async (_name, page, label) => {
    const now = await same({ page }, async ({ click, note }) => { await click('#icon'); note('창', '#fomsUrgentCallModal'); });
    expect(picked(now.log, '창 열기')).toEqual([['fomsUrgentCallModal']]);
    expect(now.hidden(AT.picked)).toBe(label === null);
    if (label) expect(now.text(AT.orderLabel)).toBe(label);
  });

  const buttons: Array<[string, string]> = [
    ['모두 적음', 'data-order-id="7" data-urgent-order-label="#7 홍길동" data-urgent-team="DRAWING" data-urgent-message="도면을 봐 주세요"'],
    ['아무것도 안 적음', ''],
    ['번호가 숫자가 아님', 'data-order-id="새 주문" data-urgent-team="없는 팀"'],
    ['500자가 넘는 사유', `data-urgent-message="${'가'.repeat(501)}"`],
  ];
  it.each(buttons)('주문의 단추: %s', async (_name, attributes) => {
    const now = await same({ page: `<a id="call" href="#" data-foms-urgent-call ${attributes}>호출</a>` }, async ({ click }) => { await click('#call'); });
    expect(now.message!.length).toBeLessThanOrEqual(500);
    expect(picked(now.log, '누름')).toEqual([[true]]);
  });

  it('다른 스크립트가 불러도 같다', async () => {
    await same({}, async ({ call }) => {
      for (const options of [undefined, null, {}, { orderId: 7, orderLabel: '#7 홍길동', team: 'SALES', message: '확인' }, { orderId: '' }, { orderId: 0 }]) {
        await call('fomsUrgentCall', 'open', options);
        await call('fomsUrgentOrder', 'get');
      }
    });
  });

  const broken: Array<[string, Situation]> = [['창이 없음', { modal: false }], ['bootstrap 이 없음', { bootstrap: false }], ['알림 함수도 없음', { modal: false, toast: false }]];
  it.each(broken)('열 수 없으면 알린다: %s', async (_name, now) => {
    const { log } = await same(now, async ({ click, call }) => { await click(AT.open); await call('fomsUrgentCall', 'open'); });
    expect(picked(log, now.toast === false ? '알림 상자' : '알림')).toHaveLength(2);
    expect(picked(log, '요청')).toEqual([]);
  });

  it('다시 열면 앞서 고르고 적은 것을 비운다', async () => {
    const now = await same(sending({ status: 500, body: { message: '잠시 뒤 다시 보내 주세요.' } }), async (page) => {
      await fillAndSend(page);
      page.note('못 보낸 창', '#fomsUrgentCallModal');
      await page.click(AT.open);
    });
    expect(now.message).toBe('');
    expect(now.text(AT.count)).toBe('여러 명을 선택할 수 있어요');
    expect(now.hidden(AT.error)).toBe(true);
  });

  it('사람 목록이 늦게 와도 앞서 고른 사람은 열자마자 비운다', async () => {
    const targets: Reply = { body: { success: true, targets: PEOPLE } };
    const now = await same({ replies: { [TARGETS]: [targets, { ...targets, after: 100 }] } }, async (page) => {
      await fill(page);
      await page.click(AT.open);
    });
    expect(now.texts('[data-foms-urgent-remove]')).toEqual([]);
  });
});

describe('받을 사람', () => {
  it('팀으로 묶고, 모르는 팀과 팀 없는 사람은 맨 뒤 기타에 둔다', async () => {
    const now = await same({}, async ({ click, note }) => {
      await click(AT.open);
      for (const team of ['DRAWING', '_ETC', 'SALES']) { await click(AT.team(team)); note(team, AT.people); }
    });
    expect(now.texts('[data-foms-urgent-team]')).toEqual(['영업', '도면', '기타']);
    expect(now.texts('[data-foms-urgent-target]')).toEqual(['홍길동', '이영희']);
  });

  it('여러 팀에서 고르고, 다시 누르거나 위의 이름을 눌러 뺀다', async () => {
    const now = await same({}, async ({ click, type, note }) => {
      await click(AT.open);
      await type(AT.message, '확인');
      await click(AT.person(1));
      await click(AT.person(2));
      await click(AT.team('_ETC'));
      await click(AT.person(9));
      await click(AT.person(4));
      note('네 명', '#fomsUrgentCallModal');
      await click(AT.person(4));
      await click(AT.remove(1));
    });
    expect(now.texts('[data-foms-urgent-remove]')).toEqual(['이영희 ×', '김철수 ×']);
    expect(now.text(AT.send)).toBe('이영희 외 1명에게 보내기');
  });

  const answers: Array<[string, Reply | Reply[], string]> = [
    ['아무도 없음', { body: { success: true, targets: [] } }, '호출할 담당자가 없어요.'],
    ['목록이 아님', { body: { success: true, targets: '없음' } }, '호출할 담당자가 없어요.'],
    ['거절', { status: 403, body: { success: false, message: '권한이 없습니다.' } }, '호출할 사람 목록을 불러오지 못했어요.'],
    ['실패라고 답함', { body: { success: false } }, '호출할 사람 목록을 불러오지 못했어요.'],
    ['빈 답', { body: null }, '호출할 사람 목록을 불러오지 못했어요.'],
    ['JSON 이 아님', {}, '호출할 사람 목록을 불러오지 못했어요.'],
    ['연결 안 됨', [], '호출할 사람 목록을 불러오지 못했어요.'],
    ['오래 걸림', { after: 100, body: { success: true, targets: PEOPLE } }, '불러오는 중...'],
  ];
  it.each(answers)('목록을 못 그릴 때: %s', async (_name, reply, text) => {
    const now = await same({ replies: { [TARGETS]: reply } }, async ({ click }) => { await click(AT.open); });
    expect(now.text(AT.people)).toBe(text);
  });
});

describe('보내기', () => {
  it('사람과 사유를 다 채워야 누를 수 있다', async () => {
    const { log } = await same({}, async ({ click, type, note }) => {
      await click(AT.open);
      note('처음', AT.send);
      await type(AT.message, '확인');
      note('사유만', AT.send);
      await click(AT.person(1));
      note('다 채움', AT.send);
      await type(AT.message, '   ');
      note('사유가 빈칸뿐', AT.send);
      await click(AT.send);
    });
    expect(picked(log, '적는 요청')).toEqual([]);
  });

  it('주문이 없으면 사람과 사유만 보내고, 창을 닫고 알린다', async () => {
    const now = await same(sending(OK), fillAndSend);
    expect(now.sent).toEqual(['{"target_user_ids":[1],"message":"지금 봐 주세요"}']);
    expect(now.log.slice(-3)).toEqual([['누름', true], ['창 닫기', 'fomsUrgentCallModal'], ['알림', '긴급 호출을 보냈습니다.']]);
  });

  it('주문이 있으면 번호를 맨 뒤에 붙이고, 사유는 500자까지만 보낸다', async () => {
    const now = await same(sending(OK), async ({ call, click, type }) => {
      await call('fomsUrgentCall', 'open', { orderId: '7', orderLabel: '#7 홍길동' });
      await click(AT.person(2));
      await click(AT.person(1));
      await type(AT.message, '가'.repeat(600));
      await click(AT.send);
    });
    expect(now.sent).toEqual([`{"target_user_ids":[2,1],"message":"${'가'.repeat(500)}","order_id":7}`]);
  });

  it('보내는 동안에는 두 번 보내지도, 사람을 바꾸지도, 창을 다시 열지도 못한다', async () => {
    const now = await same(sending({ ...OK, after: 1000 }), async (page) => {
      await fillAndSend(page);
      page.note('보내는 중', '#fomsUrgentCallModal');
      await page.click(AT.send);
      await page.click(AT.person(2));
      await page.type(AT.message, '바꾼 글');
      await page.call('fomsUrgentCall', 'open');
      await page.wait(1000);
    });
    expect(now.sent).toHaveLength(1);
    expect(picked(now.log, '창 열기')).toHaveLength(1);
    expect(now.text(AT.send)).toBe('홍길동에게 보내기');
  });

  const LIMIT = '긴급 호출은 주문당 시간당 5회까지만 보낼 수 있습니다.';
  const NOT_SENT = '긴급 호출을 보내지 못했어요.';
  const refusals: Array<[string, Reply[], string]> = [
    ['너무 자주 보냄(429)', [{ status: 429, body: { success: false, message: LIMIT } }], LIMIT],
    ['error 칸에 적은 까닭', [{ status: 400, body: { success: false, error: '받을 사람이 없습니다.' } }], '받을 사람이 없습니다.'],
    ['error 칸이 묶음', [{ status: 400, body: { error: { code: 1 } } }], '[object Object]'],
    ['까닭 없음', [{ status: 500, body: {} }], NOT_SENT],
    ['빈 답', [{ status: 500, body: null }], NOT_SENT],
    ['200 인데 실패', [{ body: { success: false, message: '보낼 수 없습니다.' } }], '보낼 수 없습니다.'],
    ['200 인데 빈 답', [{ body: null }], NOT_SENT],
    ['JSON 이 아님', [{ status: 502 }], 'JSON 이 아니다'],
    ['연결 안 됨', [], 'Failed to fetch'],
  ];
  it.each(refusals)('못 보내면 창을 두고 까닭을 보인다: %s', async (_name, replies, text) => {
    const now = await same(sending(...replies), fillAndSend);
    expect(now.text(AT.error)).toBe(text);
    expect(now.hidden(AT.error)).toBe(false);
    expect(picked(now.log, '창 닫기')).toEqual([]);
    expect(now.text(AT.send)).toBe('홍길동에게 보내기');
  });

  it('못 보낸 뒤 다시 보내면 까닭을 지우고 보낸다', async () => {
    const now = await same(sending({ status: 429, body: { message: LIMIT } }, OK), async (page) => { await fillAndSend(page); await page.click(AT.send); });
    expect(now.sent).toHaveLength(2);
    expect(now.hidden(AT.error)).toBe(true);
  });

  const sentTexts: Array<[string, unknown, string]> = [
    ['서버가 글을 안 줌', { success: true }, '홍길동에게 보냈어요.'],
    ['꺼 둔 사람', { success: true, message: '보냈습니다.', data: { turned_off_names: ['이영희', '김철수'] } }, '보냈습니다. 이영희님, 김철수님은 긴급 호출을 꺼 두었습니다.'],
    ['꺼 둔 사람 없음', { success: true, message: '보냈습니다.', data: { turned_off_names: [] } }, '보냈습니다.'],
  ];
  it.each(sentTexts)('보낸 뒤의 알림: %s', async (_name, body, text) => {
    expect(picked((await same(sending({ body }), fillAndSend)).log, '알림')).toEqual([[text]]);
  });

  it('서버에 적는 도우미가 없으면 새로고침하라고 알린다', async () => {
    const now = await same({ writer: false }, fillAndSend);
    expect(now.text(AT.error)).toBe('긴급 호출을 보낼 수 없어요. 화면을 새로고침해 주세요.');
  });
});

describe('다른 스크립트와 함께', () => {
  it('창 밖을 누르거나 적으면 아무 일도 하지 않는다', async () => {
    const { log } = await same({ page: '<input id="outside" data-foms-urgent-message><button id="far" data-foms-urgent-send></button>' }, async ({ click, type }) => {
      await click('#other');
      await click('#far');
      await type('#outside', '글');
      await click('.modal-title');
    });
    expect(log).toEqual([['누름', false], ['누름', false], ['누름', false]]);
  });

  it.each([['옛것 다음에 새것', [runOld, runNew]], ['새것 다음에 옛것', [runNew, runOld]], ['새것 두 번', [runNew, runNew]]])('두 번 실려도 한 번만 보낸다: %s', async (_name, runs) => {
    const { log } = await both(runs, async ({ click }) => { await click(AT.open); });
    expect(picked(log, '창 열기')).toHaveLength(1);
  });
});
