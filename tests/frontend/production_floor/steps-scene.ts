/** 태블릿을 눕힌 내 공정 탭에서 줄과 판을 누르고, 셸이 화면을 갈아 끼우는 장면. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { plain } from './browser';
import { find } from './home-scene';
import { same, settle, type Scene, type Seen, type Step } from './home-screen';

const ROOT = '[data-foms-prod-home]';
const OLD = readFileSync('static/js/production/foms-production-home-steps.js', 'utf8').replace(/\r\n/g, '\n');
/** 답을 먼저 써 버리는 `flow` 는 뺀다. */
const SCRIPTS = ['home-steppane', 'home-steps', 'foms/tablet-domain-sheets.js', 'sheet-page', 'lang', 'stylus-tap', 'home', 'sheet-parts'];

/** 옛 스크립트가 두 번 붙지 않으려고 남기는 표시를 새것을 돌릴 때도 똑같이 붙인다. */
async function startNew(): Promise<void> {
  document.querySelector(`${ROOT}:has([data-foms-step-base])`)?.setAttribute('data-foms-home-steps-bound', '1');
  (await import('../../../frontend/production_floor/home/steps')).startSteps();
}

/** 판 하나의 답. `id` 는 서버가 머리글에 적은 주문이다. */
export interface PaneAnswer {
  id?: string;
  html?: string;
  status?: number;
  /** 답이 오기까지 걸리는 시간. */
  ms?: number;
  /** 거절할 때 던지는 오류. */
  error?: Error;
}

export const paneHtml = (id: string): string => (
  `<section class="fph-sp" data-foms-step-pane="${id}"><b data-foms-step-name>홍길동 ${id}</b></section>`);
export const paneOf = (id: string, ms = 0): PaneAnswer => ({ id, html: paneHtml(id), ms });

function receive(answer: PaneAnswer | undefined, signal: AbortSignal): Promise<Response> {
  return new Promise((resolve, reject) => {
    signal.addEventListener('abort', () => reject(new DOMException('그만', 'AbortError')));
    const give = (): void => {
      if (!answer || answer.error) reject(answer?.error ?? new TypeError('Failed to fetch'));
      else resolve(new Response(answer.html ?? '', { status: answer.status ?? 200, headers: answer.id ? { 'X-FOMS-HOME-PANEL': answer.id } : {} }));
    };
    if (answer?.ms) setTimeout(give, answer.ms);
    else give();
  });
}

/** 판을 달라는 요청에는 `list` 를 차례로 주고, 나머지 요청은 그대로 보낸다. */
function answerPanes(list: PaneAnswer[], log: unknown[][]): void {
  const left = [...list];
  const others = fetch;
  vi.stubGlobal('fetch', (url: unknown, init: RequestInit) => {
    if (!String(url).includes('view=panel')) return others(url as string, init);
    log.push(['pane', String(url), plain(init)]);
    return receive(left.shift(), init.signal as AbortSignal);
  });
}

export const useWords = (): void => {
  find(ROOT).setAttribute('data-foms-prod-words', JSON.stringify(JSON.parse(readFileSync('tests/frontend/production_floor/pages/words.json', 'utf8'))));
};

export const useShell = (log: unknown[][]): void => {
  vi.stubGlobal('FOMS_ERP_SHELL', {
    isShellFragmentSwapUrl: (url: string) => url.includes('/erp/production/home'),
    navigateByShell: (...all: unknown[]) => { log.push(['shell', ...all]); },
    syncRenderedUrl: () => { log.push(['sync']); },
  });
};

interface Extra extends Partial<Omit<Scene, 'steps'>> {
  panes?: PaneAnswer[];
  /** 태블릿을 세워 판이 보이지 않는다. */
  upright?: boolean;
}

let fresh = '';
let again: () => unknown = () => undefined;

export function lead(steps: Step[], { panes = [], upright = false, before, ...extra }: Extra = {}): Promise<Seen> {
  return same({
    page: 'steps-lead',
    scripts: SCRIPTS,
    swap: {
      'home-steppane': async () => { (await import('../../../frontend/production_floor/home/step-pane')).startStepPanes(); },
      'home-steps': async () => {
        await startNew();
        again = () => { vi.resetModules(); return startNew(); };
      },
    },
    ...extra,
    steps,
    before: (log) => {
      again = () => { new Function(OLD)(); };
      vi.spyOn(Element.prototype, 'getClientRects').mockReturnValue((upright ? [] : [{}]) as unknown as DOMRectList);
      answerPanes(panes, log);
      before?.(log);
      fresh = find(ROOT).outerHTML;
    },
  });
}

/** 셸이 새로 받은 화면으로 갈아 끼우고 스크립트를 다시 돌린다. */
export const swapScreen: Step = async () => {
  const holder = document.createElement('div');
  holder.innerHTML = fresh;
  find(ROOT).replaceWith(holder.firstElementChild as Element);
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped', { detail: { url: '' } }));
  await settle();
  await again();
};

/** 다른 화면으로 옮긴다. */
export const leaveScreen: Step = () => {
  find(ROOT).remove();
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped', { detail: { url: '' } }));
};

export const row = (id: string): string => `[data-foms-home-qrow="${id}"]`;
export const linkOf = (id: string): string => `${row(id)} [data-foms-step-sheet]`;
/** 그 공정에서 보이는 판의 주문. */
export const shownPane = (queue: string): (string | null)[] => (
  Array.from(document.querySelectorAll(`[data-foms-home-stepq="${queue}"] [data-foms-step-pane]:not([hidden])`), (pane) => pane.getAttribute('data-foms-step-pane')));
export const kinds = (seen: Seen, kind: string): unknown[][] => seen.log.filter(([name]) => name === kind).map(([, ...rest]) => rest);
