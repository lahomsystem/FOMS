import { describe, expect, it, vi } from 'vitest';
import { changed, click, type Seen, type Step, type as typeIn } from './home-screen';
import { find, home, textOf } from './home-scene';

const job = (id: number, view: string, isChanged: string, words: string): string => (
  `<a class="foms-prod-home__job" href="/erp/production/sheet/${id}" data-foms-home-job data-view="${view}" data-changed="${isChanged}" data-q="${words}">${id}</a>`);
const group = (day: string, open: boolean, jobs: string): string => `
  <div class="foms-prod-home__grp${open ? '' : ' is-closed'}" data-foms-home-grp="${day}">
    <button type="button" data-foms-home-tog aria-expanded="${open}"><b>${day}</b><span data-foms-home-grp-count>2건</span></button>
    <div>${jobs}</div></div>`;
const view = (name: string, on: boolean): string => (
  `<button type="button" class="foms-prod-home__tab${on ? ' is-on' : ''}" data-foms-home-view="${name}" aria-pressed="${on}">${name}</button>`);
/** `templates/production/partials/home_all.html` 이 그리는 자리와 같은 짜임. */
const ALL = `
  ${view('all', true)}${view('prod', false)}${view('changed', false)}
  <input type="search" data-foms-home-q>
  <b data-foms-home-open-count>1</b>
  <button type="button" data-foms-home-all="open"><span data-foms-home-all-label>모두 펼치기</span></button>
  ${group('12-17', true, job(1, 'prod', '0', '홍길동 서울 1') + job(2, 'wait', '1', '김철수 부산 2'))}
  ${group('12-18', false, job(3, 'prod', '1', '이영희 lotte 3') + job(4, 'done', '0', '홍길동 대전 4'))}
  <p data-foms-home-none hidden>맞는 주문이 없어요.</p>`;

const PAGE = 'defects-lead';
const list = (steps: Step[], url?: string, page = PAGE, more?: () => void): Promise<Seen> => home(page, [], steps, {
  ...(url ? { url } : {}),
  before: () => { find('[data-foms-prod-home]').insertAdjacentHTML('beforeend', ALL); more?.(); },
});
const search = (text: string): Step => typeIn('[data-foms-home-q]', text);
const shown = (): string[] => Array.from(document.querySelectorAll<HTMLElement>('[data-foms-home-job]')).filter((node) => !node.hidden).map((node) => node.textContent ?? '');
const openDays = (): (string | null)[] => (
  Array.from(document.querySelectorAll('[data-foms-home-grp]:not(.is-closed)'), (node) => node.getAttribute('data-foms-home-grp')));

describe('전체 주문', () => {
  it('날짜 묶음을 하나씩 접고 펴면 펼친 수가 따라 바뀐다', async () => {
    const seen = await list([click('[data-foms-home-tog]', 1), click('[data-foms-home-tog] b', 0)]);
    expect(changed(seen)).toEqual([true, true]);
    expect(openDays()).toEqual(['12-18']);
    expect(textOf('[data-foms-home-open-count]')).toBe('1');
  });

  it('모두 펼치고 모두 접는다', async () => {
    const all = click('[data-foms-home-all]');
    let opened: unknown[] = [];
    await list([all, () => { opened = [openDays(), textOf('[data-foms-home-all-label]')]; }, all]);
    expect(opened).toEqual([['12-17', '12-18'], '모두 접기']);
    expect(openDays()).toEqual([]);
    expect(textOf('[data-foms-home-all-label]')).toBe('모두 펼치기');
  });

  it('보기 칸을 고르면 맞는 주문이 있는 묶음을 펼치고 나머지는 숨긴다', async () => {
    const seen: string[][] = [];
    const look = (): void => { seen.push(shown()); };
    await list([click('[data-foms-home-view="prod"]'), look, click('[data-foms-home-view="changed"]'), look, click('[data-foms-home-view="all"]'), look]);
    expect(seen.slice(-3)).toEqual([['1', '3'], ['2', '3'], ['1', '2', '3', '4']]);
    expect(openDays()).toEqual(['12-17', '12-18']);
  });

  it('숨은 묶음은 모두 접기에 들지 않는다', async () => {
    await list([search('부산'), click('[data-foms-home-all]'), search('')]);
    expect(openDays()).toEqual([]);
    await list([search('lotte'), click('[data-foms-home-all]'), search('')]);
    expect(openDays()).toEqual(['12-17']);
  });

  it('찾는 글을 치면 목록을 거르고 주소와 [다시 받기]에 담는다', async () => {
    const told = vi.fn();
    const seen = await list([search('  LOTTE '), search('없는글'), search('')], '/erp/production/home?tab=all#top', PAGE, () => {
      vi.stubGlobal('FOMS_ERP_SHELL', { syncRenderedUrl: told });
    });
    const urls = seen.log.filter(([kind]) => kind === 'replaceState').map(([, , url]) => url);
    expect(urls).toEqual(['/erp/production/home?tab=all&q=LOTTE#top', `/erp/production/home?tab=all&q=${encodeURIComponent('없는글')}#top`, '/erp/production/home?tab=all#top']);
    expect(find('[data-foms-home-reload]').getAttribute('href')).toBe('/erp/production/home?tab=all#top');
    expect(told).toHaveBeenCalledTimes(6);
  });

  it('맞는 주문이 없으면 없다고 알린다', async () => {
    await list([search('없는글')]);
    expect(shown()).toEqual([]);
    expect(find('[data-foms-home-none]').hidden).toBe(false);
  });

  it('긴 글은 주소에 80자까지만 담는다', async () => {
    const seen = await list([search('가'.repeat(100))]);
    expect(seen.log).toContainEqual(['replaceState', null, `/erp/production/home?q=${encodeURIComponent('가'.repeat(80))}`]);
  });

  it('주소에 찾던 글이 있으면 그 글로 다시 거른다', async () => {
    await list([], '/erp/production/home?tab=all&q=Lotte');
    expect(shown()).toEqual(['3']);
    expect(find('[data-foms-home-q]')).toHaveProperty('value', 'Lotte');
  });

  it('주소를 바꾸지 못해도 목록은 걸러진다', async () => {
    await list([search('부산')], undefined, PAGE, () => {
      vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
    });
    expect(shown()).toEqual(['2']);
    expect(find('[data-foms-home-reload]').getAttribute('href')).toContain('tab=defects');
  });

  it('영어 화면에서는 단추 글이 영어다', async () => {
    await list([click('[data-foms-home-all]')], undefined, 'date-english');
    expect(textOf('[data-foms-home-all-label]')).not.toMatch(/[가-힣]/);
  });
});
