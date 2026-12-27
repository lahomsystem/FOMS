/** 지도 옆 주문 목록과 상세 칸이 옛 화면과 같게 보이고 움직이는지 본다. */

import { describe, expect, it } from 'vitest';
import type { ListOrder } from '../../../frontend/site_map/page/state';
import { textOf } from '../support/screen';
import { cut, delayed, json, page as htmlPage, type Reply } from '../support/server';
import { bothWays, openOrderPage, rest } from './support/order-page';

const ORDERS: ListOrder[] = [
  {
    id: 1, customer_name: '홍길동', phone: '010-0000-0001', address: "서울 '가' 1\\2 <b>", product: '붙박이장 & 책장',
    status: 'MEASURED', measurement_time: '10:00', manager_name: '김철수', conversion_status: 'success', latitude: 37, longitude: 127,
  },
  { id: 2, customer_name: '이영희', status: 'AS_RECEIVED', conversion_status: 'failed', address: '없는 주소' },
  { id: 3, status: '새 상태', conversion_status: 'pending', address: null, manager_name: '' },
];
const AS_ORDERS: ListOrder[] = [
  { id: 1, customer_name: '홍길동', phone: '010-0000-0001', address: '서울 1', as_bucket: 'overdue', as_bucket_label: '지남', as_billing_badge: 'paid', as_visit_date: '2026-01-02', as_visit_dday: -3, as_content_preview: '문짝 <처짐>', as_recent_log_preview: '전화함', as_availability_label: '평일 오후' },
  { id: 2, as_visit_date: '2026-01-05', as_visit_dday: 0, conversion_status: 'failed' },
  { id: 3, as_visit_date: '2026-01-08', as_visit_dday: 3, conversion_status: 'pending' },
  { id: 4, as_visit_date: '2026-01-09', as_visit_dday: 4 },
  { id: 5, as_visit_date: '2026-01-09', as_visit_dday: null, as_billing_badge: 'free' },
];
const FULL = {
  parties: { customer: { name: '홍길동', phone: '010-0000-0001', phone_note: '저녁에 <전화>' }, manager: { name: '김철수', names: ['이영희', '김철수'] } },
  site: { address_full: '서울 1', address_main: '서울', address_note: '뒷문' },
  schedule: { measurement: { date: '2026-01-02', time: '10:00', note: '사다리' }, construction: { date: '2026-01-09' } },
  items: [
    { product_name: '붙박이장', spec: '100x60*200', internal: '선반', color: '흰색' },
    { name: '책장', spec_width: 80, spec: '1x2x3' },
    { spec: '맞춤' },
  ],
};

function detailAnswers(id: number, structured: Reply): Record<string, Reply> {
  return {
    [`GET /api/orders/${id}/structured`]: structured,
    [`GET /api/orders/${id}/attachments`]: () => json({ success: true, attachments: [] }),
  };
}

const content = (sd: unknown): Reply => () => json({ success: true, structured_data: sd });

describe('목록', () => {
  it.each(['measurement', 'shipment', 'as'])('카드가 옛 화면과 같다 (%s)', async (dashboard) => {
    const { old, now } = await bothWays({ dashboard, orders: dashboard === 'as' ? AS_ORDERS : ORDERS }, () => undefined);
    expect(now).toEqual(old);
  });

  it('카드에 주문 내용을 글자 그대로 적는다', async () => {
    await openOrderPage('새것', { orders: ORDERS });
    expect(textOf(document, '.order-item .order-status')).toBe('실측');
    expect(textOf(document, '.order-item .order-info')).toContain("서울 '가' 1\\2 <b>");
    expect(textOf(document, '.geocode-failed .geocode-failed-badge')).toBe('주소오류');
    expect(textOf(document, '.geocode-pending .status-badge')).toBe('새 상태');
  });

  it('AS 카드에 방문일까지 남은 날을 적는다', async () => {
    await openOrderPage('새것', { dashboard: 'as', orders: AS_ORDERS });
    expect([...document.querySelectorAll('.as-dday')].map((day) => day.textContent)).toEqual(['3일 지남', 'D-DAY', 'D-3', 'D-4']);
  });

  it.each([[[]], [null]])('주문이 없으면 없다고 적는다 (%j)', async (orders) => {
    const { old, now } = await bothWays({ orders: ORDERS }, (page) => page.redraw(orders));
    expect(now).toEqual(old);
    expect(textOf(document, '.empty-state')).toBe('표시할 주문이 없습니다.');
  });
});

describe('주문 고르기', () => {
  it('카드를 누르면 표시하고 상세를 연다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: detailAnswers(1, content(FULL)) }, async (page, note) => {
      await page.press('.order-item .order-id');
      note();
      page.redraw();
    });
    expect(now).toEqual(old);
    expect(log).toEqual(['요청: GET /api/orders/1/structured {}', '요청: GET /api/orders/1/attachments {}']);
    expect(document.querySelector('.order-item.selected .order-id')?.textContent).toBe('#1');
    expect(textOf(document, '#order-detail-content')).toContain('김철수, 이영희');
  });

  it('닫기 단추를 누르면 상세를 닫고 고른 표시를 지운다', async () => {
    const { old, now } = await bothWays({ orders: ORDERS, answers: detailAnswers(1, content(FULL)) }, async (page, note) => {
      await page.press('.order-item');
      await page.press('.order-detail-header button');
      note();
      page.redraw();
    });
    expect(now).toEqual(old);
    expect(document.querySelector('.order-item.selected')).toBeNull();
    expect(document.getElementById('order-detail-panel')!.style.display).toBe('none');
  });

  it('상세를 받기 전에 칸부터 보인다', async () => {
    const late = delayed();
    const page = await openOrderPage('새것', { orders: ORDERS, answers: detailAnswers(1, () => late.reply) });
    await page.press('.order-item');
    expect(document.getElementById('order-detail-panel')!.style.display).toBe('block');
    expect(textOf(document, '#order-detail-content')).toBe('로딩 중...');
    late.send(json({ structured_data: FULL }));
    await rest();
    expect(textOf(document, '#order-detail-content')).toContain('홍길동');
  });

  it('떠난 뒤에는 누르기를 받지 않는다', async () => {
    const page = await openOrderPage('새것', { orders: ORDERS });
    const { startOrderList } = await import('../../../frontend/site_map/page/order-list');
    const other = document.createElement('div');
    other.innerHTML = '<div id="order-list-content"><div class="order-item" data-map-action="select" data-order-id="9"></div></div><div id="order-detail-panel"></div>';
    const leaving = new AbortController();
    startOrderList(other, leaving.signal);
    leaving.abort();
    other.querySelector<HTMLElement>('.order-item')!.click();
    expect(page.log).toEqual([]);
    expect(document.getElementById('order-detail-panel')!.style.display).toBe('none');
  });
});

describe('상세 내용', () => {
  it.each([
    ['다 적힌 주문', FULL],
    ['빈 주문', null],
    ['담당자가 글로 적힌 주문', { parties: { manager: '김철수/이영희, 홍길동' }, site: { address_main: '서울' }, items: [] }],
    ['목록에 없는 담당자', { parties: { manager: { name: '홍길동', names: ['이영희'] } }, schedule: { measurement: { date: '-', time: '10:00' }, construction: { time: '09:00' } } }],
    ['담당자가 둘 적힌 주문', { parties: { manager: { name: '김철수\n이영희', names: ['이영희', '김철수'] } } }],
  ])('옛 화면과 같다: %s', async (_name, sd) => {
    const { old, now } = await bothWays({ orders: ORDERS, answers: detailAnswers(1, content(sd)) }, (page) => page.press('.order-item'));
    expect(now).toEqual(old);
  });

  it('한 줄로 적힌 규격을 폭 · 깊이 · 높이로 나눈다', async () => {
    const page = await openOrderPage('새것', { orders: ORDERS, answers: detailAnswers(1, content(FULL)) });
    await page.press('.order-item');
    const rows = [...document.querySelectorAll('tbody tr')].map((row) => [...row.children].map((cell) => cell.textContent));
    expect(rows).toEqual([
      ['붙박이장', '100', '60', '200', '선반', '흰색'],
      ['책장', '80', '-', '-', '-', '-'],
      ['-', '-', '-', '-', '-', '-'],
    ]);
  });

  it('받지 못하면 까닭을 적는다', async () => {
    const { old, now } = await bothWays({ orders: ORDERS, answers: detailAnswers(1, () => cut) }, (page) => page.press('.order-item'));
    expect(now).toEqual(old);
    expect(textOf(document, '#order-detail-content')).toBe('로드 실패: Failed to fetch');
  });
});

describe('AS 회차 기록', () => {
  const answers: Record<string, Reply> = {
    'GET /erp/as/timeline/1': () => () => new Response('<p class="round">1회차</p>'),
    'GET /erp/as/timeline/2': () => htmlPage(500),
  };

  it('카드 아래에 펼치고, 안을 눌러도 접히지 않고, 다시 누르면 접는다', async () => {
    const { old, now, log } = await bothWays({ dashboard: 'as', orders: AS_ORDERS, answers }, async (page, note) => {
      await page.press('.order-item');
      note();
      await page.press('.round');
      note();
      await page.press('.order-item');
    });
    expect(now).toEqual(old);
    expect(now[1]).toContain('1회차');
    expect(now[2]).toContain('1회차');
    expect(document.querySelector('.as-card-chart')).toBeNull();
    expect(log).toEqual(['요청: GET /erp/as/timeline/1 {"readonly":"1"}']);
  });

  it('다른 카드를 누르면 앞 카드를 접고, 받지 못하면 다시 눌러 달라고 적는다', async () => {
    const { old, now } = await bothWays({ dashboard: 'as', orders: AS_ORDERS, answers }, async (page) => {
      await page.press('.order-item');
      await page.press('.order-item', 1);
    });
    expect(now).toEqual(old);
    expect(document.querySelectorAll('.as-card-chart')).toHaveLength(1);
    expect(textOf(document, '.as-card-chart')).toBe('기록을 불러오지 못했습니다. 다시 눌러주세요.');
  });
});
