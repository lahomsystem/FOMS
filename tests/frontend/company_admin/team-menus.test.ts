import { beforeEach, expect, it, vi } from 'vitest';

import { startTeamMenus } from '../../../frontend/company_admin/team-menus';

/** 줄 셋(둘째는 막힘)이 든 상자 둘을 그린다. */
function draw(firstIds = '["a","b"]') {
  const box = `<div data-team-menu-box data-total="3" data-first-ids='${firstIds}'>
    <span data-team-menu-count>3개 중 1개 보임</span><div data-team-menu-alert><p>저장했습니다</p></div>
    <input type="checkbox" data-team-menu-item value="a">
    <input type="checkbox" data-team-menu-item value="b" disabled>
    <input type="checkbox" data-team-menu-item value="c" checked>
    <input type="checkbox" class="other"><button type="button" data-team-menu-first><i></i>처음 값으로</button></div>`;
  document.body.innerHTML = `<main data-page-url="/admin/team-menus">${box}${box}</main>`;
  const root = document.querySelector('main') as HTMLElement;
  startTeamMenus(root);
  const [first, second] = [...root.querySelectorAll<HTMLElement>('[data-team-menu-box]')];
  return { first: first!, second: second! };
}

const state = (box: HTMLElement) => ({
  count: box.querySelector('[data-team-menu-count]')?.textContent,
  alert: box.querySelector('[data-team-menu-alert]')?.textContent,
  picked: [...box.querySelectorAll<HTMLInputElement>('[data-team-menu-item]:checked')].map((one) => one.value),
});

beforeEach(() => history.replaceState(null, '', '/admin/team-menus'));

it('줄을 고르면 그 상자의 개수만 고치고 안내를 지운다', () => {
  const { first, second } = draw();
  first.querySelector<HTMLElement>('[value="a"]')?.click();
  expect(state(first)).toEqual({ count: '3개 중 2개 보임', alert: '', picked: ['a', 'c'] });
  expect(state(second)).toEqual({ count: '3개 중 1개 보임', alert: '저장했습니다', picked: ['c'] });
});

it('다른 칸을 고르면 아무것도 바꾸지 않는다', () => {
  const { first } = draw();
  first.querySelector<HTMLElement>('.other')?.click();
  expect(state(first).alert).toBe('저장했습니다');
});

it('처음 값으로 되돌리되 막힌 줄은 그대로 둔다', () => {
  const { first, second } = draw();
  first.querySelector<HTMLElement>('[data-team-menu-first] i')?.click();
  expect(state(first)).toEqual({ count: '3개 중 1개 보임', alert: '', picked: ['a'] });
  expect(state(second).alert).toBe('저장했습니다');
});

it('처음 값을 읽지 못하면 고른 것을 모두 풀고 기록을 남긴다', () => {
  const log = vi.spyOn(console, 'error').mockImplementation(() => undefined);
  const { first } = draw('{');
  first.querySelector<HTMLElement>('[data-team-menu-first]')?.click();
  expect(state(first).picked).toEqual([]);
  expect(log).toHaveBeenCalledOnce();
});

it.each(['/admin/team-menus?saved=CS#team-CS', '/admin/team-menus/save#team-CS'])('주소 %s 를 화면 주소로 바꾼다', (from) => {
  history.replaceState(null, '', from);
  draw();
  expect(location.pathname + location.search + location.hash).toBe('/admin/team-menus#team-CS');
});

it('이미 화면 주소면 손대지 않는다', () => {
  const change = vi.spyOn(history, 'replaceState');
  draw();
  expect(change).not.toHaveBeenCalled();
});
