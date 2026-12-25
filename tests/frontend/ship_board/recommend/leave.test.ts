/** 화면을 떠나면 본문 밖으로 옮겨 둔 창을 치우는지 본다. 남으면 스위치를 옛 코드로 돌린 뒤 같은 이름의 창이 둘이 된다. */
import { afterEach, beforeEach, expect, it } from 'vitest';
import { startRecommendations } from '../../../../frontend/ship_board/recommend/window';
import { screen, table } from './scenes';

const MODALS = ['shipmentAsRecommendModal', 'scheduleMapModal'];
const outside = (): string[] => [...document.body.children].map(({ id }) => id).filter((id) => MODALS.includes(id));

function show(markup: string): void {
  const main = document.getElementById('main-content');
  if (!main) throw new Error('본문이 없습니다.');
  main.innerHTML = markup;
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  const root = main.querySelector<HTMLElement>('.erp-dashboard-shipment');
  if (root) startRecommendations(root);
}

beforeEach(() => {
  document.body.innerHTML = '<main id="main-content"></main>';
  show(screen(table([1])));
});

afterEach(() => { show('<p>다른 화면</p>'); });

it('떠나면 옮겨 둔 창 둘을 치운다', () => {
  expect(outside()).toEqual(MODALS);
  show('<p>다른 화면</p>');
  expect(outside()).toEqual([]);
});

it('여러 번 새로 받은 뒤에 떠나도 남지 않는다', () => {
  show(screen(table([1, 2])));
  show(screen(table([3])));
  expect(outside()).toEqual(MODALS);
  show('<p>다른 화면</p>');
  expect(outside()).toEqual([]);
});

it('열어 둔 창은 치우지 않는다', () => {
  document.getElementById('shipmentAsRecommendModal')?.classList.add('show');
  show('<p>다른 화면</p>');
  expect(outside()).toEqual(['shipmentAsRecommendModal']);
  document.getElementById('shipmentAsRecommendModal')?.classList.remove('show');
});
