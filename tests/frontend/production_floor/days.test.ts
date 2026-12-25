import { describe, expect, it, vi } from 'vitest';
import { click, type Step, together, wait } from './home-screen';
import { type DayAnswer, dayHtml, dayOf, DAYS, days, find, HOME, home, setOnline, textOf } from './home-scene';

const FIRST = '2026-12-17';
const NEXT = '2026-12-18';
const DAY = (day: string): string => `[data-foms-home-daybtn="${day}"]`;
const pick = (day: string): Step => click(DAY(day));
const ERROR = '[data-foms-home-dayerr]';
const UNUSABLE = '그날을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const OFFLINE = '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.';
const shownDays = (): (string | null)[] => (
  Array.from(document.querySelectorAll('[data-foms-home-daypane]:not([hidden])'), (pane) => pane.getAttribute('data-foms-home-daypane')));
const count = (seen: { log: unknown[][] }, name: string): number => seen.log.filter(([kind]) => kind === name).length;
const loaded = (seen: { log: unknown[][] }): unknown[] => (
  seen.log.filter(([kind]) => kind === 'loaded').map(([, detail]) => detail));

describe('날 고르기', () => {
  it('그날 목록만 받아 끼우고 주소와 [다시 받기]를 그날로 바꾼다', async () => {
    const seen = await days('date-lead', [dayOf(NEXT, 100)], [pick(NEXT), wait(100)], {
      before: (log) => { vi.stubGlobal('FOMS_ERP_SHELL', { syncRenderedUrl: () => { log.push(['told']); } }); },
    });
    expect(seen.log.find(([kind]) => kind === 'fetch')?.[1]).toBe(`https://foms.test/erp/production/home?day=${NEXT}&view=day`);
    expect(seen.shots[1]?.[1].html).toContain('is-loading');
    expect(shownDays()).toEqual([NEXT]);
    expect(loaded(seen)).toEqual([{ key: NEXT }]);
    expect(find('[data-foms-home-reload]').getAttribute('href')).toBe(`/erp/production/home?day=${NEXT}`);
    expect([count(seen, 'told'), count(seen, 'scrollTo'), count(seen, 'replaceState')]).toEqual([1, 1, 1]);
  });

  it('한 번 받은 날은 다시 받지 않는다', async () => {
    const seen = await days('date-lead', [dayOf(NEXT)], [pick(NEXT), pick(FIRST), pick(NEXT)]);
    expect(count(seen, 'fetch')).toBe(1);
    expect(shownDays()).toEqual([NEXT]);
    expect(find('[data-foms-home-daybtn].is-on').getAttribute('data-foms-home-daybtn')).toBe(NEXT);
  });

  it('잇달아 누르면 마지막에 누른 날만 보인다', async () => {
    const seen = await days('date-lead', [dayOf(NEXT, 300), dayOf('recent', 100)], [together(pick(NEXT), pick('recent')), wait(500)]);
    expect(count(seen, 'fetch')).toBe(2);
    expect(shownDays()).toEqual(['recent']);
    expect(loaded(seen)).toEqual([{ key: 'recent' }]);
  });

  it('받는 중에 이미 받은 날을 누르면 받기를 그만둔다', async () => {
    const seen = await days('date-lead', [dayOf(NEXT, 300)], [pick(NEXT), pick(FIRST), wait(500)]);
    expect(shownDays()).toEqual([FIRST]);
    expect(find('[data-foms-home-panes]').getAttribute('aria-busy')).toBe('false');
    expect(loaded(seen)).toEqual([]);
  });

  it.each<[string, DayAnswer | 'cut', string]>([
    ['서버 오류', { status: 500, day: NEXT }, UNUSABLE],
    ['다른 날의 답', { ...dayOf(FIRST) }, UNUSABLE],
    ['빈 답', { day: NEXT, html: '' }, UNUSABLE],
    ['머리글과 다른 목록', { day: NEXT, html: dayHtml(FIRST) }, UNUSABLE],
    ['끊김', 'cut', OFFLINE],
  ])('%s이면 앞 날의 목록을 감추고 까닭을 보인다', async (_name, answer, text) => {
    const seen = await days('date-lead', [answer, dayOf(NEXT)], [pick(NEXT), pick(NEXT)]);
    expect(seen.shots[1]?.[1].html).toContain(text);
    expect(find(ERROR).hidden).toBe(true);
    expect(shownDays()).toEqual([NEXT]);
  });

  it('답을 받았어도 그사이 끊겼으면 끊긴 것으로 알린다', async () => {
    await days('date-lead', [{ status: 500 }], [pick(NEXT)], { before: () => setOnline(false) });
    expect(textOf(ERROR)).toBe(OFFLINE);
  });

  it('영어 화면에서는 영어로 알린다', async () => {
    await days('date-english', ['cut'], [pick(NEXT)]);
    expect(textOf(ERROR)).toMatch(/^[^가-힣]+$/);
  });

  it('새 탭으로 열려고 누르면 링크에 맡긴다', async () => {
    const press = (init: MouseEventInit): Step => () => { find(DAY(NEXT)).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ...init })); };
    const seen = await days('date-lead', [], [press({ ctrlKey: true }), press({ metaKey: true }), press({ shiftKey: true }), press({ button: 1 }), click('[data-foms-home-date]')]);
    expect(count(seen, 'fetch')).toBe(0);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toEqual(Array(5).fill(['reached', 'click', false]));
  });

  it('주소를 바꾸지 못해도 날은 바뀌고, 주소 없는 단추는 날짜로 주소를 만든다', async () => {
    const seen = await days('date-lead', [dayOf(NEXT)], [pick(NEXT)], {
      before: () => {
        find(DAY(NEXT)).removeAttribute('href');
        vi.spyOn(window.history, 'replaceState').mockImplementation(() => { throw new Error('막힘'); });
      },
    });
    expect(count(seen, 'fetch')).toBe(1);
    expect(shownDays()).toEqual([NEXT]);
    expect(find('[data-foms-home-reload]').getAttribute('href')).toBe(`/erp/production/home?day=${NEXT}`);
  });

  it('도면 카드 탭에서도 두 부품이 함께 돈다', async () => {
    const seen = await home('board-lead', [], [click('.pp-part', 1), click('.foms-prod-home__navtab', 0)], { swap: { 'home-days': DAYS, home: HOME } });
    expect(seen.log.filter(([kind]) => kind === 'error')).toEqual([]);
  });
});
