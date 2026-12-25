/** 담은 카드를 옮기고 화면을 다시 받는 시험에서 함께 쓰는 준비와 서버 답. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { mark } from './board-parts-scene';
import { type Answer, ok, same, type Scene, type Seen, type Step } from './home-screen';

const swapAll: Scene['swap'] = {
  parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
  'parts-fresh': async () => { (await import('../../../frontend/production_floor/board/fresh')).startFresh(); },
  flow: async () => { (await import('../../../frontend/production_floor/flow/flow')).startFlow(); },
};

/** 날짜 판을 받은 답에는 서버가 어느 날인지 머리말로 적어 준다. 시험 답에는 머리말이 없어 붙인다. */
function nameDay(day?: string): void {
  const send = window.fetch;
  vi.stubGlobal('fetch', async (url: string, init?: RequestInit) => {
    const answer = await send(url, init);
    const asked = new URL(url, 'https://foms.test').searchParams.get('day');
    if (asked) answer.headers.set('X-FOMS-HOME-DAY', day ?? asked);
    return answer;
  });
}

interface More extends Partial<Scene> {
  /** 서버가 다른 날을 보냈을 때 그 날. */
  day?: string;
}

export const flow = (page: string, answers: Answer[], steps: Step[], { day, before, ...more }: More = {}): Promise<Seen> => same({
  page,
  answers,
  steps,
  swap: page.startsWith('board') || page.startsWith('mine') || page.startsWith('crew') ? swapAll : { flow: swapAll.flow as () => Promise<unknown> },
  before: (log) => {
    nameDay(day);
    // 셸이 받아 둔 화면을 버리는지 적는다.
    vi.stubGlobal('FOMS_ERP_SHELL', { invalidateFragmentCache: (url: string) => { log.push(['forget', url]); } });
    before?.(log);
  },
  ...more,
});

/** 서버가 다시 보내는 화면. `edit` 로 그사이 바뀐 곳을 고친다. */
export function pageAnswer(page: string, edit: (home: HTMLElement) => void = () => {}): Answer {
  const home = document.createElement('div');
  home.innerHTML = readFileSync(`tests/frontend/production_floor/pages/${page}.html`, 'utf8').replace(/\r\n/g, '\n');
  edit(home);
  return [200, home.innerHTML];
}

interface Hung {
  syncTick: () => unknown;
  flowReload: () => boolean;
  flowWrote: (action: string, cards: Element[], data: unknown) => string;
}
export const hung = (): Hung => (window as unknown as { __FOMS_PROD_PARTS_BOUND: Hung }).__FOMS_PROD_PARTS_BOUND;

/** 30초마다 받아 오는 표시를 지금 받는다. */
export const sync: Step = () => { hung().syncTick(); };
export const reload: Step = () => { hung().flowReload(); };

type Person = Parameters<typeof mark>[2];
export const heard = (spot: string, state: string, people: Person = [], more: Record<string, unknown> = {}): Answer => ok({
  marks: [mark(spot, state, people, { part: 'cut', ...more })], blocks: {}, server_time: '2026-12-16T05:00:30.000000',
});

export const textOf = (selector: string): string | undefined => document.querySelector(selector)?.textContent?.trim();
export const urls = (seen: Seen): string[] => seen.log.filter(([kind]) => kind === 'fetch').map(([, url]) => String(url));

/** 다른 화면으로 옮긴다. */
export const goAway: Step = () => {
  document.querySelector('[data-foms-prod-home]')?.remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
};
