/** 견줄 때 쓰는 지어낸 주문. */

export const main = {
  link_id: 11, role: 'main', external_id: 'P1', external_order_no: '2026000000000001', product_name: '여닫이장', option_text: '색상: 흰색 / 손잡이: 은색',
  quantity: 2, amount: 1200000, checked: false, reviewed: false, width_unit_mm: 1500, width_label: '본품', width_axes: { 몰딩: '몰딩', 문: '여닫이' },
  copy_chips: [{ value: '여닫이장', target: 'product_name' }, { value: '흰색', target: 'color' }, { value: '은색', target: 'handle' }, { value: '1500', target: '' }],
};

export const addon = {
  link_id: 12, role: 'addon', external_id: 'P2', external_order_no: '2026000000000001', product_name: '길이추가', option_text: '1cm', quantity: 12, amount: 60000,
  checked: false, reviewed: false, guess_main: 'P1', guess_reason: '같은 상품입니다', width_unit_mm: 10, width_axes: { 몰딩: '무몰딩', 문: '여닫이' }, copies: ['1cm', 5],
};

/** 본품을 정하지 못한 추가 상품. */
export const loose = { ...addon, link_id: 13, external_id: 'P3', product_name: '거울', option_text: '', amount: null, guess_main: null, guess_reason: '', width_unit_mm: null };

export const plain = {
  rows: [main, addon], mains: [{ external_id: 'P1', label: '여닫이장' }], order_no: '2026000000000001', recipient_name: '홍길동',
};

/** 다시 결제해서 네이버 주문이 둘인 주문. */
export const twice = {
  rows: [
    { ...main, superseded: true, checked: true },
    { ...addon, superseded: true },
    { ...main, link_id: 21, external_id: 'Q1', external_order_no: '2026000000000002', product_name: '미닫이장', copy_chips: null, copies: ['미닫이장'] },
    { ...addon, link_id: 22, external_id: 'Q2', external_order_no: '2026000000000002', assigned_main: 'P1', guess_main: 'Q1' },
    { ...loose, link_id: 23, external_id: 'Q3', external_order_no: '2026000000000002' },
    { ...loose, link_id: 24, external_id: 'Q4', external_order_no: '', assigned_main: 'COMMON', amount: 0, product_name: '', option_text: '' },
  ],
  mains: [{ external_id: 'P1', label: '여닫이장', qualifier: '이전 주문' }, { external_id: 'Q1', label: '미닫이장', qualifier: '이번 주문' }],
  households: [
    { order_no: '2026000000000001', label: '이전 주문', superseded: true, note: '다시 결제해서 취소된 주문입니다' },
    { order_no: '2026000000000002', label: '' },
    { order_no: '', label: '번호 없음' },
  ],
  order_nos: ['2026000000000001', '2026000000000002'], order_no: '2026000000000001',
  workbench_url: '/admin/naver-ingest/triage?link=21', workbench_order_no: '2026000000000002',
  extra_payment_count: 3, extra_payment_total: 900000, extra_payment_by_relation: { addon: { count: 1, total: 100000 }, repay: { count: 2, total: 800000 } },
  deposit_hint: { relation_label: '재결제', live_total_display: '800,000원' },
};

/** 받는 사람과 결제에 적을 것이 모두 있는 주문. */
export const full = {
  ...plain, orderer_name: '김철수', orderer_differs: true, recipient_tel2: '010-0000-0000', shipping_memo: '문 앞에\n<b>놓아 주세요</b>',
  claim_label: '취소 요청', claim_money_back: true, paid_at: '2026-09-01', pay_means: '신용카드', discount: 50000,
  coupon_count: 2, coupon_discount: 30000, coupon_seller_burden: 10000, extra_payment_count: 1, extra_payment_total: 70000,
};

export const couponView = {
  tone: 'ours', line: '쿠폰 30,000원', title: '쓴 쿠폰', note: '정산에서 빠집니다', total: '30,000원', ours: '10,000원',
  rows: [{ label: '첫 구매 쿠폰', amount: '20,000원', who: '네이버' }, { label: '스토어 쿠폰', amount: '10,000원', who: '우리' }],
};

interface Item {
  name?: string;
  color?: string;
  specs?: number;
  className?: string;
  /** 줄에 적는 번호. 빈 글이면 적지 않는다. */
  index?: string;
}

/** 주문 폼의 제품 줄들. 칸의 id 는 `이름-줄 번호` 다. */
export function items(...rows: Item[]): string {
  return rows.map(({ name = '', color = '', specs = 1, className = '', index }, at) => {
    const spec = Array.from({ length: specs }, (_, row) => `<div class="erp-spec-row"><input id="w-${at}-${row}" data-erp="spec_width" data-spec-row="${row}"></div>`).join('');
    const mark = index === '' ? '' : `data-item-index="${index ?? at}"`;
    return `<div class="erp-item-row ${className}" ${mark}><input id="name-${at}" data-erp="product_name" value="${name}">
      <input id="color-${at}" data-erp="color" value="${color}"><input id="handle-${at}" data-erp="handle" value="상담">${spec}</div>`;
  }).join('');
}
