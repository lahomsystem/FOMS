/** 지금 보는 화면이나 고른 날의 도면 판을 다시 받아 바꿔 끼운다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { copyCounts, receiveCounts } from './flow-counts';
import { filterDay, picked } from './flow-day';
import { get, pageUrl } from './flow-get';

const WAIT_MS = 400;
const PANE = 'data-foms-home-daypane';

const isOpen = (selector: string): boolean => root.querySelector<HTMLElement>(selector)?.hidden === false;

/** 확인 창과 크게 보기가 닫힌 뒤에 한다. 열린 창이 붙들고 있는 카드를 바꾸면 안 된다. */
export function whenFree(work: () => void): void {
  if (!isOpen('[data-pp-modal]') && !isOpen('[data-pp-viewer]')) work();
  else if (root.isConnected) window.setTimeout(() => whenFree(work), WAIT_MS);
}

function parse(html: string): DocumentFragment {
  const template = document.createElement('template');
  template.innerHTML = html;
  return template.content;
}

/** 한 번에 하나만 받는다. 받는 중에 또 부르면 끝난 뒤 한 번만 더 받는다. */
function oneAtATime(load: () => Promise<void>): () => void {
  let loading = false;
  let again = false;
  const run = async (): Promise<void> => {
    again = loading;
    if (loading) return;
    loading = true;
    try {
      await load();
    } catch {
      // 못 받으면 화면을 그대로 둔다.
    }
    loading = false;
    if (again) void run();
  };
  return () => { void run(); };
}

function swapScreen(page: DocumentFragment): void {
  const current = root.querySelector('[data-flow-screen]');
  const fresh = page.querySelector('[data-flow-screen]');
  if (!current || !fresh || !root.isConnected) return;
  current.replaceWith(fresh);
  copyCounts(page);
  if (picked !== 'all') filterDay(root.querySelector(`[data-flow-day="${picked}"]`) ? picked : 'all');
}

export const reloadScreen = oneAtATime(async () => {
  const response = await get(window.location.href, 'text/html');
  const html = response?.ok ? await response.text() : '';
  if (html) whenFree(() => swapScreen(parse(html)));
});

/** 받아 둔 다른 날의 판은 버린다. 그 날을 누르면 새로 받는다. */
function swapDay(key: string, page: DocumentFragment): void {
  const panes = [...root.querySelectorAll(`[${PANE}]`)];
  const fresh = page.querySelector(`[${PANE}]`);
  const current = panes.find((pane) => attr(pane, PANE) === key);
  if (!fresh || !current) return;
  panes.forEach((pane) => { if (pane !== current) pane.remove(); });
  current.replaceWith(fresh);
  void receiveCounts(true);
}

export const reloadDay = oneAtATime(async () => {
  const key = root.querySelector('[data-foms-home-daybtn].is-on')?.getAttribute('data-foms-home-daybtn');
  if (!key) return;
  const response = await get(pageUrl({ day: key, view: 'day' }), 'text/html');
  const html = response?.ok && response.headers.get('X-FOMS-HOME-DAY') === key ? await response.text() : '';
  if (html) whenFree(() => swapDay(key, parse(html)));
});
