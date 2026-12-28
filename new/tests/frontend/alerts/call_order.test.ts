/** 긴급 호출에 붙일 주문: 옛 스크립트와 찾는 때 · 찾은 줄 · 고른 주문이 같은지 본다. */

import { describe, expect, it } from 'vitest';
import { AT, CALL, picked, same, search, type Page, type Reply } from './call_support';

const hits = (count: number): unknown[] => Array.from({ length: count }, (_, i) => ({ order_id: i + 1, title: `홍길동 ${i + 1}` }));
const found = (data: unknown): Reply => ({ body: { success: true, data } });
const asked = (log: unknown[]): unknown[] => picked(log, '요청').map(([at, url]) => [at, url]).slice(1);

async function openSearch({ click }: Page): Promise<void> {
  await click(AT.open);
  await click(AT.addOrder);
}
const searchFor = (query: string) => async (page: Page): Promise<void> => {
  await openSearch(page);
  await page.type(AT.query, query);
  await page.wait(200);
};

describe('찾기', () => {
  it('두 글자부터, 200ms 쉬었을 때 한 번만 찾는다', async () => {
    const { log } = await same({ replies: { [search('홍길동')]: found({ customer: hits(1) }) } }, async (page) => {
      await openSearch(page);
      await page.type(AT.query, ' 홍 ');
      await page.wait(300);
      await page.type(AT.query, '홍길');
      await page.wait(199);
      await page.type(AT.query, ' 홍길동 ');
      await page.wait(199);
      page.log.push(['아직']);
      await page.wait(1);
    });
    expect(asked(log)).toEqual([[699, search('홍길동')]]);
  });

  it('세 묶음을 합쳐 같은 주문은 한 번만, 여덟 줄까지 보인다', async () => {
    const reply = found({
      customer: [{ order_id: 3, title: '홍길동', phone: '010-0000-0000', address: '서울', stage_label: '도면' }, null, { title: '번호 없음' }],
      order: [{ order_id: 3, title: '#3 · 홍길동' }, { order_id: '21', title: '#21 · 이영희', address: '부산' }, { order_id: 22, title: null }],
      drawing: hits(9),
    });
    const now = await same({ replies: { [search('010')]: reply } }, searchFor('010'));
    expect(now.texts('.foms-urgent-order__hit-name')).toEqual(['홍길동', '이영희', '주문 #22', '홍길동 1', '홍길동 2', '홍길동 4', '홍길동 5', '홍길동 6']);
    expect(now.texts('.foms-urgent-order__hit-sub').slice(0, 2)).toEqual(['#3 · 010-0000-0000 · 서울', '#21 · 부산']);
  });

  const failures: Array<[string, Reply | Reply[], string]> = [
    ['없음', found({}), '"없는 글" 에 맞는 주문이 없어요.'],
    ['묶음이 빔', { body: { success: true, data: null } }, '"없는 글" 에 맞는 주문이 없어요.'],
    ['거절', { status: 500, body: { success: true } }, '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.'],
    ['실패라고 답함', { body: { success: false } }, '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.'],
    ['빈 답', { body: null }, '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.'],
    ['JSON 이 아님', {}, '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.'],
    ['연결 안 됨', [], '주문을 찾지 못했어요. 잠시 뒤 다시 적어 주세요.'],
  ];
  it.each(failures)('줄이 없을 때: %s', async (_name, reply, text) => {
    expect((await same({ replies: { [search('없는 글')]: reply } }, searchFor('없는 글'))).texts(`${AT.results} > *`)).toEqual([text]);
  });

  it.each([['찾은 줄', found({ order: hits(1) })], ['오류', { status: 500 }]])('늦게 온 답은 버린다: %s', async (_name, reply) => {
    const now = await same({ replies: { [search('먼저')]: { ...reply, after: 500 }, [search('나중')]: found({ order: hits(2) }) } }, async (page) => {
      await searchFor('먼저')(page);
      await page.type(AT.query, '나중');
      await page.wait(200);
      await page.wait(500);
      page.note('나중 것', AT.results);
      await page.type(AT.query, '먼저');
      await page.wait(200);
      await page.type(AT.query, '');
      await page.wait(500);
    });
    expect(picked(now.log, '나중 것')[0]![0]).toContain('홍길동 2');
    expect(now.text(AT.results)).toBe('');
  });

  it('창에 결과 자리가 없어도 멈추지 않는다', async () => {
    await same({ modal: false, page: `<div id="fomsUrgentCallModal"><input data-foms-urgent-order-q><b data-foms-urgent-order-add></b></div>`, replies: { [search('홍길')]: found({ order: hits(1) }) } }, async (page) => {
      await searchFor('홍길')(page);
      await searchFor('없음')(page);
      await page.type(AT.query, '');
    });
  });
});

describe('고른 주문', () => {
  const reply = { [search('홍길')]: found({ order: [{ order_id: 21, title: '#21 · 홍길동' }] }), [CALL]: { body: { success: true } } };

  it('찾은 줄을 누르면 고르고, 그 번호로 보낸다', async () => {
    const now = await same({ replies: reply }, async (page) => {
      await searchFor('홍길')(page);
      await page.click('.foms-urgent-order__hit-name');
      await page.call('fomsUrgentOrder', 'get');
      await page.click(AT.person(1));
      await page.type(AT.message, '확인');
      await page.click(AT.send);
    });
    expect(now.text(AT.orderLabel)).toBe('#21 홍길동');
    expect(now.sent).toEqual(['{"target_user_ids":[1],"message":"확인","order_id":21}']);
  });

  it('빼고 다시 찾으면 앞서 적은 글과 줄이 비어 있다', async () => {
    const now = await same({ replies: reply }, async (page) => {
      await searchFor('홍길')(page);
      await page.click(AT.hit);
      await page.click(AT.clearOrder);
      await page.call('fomsUrgentOrder', 'get');
      await page.click(AT.addOrder);
    });
    expect(now.hidden(AT.picked)).toBe(true);
    expect(now.text(AT.results)).toBe('');
  });

  const names: Array<[string, Reply | Reply[], string]> = [
    ['찾음', found({ drawing: [{ order_id: 71, title: '이영희' }, { order_id: '7', title: '#7 · 홍길동' }] }), '#7 홍길동'],
    ['이름이 빔', found({ order: [{ order_id: 7, title: '' }] }), '#7'],
    ['그 번호가 없음', found({ order: [{ order_id: 71, title: '이영희' }] }), '#7'],
    ['빈 답', { body: null }, '#7'],
    ['연결 안 됨', [], '#7'],
  ];
  it.each(names)('이름을 모르는 주문은 번호로 찾아 채운다: %s', async (_name, answer, label) => {
    const now = await same({ replies: { [search('7')]: answer } }, async ({ call }) => { await call('fomsUrgentCall', 'open', { orderId: 7 }); });
    expect(now.text(AT.orderLabel)).toBe(label);
  });

  it('이름을 찾는 사이 주문을 바꾸면 늦게 온 이름을 붙이지 않는다', async () => {
    const now = await same({ replies: { [search('7')]: { ...found({ order: [{ order_id: 7, title: '홍길동' }] }), after: 100 } } }, async ({ call, wait }) => {
      await call('fomsUrgentOrder', 'set', { id: 7 });
      await call('fomsUrgentOrder', 'set', { id: 8, label: '#8 이영희' });
      await wait(100);
      await call('fomsUrgentOrder', 'get');
      await call('fomsUrgentOrder', 'set', { id: 7 });
      await call('fomsUrgentOrder', 'clear');
      await wait(100);
      await call('fomsUrgentOrder', 'get');
    });
    expect(picked(now.log, 'fomsUrgentOrder.get')).toEqual([[{ id: '8', label: '#8 이영희' }], [null]]);
    expect(now.hidden(AT.picked)).toBe(true);
  });

  it('다른 스크립트가 넣는 주문은 숫자 번호만 받는다', async () => {
    await same({}, async ({ call }) => {
      for (const order of [null, { id: null }, { id: '12a' }, { id: -1 }, { id: '12', label: '#12 홍길동' }, { id: 5, label: '' }]) {
        await call('fomsUrgentOrder', 'set', order);
        await call('fomsUrgentOrder', 'get');
      }
    });
  });
});
