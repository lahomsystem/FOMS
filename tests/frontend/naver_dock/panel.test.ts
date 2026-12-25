/** 네이버 창에 그려지는 것이 옛 화면과 같은지 본다. */

import { expect, test } from 'vitest';
import { addon, couponView, full, items, loose, main, plain, twice } from './samples';
import { newPicture, same } from './twin';

const without = <T extends object>(row: T, ...names: string[]): object =>
  Object.fromEntries(Object.entries(row).filter(([name]) => !names.includes(name)));

const bare = { rows: [main], mains: [{ external_id: 'P1', label: '여닫이장' }] };

test.each<[string, unknown]>([
  ['보통 주문', plain],
  ['다시 결제한 주문', twice],
  ['적을 것이 모두 있는 주문', full],
  ['아무것도 적히지 않은 주문', bare],
  ['거부된 반품', { ...bare, claim_label: '반품 거부', claim_money_back: false }],
  ['돈을 돌려주는지 글로 온 답', { ...bare, claim_label: '취소', claim_money_back: 'true' }],
  ['네이버가 모두 낸 쿠폰', { ...bare, coupon_count: 1, coupon_discount: 5000 }],
  ['받은 때만 아는 결제', { ...bare, paid_at: '2026-09-01' }],
  ['방법만 아는 결제', { ...bare, pay_means: '간편결제' }],
  ['할인만 있는 주문', { ...bare, discount: 1000 }],
  ['보조 연락처만 있는 주문', { ...bare, recipient_tel2: '010-0000-0000' }],
  ['관계를 나누지 않은 추가결제', { ...bare, extra_payment_count: 1, extra_payment_total: 70000 }],
  ['관계 하나만 온 추가결제', { ...bare, extra_payment_count: 1, extra_payment_by_relation: { repay: { count: 1 } } }],
  ['배송메모만 있는 주문', { ...bare, shipping_memo: '전화 주세요' }],
  ['주문한 사람이 다른데 받는 사람이 없는 주문', { ...bare, orderer_name: '이영희', orderer_differs: true, shipping_memo: '메모' }],
  ['받은 돈의 이름이 없는 답', { ...bare, deposit_hint: { live_total_display: '1원' } }],
  ['받은 돈의 금액이 없는 답', { ...bare, deposit_hint: { relation_label: '재결제' } }],
  ['주문번호 하나에 워크벤치 링크', { ...bare, order_no: '2026000000000001', workbench_url: '/w', workbench_order_no: '2026000000000001' }],
  ['주문번호는 둘인데 링크가 없는 주문', { ...twice, workbench_url: '' }],
  ['줄이 없는 답', { rows: [], mains: [] }],
  ['빈 답', null],
  ['깨진 답', '{'],
  ['모두 취소된 주문', { ...twice, rows: twice.rows.map((row) => ({ ...row, superseded: true })) }],
  ['모두 확인한 주문', { ...plain, rows: [{ ...main, reviewed: true, checked: true }, { ...addon, reviewed: true, checked: true }] }],
  ['모두 반영한 주문', { ...plain, rows: [{ ...main, checked: true }, { ...addon, checked: true }] }],
  ['본품을 못 정한 줄이 있는 주문', { ...plain, rows: [{ ...main, checked: true }, { ...loose, checked: true }] }],
  ['묶음 이름을 따로 준 답', { ...plain, assign_common: 'ALL', rows: [main, { ...loose, assigned_main: 'ALL' }] }],
  ['길이를 모르는 본품', { ...plain, rows: [{ ...main, width_unit_mm: null }, addon] }],
  ['길이가 줄마다 오지 않은 답', { ...plain, rows: [without(main, 'width_unit_mm'), addon], width_hints: { P1: { total_mm: 3120, formula: '3,120mm', mismatch: ['몰딩: 본품 몰딩 · 추가 무몰딩'] } } }],
  ['세어 둔 총폭도 없는 답', { ...plain, rows: [without(main, 'width_unit_mm'), addon] }],
  ['수량과 이름과 사양이 없는 길이', { ...plain, rows: [without(main, 'quantity', 'width_label', 'width_axes'), without(addon, 'quantity', 'width_axes'), { ...addon, link_id: 14, width_label: '연장' }] }],
  ['본품 길이가 0 인 주문', { ...plain, rows: [{ ...main, width_unit_mm: 0 }, addon] }],
  ['같은 사양 차이가 두 번인 주문', { ...plain, rows: [main, addon, { ...addon, link_id: 14 }] }],
  ['모르는 금액만 있는 묶음', { ...plain, rows: [{ ...main, amount: null }] }],
  ['0원과 모름이 섞인 묶음', { ...plain, rows: [{ ...main, amount: 0 }, { ...addon, amount: undefined }] }],
  ['값이 빈 단추', { ...plain, rows: [{ ...main, option_text: '', copy_chips: [null, { value: null, target: 'color' }, { value: 0 }] }, without(addon, 'copies')] }],
  ['이름이 없는 줄', { ...plain, rows: [main, { ...addon, product_name: '', option_text: '' }] }],
  ['주문번호를 모르는 줄', { ...twice, rows: twice.rows.map((row) => without(row, 'external_order_no')) }],
])('%s', async (_name, payload) => {
  await same({ payload });
  await same({ payload, width: 1400 });
});

test('본품은 주문 폼의 제품 차례로 늘어놓는다', async () => {
  const three = {
    ...plain,
    rows: ['A', 'B', 'C', 'D'].map((id, at) => ({ ...main, link_id: at, external_id: id })).concat([{ ...loose, link_id: 9 } as never]),
    mains: [{ external_id: 'A', label: '문장' }, { external_id: 'B', label: ' 옷장 ' }, { external_id: 'C', label: '옷장' }, { external_id: 'D', label: '' }],
  };
  await same({ payload: three, items: items({ name: '' }, { name: '옷장' }, { name: ' 옷장' }, { name: '문장' }) });
  await same({ payload: three, items: items({ name: '없는 것' }, { name: '문장' }) });
});

test('원본에 든 태그는 글자로만 그린다', async () => {
  const picture = await newPicture({ payload: { ...full, rows: [{ ...main, option_text: '<img src=x>' }] } });
  expect(picture).toContain('&lt;img src=x&gt;');
  expect(picture).not.toContain('<img');
});

test.each<[string, object | undefined]>([
  ['우리가 낸 쿠폰', couponView],
  ['네이버가 낸 쿠폰', { ...couponView, tone: 'naver', note: '', ours: '', title: '' }],
  ['모르는 쿠폰', { tone: 'unknown', line: '쿠폰을 확인해 주세요' }],
  ['모르는 색', { ...couponView, tone: 'red' }],
  ['쿠폰을 안 쓴 주문', undefined],
])('쿠폰: %s', async (_name, view) => {
  for (const phone of [false, true]) {
    await same({ payload: { ...plain, coupon_view: view }, phone }, async (side) => {
      await side.click('#erp-coupon-icon');
      if (document.querySelector('#erp-coupon-line button')) await side.click('#erp-coupon-line button');
      await side.click('#erp-coupon-icon');
    });
  }
});
