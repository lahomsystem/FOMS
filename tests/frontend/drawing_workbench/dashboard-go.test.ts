/** 목록의 주소 만들기와 단계 · 빠른 거르기 · 스스로 조회하기. */
import { expect, it, vi } from 'vitest';
import { HOME, same } from './dashboard-screen';

type Urls = { build_sort_url(field: string): string; build_page_url(page: number): string };
const urls = (): Urls => window as unknown as Urls;
const stage = (more: string): string => `.dw-process-map .erp-pro-pipeline__stage${more}`;
const FULL = '?q=%EA%B0%80&unread=1&sort=-id&due_today=1&page=3&overdue=1&list=1';

it.each([
  ['', 'sort=id'],
  ['?q=a&sort=id&page=4', 'q=a&sort=-id'],
  ['?q=a&sort=-id&page=4', 'q=a'],
  ['?sort=status&mine=1', 'sort=id&mine=1'],
])('차례를 바꾸는 주소: %s', async (search, made) => {
  const { log } = await same((tab) => { tab.log.push(urls().build_sort_url('id')); }, { search });
  expect(log).toEqual([made]);
});

it.each<[number, string]>([[2, 'q=a&page=2&mine=1'], [1, 'q=a&mine=1'], [0, 'q=a&mine=1']])('%s쪽으로 가는 주소', async (page, made) => {
  const { log } = await same((tab) => { tab.log.push(urls().build_page_url(page)); }, { search: '?q=a&page=7&mine=1' });
  expect(log).toEqual([made]);
});

it.each([
  ['[data-status="TRANSFERRED"]', '?q=%EA%B0%80&sort=-id&list=1&status=TRANSFERRED'],
  ['[data-status=""]', '?q=%EA%B0%80&sort=-id&list=1'],
  ['[data-filter="overdue"]', '?q=%EA%B0%80&sort=-id&list=1&overdue=1'],
  ['[data-filter="unread"]', '?q=%EA%B0%80&sort=-id&list=1&unread=1'],
])('%s 칸을 누르면 다른 거르기는 두고 빠른 거르기와 쪽만 지운다', async (selector, search) => {
  const { log } = await same((tab) => {
    tab.click(`${stage(selector)} .erp-pro-pipeline__count`);
    tab.key(stage(selector), 'Enter');
    tab.key(stage(selector), ' ');
    tab.key(stage(selector), 'a');
  }, { search: FULL });
  const went = `옮김 ${HOME}${search}`;
  expect(log).toEqual([went, went, '글쇠 막음', went, '글쇠 막음', '글쇠 둠']);
});

it('단계를 바꿔도 단계가 있던 자리에 그대로 적고, 전체는 단계를 지운다', async () => {
  const { log } = await same((tab) => {
    tab.click(stage('[data-status="RETURNED"]'));
    tab.click(stage('[data-status=""]'));
    tab.click(stage('[data-filter="unread"]'));
  }, { search: '?status=WAITING&q=a' });
  expect(log).toEqual([`옮김 ${HOME}?status=RETURNED&q=a`, `옮김 ${HOME}?q=a`, `옮김 ${HOME}?status=WAITING&q=a&unread=1`]);
});

it('단계 이름의 앞뒤 빈칸은 떼고, 모르는 거르기는 거르기를 지우기만 한다', async () => {
  const { log } = await same((tab) => {
    tab.click(stage('[data-status=" WAITING "]'));
    tab.click(stage('[data-filter="due_today"]'));
  }, {
    search: '?unread=1&q=a',
    before: (main) => {
      main.querySelector<HTMLElement>(stage('[data-status="WAITING"]'))!.dataset.status = ' WAITING ';
      main.querySelector<HTMLElement>(stage('[data-filter="overdue"]'))!.dataset.filter = 'due_today';
    },
  });
  expect(log).toEqual([`옮김 ${HOME}?q=a&status=WAITING`, `옮김 ${HOME}?q=a`]);
});

it('작업실의 단계 줄 밖에 있는 단계 칸은 두고 본다', async () => {
  const { log } = await same((tab) => {
    tab.click('#other');
    tab.key('#other', 'Enter');
  }, { before: (main) => { main.insertAdjacentHTML('beforeend', '<div id="other" class="erp-pro-pipeline__stage" data-status="WAITING" data-filter="unread"></div>'); } });
  expect(log).toEqual(['글쇠 둠']);
});

it('단계 칸이 아닌 곳을 누르거나 글쇠를 치면 아무 일도 없다', async () => {
  const { log } = await same((tab) => {
    tab.click('.erp-pro-header__title');
    tab.key('.erp-pro-header__title', 'Enter');
  });
  expect(log).toEqual(['글쇠 둠']);
});

it('스위치를 잇달아 누르면 마지막에서 0.3초 뒤 한 번만 조회한다', async () => {
  const { log } = await same((tab) => {
    tab.check('[name="mine"]', false);
    vi.advanceTimersByTime(299);
    tab.check('[name="unread"]', false);
    vi.advanceTimersByTime(299);
    tab.log.push('아직');
    vi.advanceTimersByTime(1);
  });
  expect(log).toEqual(['아직', '조회 true']);
});

it('상태를 고르면 바로 조회한다', async () => {
  const { log } = await same((tab) => { tab.main.querySelector('select[name="status"]')!.dispatchEvent(new Event('change')); });
  expect(log).toEqual(['조회 true']);
});

it('조회할 칸이 폼 밖에 있으면 조용히 넘어간다', async () => {
  const { log } = await same((tab) => {
    tab.check('[name="mine"]', false);
    tab.main.querySelector('select[name="status"]')!.dispatchEvent(new Event('change'));
    vi.advanceTimersByTime(300);
  }, { before: (main) => { const form = main.querySelector('form')!; form.replaceWith(...form.childNodes); } });
  expect(log).toEqual([]);
});

it('폰처럼 거르기 폼과 단계 고르기가 없는 화면에서도 켜진다', async () => {
  const { log } = await same((tab) => { tab.click(stage('[data-status="WAITING"]')); }, { before: (main) => { main.querySelector('form')!.remove(); } });
  expect(log).toEqual([`옮김 ${HOME}?status=WAITING`]);
});
