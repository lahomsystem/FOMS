import { describe, expect, it, vi } from 'vitest';
import { changed, click, ok, refuse, sentOf, type Step, together } from './home-screen';
import { find, home, leave, STATUS, textOf } from './home-scene';

const RELOAD = '[data-foms-home-reload]';
const ENGLISH = '[data-foms-prod-lang-set] [data-lang="en"]';

describe('머리 줄', () => {
  /** 높이를 정하고, 지켜보는 것을 붙잡는다. */
  const bar = (log: unknown[][]): void => {
    let height = 40;
    Object.defineProperty(HTMLElement.prototype, 'offsetHeight', { configurable: true, get: () => { height += 10; return height; } });
    vi.stubGlobal('ResizeObserver', class {
      constructor(readonly tell: () => void) { grow = tell; }
      observe(node: Element): void { log.push(['observe', node.className]); }
      disconnect(): void { off(); }
    });
  };
  let grow = (): void => {};
  const off = vi.fn();
  const height = (): string => find('[data-foms-prod-home]').style.getPropertyValue('--fph-bar-h');
  const resize: Step = () => { window.dispatchEvent(new Event('resize')); };

  it('높이가 바뀌면 띠가 붙을 자리를 고치고, 떠나면 그만 본다', async () => {
    const seen: string[] = [];
    const look: Step = () => { seen.push(height()); };
    await home('date-lead', [], [look, resize, look, () => grow(), look, leave], { before: bar });
    Reflect.deleteProperty(HTMLElement.prototype, 'offsetHeight');
    expect(seen.slice(-3)).toEqual(['50px', '60px', '70px']);
    expect(off).toHaveBeenCalledTimes(1);
  });
});

describe('그 외 n건', () => {
  const row = (): void => {
    find('[data-foms-home-dayrow]').insertAdjacentHTML('beforeend',
      '<button type="button" data-foms-home-more aria-expanded="false">그 외 2건</button><span data-foms-home-more-list hidden><em>색상</em></span>');
    find('[data-foms-home-status]').insertAdjacentHTML('afterend', '<button type="button" id="lone" data-foms-home-more>그 외 1건</button>');
  };
  it('줄 안에서 펼치고 접으며 작업 시트로 옮기지 않는다', async () => {
    const more = click('[data-foms-home-dayrow] [data-foms-home-more]');
    let open = false;
    const seen = await home('date-lead', [], [more, () => { open = !find('[data-foms-home-more-list]').hidden; }, more, click('#lone')], { before: row });
    expect(open).toBe(true);
    expect(find('[data-foms-home-more-list]').hidden).toBe(true);
    expect(seen.log.filter(([kind]) => kind === 'reached')).toEqual(Array(3).fill(['reached', 'click', true]));
  });
});

describe('다시 받기', () => {
  const shell = (swaps: boolean) => (log: unknown[][]): void => {
    vi.stubGlobal('FOMS_ERP_SHELL', {
      isShellFragmentSwapUrl: () => swaps,
      navigateByShell: async (url: string, options: unknown) => { log.push(['shell', new URL(url, 'https://foms.test').pathname, options]); },
    });
  };
  const reached = (seen: { log: unknown[][] }): unknown => seen.log.find(([kind]) => kind === 'reached')?.[2];

  it('셸이 있으면 본문만 새로 받는다', async () => {
    const seen = await home('date-lead', [], [click(RELOAD)], { before: shell(true) });
    expect(seen.log).toContainEqual(['shell', '/erp/production/home', { bypassCache: true, replaceHistory: true }]);
    expect(reached(seen)).toBe(true);
  });

  it('셸이 없거나 셸이 맡지 않는 주소면 링크가 옮긴다', async () => {
    expect(reached(await home('date-lead', [], [click(RELOAD)]))).toBe(false);
    const seen = await home('date-lead', [], [click(RELOAD)], { before: shell(false) });
    expect(reached(seen)).toBe(false);
    expect(seen.log.filter(([kind]) => kind === 'shell')).toEqual([]);
  });
});

describe('화면 탭', () => {
  it('누르면 바로 켜지고, 셸을 쓰지 않는 링크는 건드리지 않는다', async () => {
    const seen = await home('date-lead', [], [click('.foms-prod-home__navtab', 2), click('.foms-prod-home__navtab', 0)], {
      before: () => find('.foms-prod-home__navtab', 0).setAttribute('data-foms-erp-no-shell', '1'),
    });
    expect(changed(seen)[0]).toBe(true);
    expect(find('.foms-prod-home__navtab', 2).getAttribute('aria-current')).toBe('page');
    expect(find('.foms-prod-home__navtab', 0).classList.contains('is-on')).toBe(true);
  });
});

describe('언어 바꾸기', () => {
  const failed = (page: string, answer: Parameters<typeof home>[1][number]): ReturnType<typeof home> => home(page, [answer], [click(ENGLISH)]);

  it('저장하고 화면을 다시 받는다', async () => {
    const seen = await home('date-lead', [ok({})], [click('[data-lang="ko"]'), together(click(ENGLISH), click(ENGLISH))]);
    expect(sentOf(seen)).toEqual([['POST', '/api/production/lang', { lang: 'en' }]]);
    expect(seen.log.slice(-1)).toEqual([['reload']]);
  });

  it('거절하거나 끊기면 까닭을 보이고 다시 누를 수 있다', async () => {
    await failed('date-lead', refuse('바꿀 수 없어요'));
    expect(textOf(STATUS)).toBe('바꿀 수 없어요');
    await failed('date-lead', 'cut');
    expect(textOf(STATUS)).toBe('연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.');
    expect(find(STATUS).classList.contains('is-bad')).toBe(true);
    expect(find(ENGLISH)).toHaveProperty('disabled', false);
  });

  it('영어 화면에서는 끊김도 까닭 없는 거절도 영어로 알린다', async () => {
    const back = click('[data-foms-prod-lang-set] [data-lang="ko"]');
    await home('date-english', ['cut'], [back]);
    expect(textOf(STATUS)).toMatch(/^[^가-힣]+$/);
    await home('date-english', [[500, {}]], [back], { noWriter: true });
    expect(textOf(STATUS)).toMatch(/^[^가-힣]+$/);
  });
});

describe('주소에 적힌 주문', () => {
  it('그 줄이 보이게 굴린다', async () => {
    const seen = await home('defects-lead', [], [], {
      before: () => find(STATUS).insertAdjacentHTML('afterend', '<article class="fph-al is-focus">홍길동</article>'),
    });
    expect(seen.log.filter(([kind]) => kind === 'scrollIntoView').slice(-1)[0]?.[2]).toEqual({ block: 'center' });
  });
});
