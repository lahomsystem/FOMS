/** 시험에 쓰는 지어낸 자료. 이름에 따옴표와 꺾쇠를 넣어 둔다. */
import type { CatalogCategory, CatalogProduct } from '../../../frontend/estimate_catalog/page-data';
import type { Answering, Reply } from './twin';

export const ODD = `문"짝' <b>&`;

export const PRODUCTS: CatalogProduct[] = [
  { id: 1, name: ODD, category: '붙박이장', brand: 'HAUD', pricing_type: '1m', price_1m: 1234567, coupon_type: 'fixed', coupon_value: 11000, quote_rule: 'floor', quote_min_mm: 1500 },
  { id: 2, name: '여닫이장', category: '', pricing_type: '30cm', price_30cm: 90000, price_1cm: 3000, coupon_type: 'percentage', coupon_value: 12.5, quote_rule: 'hinge' },
  { id: 3, name: '값 없는 장', category: null, brand: '모르는 곳', pricing_type: '30cm', price_30cm: 0, price_1cm: 0, quote_rule: '모르는 규칙', quote_min_mm: null },
];

export const OPTIONS: CatalogCategory[] = [
  { id: 10, name: '서랍', options: [{ id: 1, name: ODD, price: 45000 }, { id: 2, name: '3단', price: 0 }] },
  { id: 11, name: '빈 분류', options: [] },
  { id: 12, name: `꺾<쇠>"`, options: [{ id: 5, name: '거울', price: 12000 }] },
];

/** 번호와 자리가 엇갈리고, 번호 없는 옛 비고와 이름이 같은 비고가 있다. */
export const NOTES: CatalogCategory[] = [
  { id: 20, name: '배송', options: [{ id: 2, name: ODD }, { id: 1, name: '사다리차' }, { name: '번호 없음' }] },
  { id: 21, name: `설치"<i>`, options: [{ id: 7, name: '같은 이름' }, { id: 8, name: '같은 이름' }] },
];

/** 실패하는 여러 모습. 글이 없는 답도 있다. */
export const FAILURES: [string, Reply | '끊김'][] = [
  ['거절', { json: { success: false, message: `안 됩니다 ${ODD}` } }],
  ['까닭 없는 거절', { json: { success: false } }],
  ['성공 여부가 없는 답', { json: { message: '이상한 답' } }],
  ['400', { status: 400, json: { success: false, message: '이름이 겹칩니다.' } }],
  ['500', { status: 500, json: { success: false } }],
  ['JSON 이 아닌 500', { status: 500, text: '<h1>오류</h1>' }],
  ['빈 답', { text: 'null' }],
  ['끊김', '끊김'],
];

/** 주소의 앞머리가 맞는 요청에만 정해 둔 답을 준다. */
export function only(start: string, reply: Reply | '끊김'): Answering {
  return (request) => (request.startsWith(start) ? reply : undefined);
}
