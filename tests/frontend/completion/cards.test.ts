/** 폰에서 시공 기사와 영업이 보는 카드. */

import { expect, it } from 'vitest';
import { need, press, textOf, textsOf } from '../support/screen';
import { openAs, openCompletion, order, PHONE_LIST, photos } from './completion-screen';
import type { Order } from '../../../frontend/completion/lib/types';

const VIEWER = '.foms-cmp-viewer';
const PLACE = `${VIEWER} header i`;
const THUMBS = `${PHONE_LIST} .foms-cmp-card .foms-cmp-thumb`;

function openField(...orders: Order[]) {
  return openCompletion({ view: 'field' }, { orders });
}

it('사진이 다섯 장이면 세 장을 보이고 넷째 칸에 남은 장수를 적는다', async () => {
  const { root } = await openField(order({ photo_count: 5, construction_photos: photos(['가', '나', '다', '라', '마']) }));

  expect(textsOf(root, THUMBS)).toEqual(['', '', '', '+2']);
  await press(root, `${THUMBS}.is-more`);
  expect(textOf(document, PLACE)).toBe('4 / 5장');
});

it('네 장이면 네 장을 모두 보이고, 동영상 칸에는 재생 표시를 둔다', async () => {
  const { root } = await openField(order({
    photo_count: 4, construction_photos: [...photos(['영상'], { file_type: 'VIDEO/mp4' }), ...photos(['나', '다', '라'])],
  }));

  expect(textsOf(root, THUMBS)).toEqual(['▶', '', '', '']);
  expect(Array.from(root.querySelectorAll(`${THUMBS} img`), (image) => image.getAttribute('src')))
    .toEqual(['/small/나', '/small/다', '/small/라']);
});

it('오늘 끝낸 집은 완료를 누른 차례로 놓고, 어제 미리 눌러 둔 집은 맨 앞에 둔다', async () => {
  const { root } = await openField(
    order({ id: 104, completed_at: '2026-12-16T14:30:00' }),
    order({ id: 103, completed_at: '2026-12-16T14:30:00' }),
    order({ id: 102, completed_at: '2026-12-16T09:10:00' }),
    order({ id: 101, completed_at: '2026-12-15T18:00:00' }),
  );

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__no`)).toEqual(['#101', '#102', '#103', '#104']);
});

it('오늘 카드에 언제 끝냈는지, AS 였으면 무엇을 고쳤는지 적는다', async () => {
  const { root } = await openField(
    order({ worker_count: 2 }),
    order({ id: 102, status: 'AS_COMPLETED', as_completed_date: '2026-12-16', completed_at: '2026-12-16T15:00:00', as_content_text: '경첩 교체' }),
  );

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__posted`)).toEqual(['오늘 14:30 완료', '오늘 15:00 AS 완료 · 경첩 교체']);
  expect(textOf(root, `${PHONE_LIST} .foms-cmp-card__crew`)).toBe('2명 · 시험기사가');
});

it('사진이 없는 집은 사진 보기를 누를 수 없다', async () => {
  const { root } = await openField(order({ photo_count: 0 }));

  const button = need<HTMLButtonElement>(root, `${PHONE_LIST} [data-cmp-view="101"]`);

  expect(button.disabled).toBe(true);
  expect(textOf(root, `${PHONE_LIST} [data-cmp-view="101"]`)).toBe('사진 없음');
});

it('AS 카드에서 바로 전화를 걸고 길을 찾는다', async () => {
  const { root } = await openField(openAs());

  const links = Array.from(root.querySelectorAll(`${PHONE_LIST} .is-as .foms-cmp-actions a`), (link) => link.getAttribute('href'));

  expect(links).toEqual(['tel:01000000000', `https://map.kakao.com/link/search/${encodeURIComponent('서울 어딘가 1')}`]);
  expect(textOf(root, `${PHONE_LIST} .is-as .foms-cmp-fix__body`)).toBe('문짝이 안 닫힘');
});

it('전화번호나 주소가 없으면 전화와 길찾기를 누를 수 없다', async () => {
  const { root } = await openField(openAs({ phone: null, address: '' }));

  const buttons = Array.from(root.querySelectorAll<HTMLButtonElement>(`${PHONE_LIST} .is-as .foms-cmp-actions > *`));

  expect(buttons.map((button) => [button.textContent?.trim(), button.disabled])).toEqual([['전화', true], ['길찾기', true]]);
});

it('AS 사진은 올린 사람끼리 묶고, 누르면 바로 그 사진이 열린다', async () => {
  const { root } = await openField(openAs({
    construction_photos: [
      ...photos(['도면'], { category: 'as' }), ...photos(['현장'], { category: 'as', uploader_side: 'installer' }),
    ],
  }));
  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-asgroup__title`)).toEqual(['시공자가 올린 사진 1장', 'AS 담당이 올린 AS 도면 1장']);

  await press(root, `${PHONE_LIST} .foms-cmp-asgroup .foms-cmp-thumb`);

  expect(need(document, `${VIEWER} .foms-cmp-viewer__frame img`).getAttribute('data-full')).toBe('/full/현장');
});

it('제품 이름을 따로 줄이지 않은 집은 제품 요약을 보인다', async () => {
  const { root } = await openCompletion({ view: 'sales' }, {
    orders: [order({ items_label: '', product_summary: '주방 상판 외 1' }), order({ id: 100 })],
  });

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__sub`)).toEqual(['주방 상판 외 1', '붙박이장 3통']);
});

it('영업이 AS 카드를 누르면 AS 사진이 열린다', async () => {
  const { root } = await openCompletion({ view: 'sales' }, {
    orders: [openAs({ completed_at: '2026-12-01T10:00:00', construction_photos: [...photos(['시공']), ...photos(['고장'], { category: 'as' })] })],
  });
  await press(root, '[data-tab="as"]');

  await press(root, `${PHONE_LIST} [data-cmp-view="201"]`);

  expect(need(document, `${VIEWER} .foms-cmp-viewer__frame img`).getAttribute('data-full')).toBe('/full/고장');
});

it('재시공 중인 집은 끝난 집에서 빼고 재시공 묶음에 재방문 날이 빠른 차례로 보인다', async () => {
  const { root } = await openField(
    order({ id: 103, remake: { label: '상판', visit_date: '2026-12-22', visit_label: '12/22 (화)' } }),
    order({ id: 102, remake: { label: '서랍' } }),
    order({ id: 101, remake: { label: '문짝', visit_date: '2026-12-18', visit_label: '12/18 (금)', items_text: '문짝 2개' } }),
  );

  expect(textsOf(root, '[data-cmp-tabs] .foms-cmp-tab__num')).toEqual(['0', '0', '0', '3']);
  await press(root, '[data-tab="remake"]');
  expect(textsOf(root, `${PHONE_LIST} .is-remake .foms-cmp-card__when`)).toEqual(['12/18 (금) 재방문', '12/22 (화) 재방문', '재방문 날짜 미정']);
  expect(textsOf(root, `${PHONE_LIST} .is-remake .foms-cmp-chip`)[0]).toBe('재시공 · 문짝');
});

it('이름이나 고칠 것에 꺾쇠가 들어 있어도 적힌 글자 그대로 보인다', async () => {
  const { root } = await openField(openAs({ customer_name: '<b>시험</b> & 손님', as_content_text: '<img src="x"> 자리' }));

  expect(textOf(root, `${PHONE_LIST} .is-as .foms-cmp-card__name`)).toContain('<b>시험</b> & 손님');
  expect(textOf(root, `${PHONE_LIST} .is-as .foms-cmp-fix__body`)).toBe('<img src="x"> 자리');
});

it('공동 시공한 집은 폰 카드에 기사마다 맡은 제품을 적는다', async () => {
  const { root } = await openField(order({
    worker_count: 2, worker_items: [{ name: '시험기사가', items: ['안방장'] }, { name: '시험기사나', items: ['신발장'] }],
  }));

  expect(textsOf(root, `${PHONE_LIST} .foms-cmp-card__crew .foms-cmp-who`)).toEqual(['시험기사가 안방장', '시험기사나 신발장']);
});
