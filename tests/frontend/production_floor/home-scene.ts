/** 생산 첫 화면의 공용 누르기와 날 고르기를 옛것과 견줄 장면. */
import { vi } from 'vitest';
import { type Answer, plain } from './browser';
import { same, type Scene, type Seen, type Step } from './home-screen';

/**
 * 옛 스크립트는 두 번 붙지 않으려고 뿌리에 표시를 남긴다. 옛 스크립트 자신만 읽는 표시라 새 코드는 남기지 않는다.
 * 나머지 화면을 글자까지 견주려고, 새것을 돌릴 때 이 표시만 여기서 똑같이 붙인다.
 */
function marked(name: string, start: () => Promise<void>): () => Promise<void> {
  return async () => {
    document.querySelector('[data-foms-prod-home]')?.setAttribute(name, '1');
    await start();
  };
}

export const HOME = marked('data-foms-home-bound', async () => {
  (await import('../../../frontend/production_floor/home/home')).startHomeActions();
});
export const DAYS = marked('data-foms-home-days-bound', async () => {
  (await import('../../../frontend/production_floor/home/days')).startDays();
});

type Extra = Partial<Omit<Scene, 'answers'>>;

export function home(page: string, answers: Answer[], steps: Step[], extra: Extra = {}): Promise<Seen> {
  return same({
    page, answers, steps,
    swap: { home: HOME },
    ...extra,
  });
}

/** 하루치 목록 답. `day` 는 서버가 머리글에 적은 날이다. */
export interface DayAnswer {
  day?: string;
  /** 서버가 머리글에 적은 오늘. */
  today?: string;
  html?: string;
  status?: number;
  /** 답이 오기까지 걸리는 시간. */
  ms?: number;
}

export const dayHtml = (day: string): string => (
  `<section class="fph-pane" data-foms-home-daypane="${day}"><a data-foms-home-dayrow="9" href="/erp/production/sheet/9">홍길동 ${day}</a></section>`);
export const dayOf = (day: string, ms = 0): DayAnswer => ({ day, html: dayHtml(day), ms });

/** 받는 일을 그만두면 브라우저처럼 거절한다. */
function receive(answer: DayAnswer | 'cut' | undefined, signal?: AbortSignal | null): Promise<Response> {
  return new Promise((resolve, reject) => {
    const stop = (): void => reject(new DOMException('그만', 'AbortError'));
    signal?.addEventListener('abort', stop);
    const give = (): void => {
      if (!answer || answer === 'cut') reject(new TypeError('Failed to fetch'));
      else {
        const headers = { ...answer.day && { 'X-FOMS-HOME-DAY': answer.day }, ...answer.today && { 'X-FOMS-HOME-TODAY': answer.today } };
        resolve(new Response(answer.html ?? '', { status: answer.status ?? 200, headers }));
      }
    };
    if (answer && answer !== 'cut' && answer.ms) setTimeout(give, answer.ms);
    else give();
  });
}

export function days(page: string, answers: (DayAnswer | 'cut')[], steps: Step[], extra: Extra = {}): Promise<Seen> {
  return same({
    page, steps,
    swap: { 'home-days': DAYS },
    ...extra,
    before: (log) => {
      const left = [...answers];
      document.addEventListener('foms:prod-home-day-loaded', (event) => { log.push(['loaded', (event as CustomEvent).detail]); });
      vi.stubGlobal('fetch', (url: unknown, init: RequestInit) => {
        log.push(['fetch', String(url), plain(init)]);
        return receive(left.shift(), init.signal);
      });
      extra.before?.(log);
    },
  });
}

export const find = (selector: string, nth = 0): HTMLElement => {
  const node = document.querySelectorAll<HTMLElement>(selector)[nth];
  if (!node) throw new Error(`화면에 ${selector} ${nth + 1}번째가 없습니다.`);
  return node;
};
export const textOf = (selector: string): string => find(selector).textContent ?? '';
export const STATUS = '[data-foms-home-status]';

export function setOnline(on: boolean): void {
  vi.spyOn(navigator, 'onLine', 'get').mockReturnValue(on);
}

/** 셸이 본문을 바꿔 끼운 것처럼 화면을 떼고 알린다. */
export const leave: Step = () => {
  find('[data-foms-prod-home]').remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped', { detail: { url: '' } }));
};
