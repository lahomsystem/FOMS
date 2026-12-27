/** 지도에서 담당자와 주소를 고치는 일이 옛 화면과 같은지 본다. */

import { describe, expect, it } from 'vitest';
import type { ListOrder } from '../../../frontend/site_map/page/state';
import { textOf } from '../support/screen';
import { cut, json, type Reply } from '../support/server';
import { bothWays, openOrderPage, rest, type OrderPage } from './support/order-page';

const ORDERS: ListOrder[] = [
  { id: 1, customer_name: '홍길동', address: '서울 1', status: 'MEASURED', manager_name: '김철수', conversion_status: 'success', latitude: 37, longitude: 127 },
  { id: 2, customer_name: '이영희', address: '없는 <주소>', status: 'MEASURED', conversion_status: 'failed' },
  { id: 3, status: 'MEASURED', conversion_status: 'pending', address: '' },
];
const MANAGERS = ['김철수', '이영희'];
const SAVE_MANAGER = 'POST /api/erp/measurement/update/1';
const SEARCH = 'GET /api/address/search';
const SAVE_ADDRESS = 'POST /api/orders/1/update_address';
const INPUT = '.map-manager-edit__input';
const ok: Reply = () => json({ success: true });

const REFUSALS: [string, Reply, string][] = [
  ['message 로 온 까닭', () => json({ success: false, message: '잠긴 주문' }), '잠긴 주문'],
  ['error 로 온 까닭', () => json({ success: false, error: '권한 없음' }, 403), '권한 없음'],
  ['까닭 없는 403', () => json({}, 403), '권한 또는 요청 검증 실패(403). 페이지를 새로고침한 뒤 다시 시도해 주세요.'],
  ['까닭 없는 401', () => json({}, 401), '로그인이 필요합니다. 페이지를 새로고침해 주세요.'],
  ['읽지 못한 답', () => () => new Response('<h1>오류</h1>', { status: 500 }), '서버 오류(500)'],
];

const openManager = (page: OrderPage): Promise<void> => page.press('.btn-map-assign-manager');

describe('담당자 고치기', () => {
  it.each([[MANAGERS], [[]]])('이름 자리에 입력 칸을 열고 Esc 로 되돌린다 (%j)', async (managers) => {
    const { old, now } = await bothWays({ orders: ORDERS, managers }, async (page, note) => {
      await openManager(page);
      note();
      page.type(INPUT, ' ');
      note();
      await page.press('.btn-map-assign-manager', 1);
      note();
      await page.key(INPUT, 'Escape');
    });
    expect(now).toEqual(old);
    expect(now[1]).toContain('map-manager-edit-wrap');
    expect(document.getElementById('map-manager-edit-wrap')).toBeNull();
  });

  it('엔터로 저장하고 목록의 이름을 바꾸고 지도를 다시 받는다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, managers: MANAGERS, answers: { [SAVE_MANAGER]: ok } }, async (page, note) => {
      await openManager(page);
      page.type(INPUT, ' 이영희 ');
      await page.key(INPUT, 'Enter');
      note();
      page.redraw();
    });
    expect(now).toEqual(old);
    expect(log).toEqual([`요청: ${SAVE_MANAGER} {"field":"manager","value":"이영희"}`, '지도 다시 받기']);
    expect(textOf(document, '.map-manager-name')).toBe('이영희');
  });

  it.each(['clear', 'save'])('단추를 손가락으로 눌러도 한 번만 저장한다 (%s)', async (action) => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SAVE_MANAGER]: ok } }, async (page) => {
      await openManager(page);
      const button = document.querySelector<HTMLElement>(`[data-map-manager-action="${action}"]`)!;
      await page.pointer(`[data-map-manager-action="${action}"]`);
      button.click();
      await rest();
    });
    expect(now).toEqual(old);
    expect(log.filter((line) => line.startsWith('요청'))).toHaveLength(1);
    expect(textOf(document, '.map-manager-name')).toBe(action === 'clear' ? '-' : '김철수');
  });

  it('누르기만 와도 저장한다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SAVE_MANAGER]: ok } }, async (page) => {
      await openManager(page);
      await page.press('[data-map-manager-action="save"]');
    });
    expect(now).toEqual(old);
    expect(log).toHaveLength(2);
  });

  it('목록에서 고른 이름을 저장한다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, managers: MANAGERS, answers: { [SAVE_MANAGER]: ok } }, async (page, note) => {
      await openManager(page);
      await page.press('[data-map-manager-action="list"]');
      note();
      await page.press('.map-manager-dropdown__item', 1);
    });
    expect(now).toEqual(old);
    expect(now[1]).toContain('map-manager-dropdown');
    expect(document.getElementById('map-manager-dropdown')).toBeNull();
    expect(log[0]).toContain('"value":"이영희"');
  });

  it('목록 바깥을 누르면 목록만 닫고 입력 칸으로 돌아간다', async () => {
    const { old, now } = await bothWays({ orders: ORDERS, managers: MANAGERS }, async (page, note) => {
      await openManager(page);
      await page.press('[data-map-manager-action="list"]');
      await rest(40);
      await page.pointer('.map-manager-dropdown__item');
      note();
      await page.pointer('.order-list-header');
    });
    expect(now).toEqual(old);
    expect(now[1]).toContain('map-manager-dropdown__item');
    expect(document.getElementById('map-manager-dropdown')).toBeNull();
    expect(document.activeElement?.className).toContain('map-manager-edit__input');
  });

  it('상세가 열린 주문이면 상세도 다시 받는다', async () => {
    const answers: Record<string, Reply> = {
      [SAVE_MANAGER]: ok,
      'GET /api/orders/1/structured': () => json({ structured_data: {} }),
      'GET /api/orders/1/attachments': () => json({ attachments: [] }),
    };
    const { old, now, log } = await bothWays({ orders: ORDERS, answers }, async (page) => {
      await page.press('.order-item .order-id');
      await openManager(page);
      await page.key(INPUT, 'Enter');
    });
    expect(now).toEqual(old);
    expect(log.filter((line) => line.includes('/structured'))).toHaveLength(2);
  });

  it.each(REFUSALS)('저장하지 못하면 까닭을 알린다: %s', async (_name, reply, reason) => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SAVE_MANAGER]: reply } }, async (page) => {
      await openManager(page);
      await page.key(INPUT, 'Enter');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toBe(`알림: 담당자 저장 실패: ${reason}`);
  });

  it('담당자 저장 중 연결이 끊기면 알린다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SAVE_MANAGER]: () => cut } }, async (page) => {
      await openManager(page);
      await page.key(INPUT, 'Enter');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toBe('알림: 담당자 저장 오류: Failed to fetch');
  });
});

const FOUND: Reply = () => json({
  success: true,
  results: [
    { road_address_name: '서울 길 1', building_name: '<가> 빌딩', region_3depth_name: '나동' },
    { address_name: '서울 2' },
    {},
  ],
});

async function openAddress(page: OrderPage, index = 0): Promise<void> {
  await page.press('.btn-edit-address', index);
  await rest(320);
}

describe('주소 고치기', () => {
  it.each([0, 1, 2])('창을 열고 지금 주소로 찾는다 (%i번째 주문)', async (index) => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND } }, async (page, note) => {
      await page.press('.btn-edit-address', index);
      note();
      await rest(320);
    });
    expect(now).toEqual(old);
    expect(log[0]).toBe('창 열기');
    expect(log).toHaveLength(index === 2 ? 1 : 2);
  });

  it('찾은 주소를 고르고 상세주소를 붙여 저장한다', async () => {
    const saved: Reply = () => json({ success: true, conversion_status: 'success', latitude: 37.5, longitude: 127.5 });
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND, [SAVE_ADDRESS]: saved } }, async (page, note) => {
      await openAddress(page);
      await page.press('#map-address-results button', 1);
      await page.press('#map-address-results button');
      note();
      page.type('#map-address-detail', ' 101호 ');
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log).toContain(`요청: ${SAVE_ADDRESS} {"address":"서울 길 1, <가> 빌딩 101호"}`);
    expect(log.slice(-3)).toEqual(['지도 다시 받기', '창 닫기', '알림: 주소가 성공적으로 수정되었습니다.\n\n지도에 마커가 표시됩니다.']);
    expect(textOf(document, '.order-info')).toContain('서울 길 1, <가> 빌딩 101호');
  });

  it.each([
    ['좌표를 찾는 중', { geocode_queued: true }, '지오코딩은 백그라운드에서'],
    ['좌표를 못 찾음', { conversion_status: 'failed' }, '좌표 변환에 실패했습니다'],
  ])('저장 뒤 좌표 형편에 맞게 알린다: %s', async (_name, extra, text) => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND, [SAVE_ADDRESS]: () => json({ success: true, ...extra }) } }, async (page) => {
      await openAddress(page);
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toContain(text);
  });

  it.each([
    ['까닭이 온 실패', () => json({ success: false, message: '잠시 뒤에' }), '잠시 뒤에'],
    ['까닭 없는 실패', () => json({ success: false }), '검색 실패'],
    ['없는 주소', () => json({ success: true, results: [] }), '검색 결과가 없습니다. 다른 검색어로 시도하거나 직접 입력하세요.'],
    ['끊긴 연결', () => cut, '검색 실패: Failed to fetch'],
  ] as [string, Reply, string][])('찾지 못하면 창에 적는다: %s', async (_name, reply, text) => {
    const { old, now } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: reply } }, (page) => openAddress(page));
    expect(now).toEqual(old);
    expect(textOf(document, '#map-address-status')).toBe(text);
  });

  it('검색 단추와 엔터로 다시 찾고, 빈칸이면 찾지 않는다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND } }, async (page, note) => {
      await openAddress(page, 2);
      await page.press('#map-address-search-btn');
      note();
      page.type('#map-address-query', ' 부산 ');
      await page.press('#map-address-search-btn');
      page.type('#map-address-query', '대구');
      await page.key('#map-address-query', 'Enter');
      await page.key('#map-address-query', 'a');
    });
    expect(now).toEqual(old);
    expect(now[1]).toContain('검색어를 입력하세요.');
    expect(log.slice(1)).toEqual([`요청: ${SEARCH} {"q":"부산","size":"10"}`, `요청: ${SEARCH} {"q":"대구","size":"10"}`]);
  });

  it('주문이나 주소가 없으면 저장하지 않는다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS }, async (page) => {
      await page.press('#map-address-apply-btn');
      await openAddress(page, 2);
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log).toEqual(['알림: 주문 ID가 없습니다.', '창 열기', '알림: 주소를 입력하거나 검색 결과에서 선택해주세요.']);
  });

  it('확인 창에서 취소하면 저장하지 않는다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, agree: false, answers: { [SEARCH]: FOUND } }, async (page) => {
      await openAddress(page);
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toBe('물음: 주문 #1의 주소를 다음으로 수정하시겠습니까?\n\n서울 1');
  });

  it.each(REFUSALS)('주소를 저장하지 못하면 까닭을 알린다: %s', async (_name, reply, reason) => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND, [SAVE_ADDRESS]: reply } }, async (page) => {
      await openAddress(page);
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toBe(`알림: 주소 수정 실패: ${reason}`);
    expect(textOf(document, '#map-address-status')).toBe(`오류: ${reason}`);
    expect(document.querySelector<HTMLButtonElement>('#map-address-apply-btn')!.disabled).toBe(false);
  });

  it('주소 저장 중 연결이 끊기면 알린다', async () => {
    const { old, now, log } = await bothWays({ orders: ORDERS, answers: { [SEARCH]: FOUND, [SAVE_ADDRESS]: () => cut } }, async (page) => {
      await openAddress(page);
      await page.press('#map-address-apply-btn');
    });
    expect(now).toEqual(old);
    expect(log.slice(-1)[0]).toBe('알림: 주소 수정 중 오류가 발생했습니다: Failed to fetch');
  });

  it('떠난 뒤에는 주소 창 단추를 받지 않는다', async () => {
    const page = await openOrderPage('새것', { orders: ORDERS });
    const { startAddressEdit } = await import('../../../frontend/site_map/page/address-edit');
    const leaving = new AbortController();
    startAddressEdit(leaving.signal);
    leaving.abort();
    await page.press('#map-address-search-btn');
    await page.press('#map-address-apply-btn');
    expect(page.log).toEqual(['알림: 주문 ID가 없습니다.']);
  });
});
