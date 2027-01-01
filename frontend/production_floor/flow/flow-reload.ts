/** 지금 보는 화면이나 고른 날의 도면 판을 다시 받아 바꿔 끼운다. */

import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { copyCounts, receiveCounts } from './flow-counts';
import { filterDay, picked } from './flow-day';
import { get, pageUrl } from './flow-get';

const WAIT_MS = 400;
const PANE = 'data-foms-home-daypane';

const isOpen = (selector: string): boolean => root.querySelector<HTMLElement>(selector)?.hidden === false;

/** 확인 창이나 크게 보기가 열려 있는지. 열린 창이 붙들고 있는 카드를 바꾸면 안 된다. */
const isBusy = (): boolean => isOpen('[data-pp-modal]') || isOpen('[data-pp-viewer]');

/** 이 화면에서 저장을 마친 횟수. 받는 사이에 늘었으면 받은 화면은 저장하기 전 것이다. */
let writes = 0;
const countWrite = (): void => { writes += 1; };

export function watchWrites(): void {
  document.addEventListener('foms:prod-parts-written', countWrite);
  stopWhenRemoved(root, [() => document.removeEventListener('foms:prod-parts-written', countWrite)]);
}

/** 받은 화면을 끼운다. 그사이 쓸모없어졌으면 끼우지 않고 false 를 돌려준다. */
type Put = () => boolean;
const nothingToPut: Put = () => true;

function parse(html: string): DocumentFragment {
  const template = document.createElement('template');
  template.innerHTML = html;
  return template.content;
}

const freeAgain = async (): Promise<void> => {
  while (root.isConnected && isBusy()) await new Promise((done) => { window.setTimeout(done, WAIT_MS); });
};

/**
 * 한 번에 하나만 받는다. 받는 중에 또 부르면 끝난 뒤 한 번만 더 받는다.
 * 창이 열려 있으면 닫힌 뒤에 받는다. 미리 받아 두면 그사이 저장한 것을 옛 화면으로 덮는다.
 */
function oneAtATime(load: () => Promise<Put | null>): () => void {
  let loading = false;
  let again = false;
  const once = async (): Promise<void> => {
    await freeAgain();
    if (!root.isConnected) return;
    again = false;
    const before = writes;
    const put = await load().catch(() => null);
    if (!root.isConnected) return;
    // 못 받았으면 30초마다 표시를 받을 때 다시 받는다.
    if (!put) document.dispatchEvent(new CustomEvent('foms:prod-flow-missed'));
    else if (isBusy() || before !== writes || !put()) again = true;
  };
  const run = async (): Promise<void> => {
    again = loading;
    if (loading) return;
    loading = true;
    // 지금 누른 일의 뒤처리(창 닫기, 저장했다는 알림)가 끝난 다음에 받는다.
    await Promise.resolve();
    await once();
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
  return html ? () => { swapScreen(parse(html)); return true; } : null;
});

const pickedDay = (): string => root.querySelector('[data-foms-home-daybtn].is-on')?.getAttribute('data-foms-home-daybtn') ?? '';

/** 받아 둔 다른 날의 판은 버린다. 그 날을 누르면 새로 받는다. 받는 사이 다른 날을 골랐으면 끼우지 않는다. */
function swapDay(key: string, page: DocumentFragment): boolean {
  if (pickedDay() !== key) return false;
  const fresh = page.querySelector(`[${PANE}]`);
  if (!fresh) return true;
  const panes = [...root.querySelectorAll(`[${PANE}]`)];
  const current = panes.find((pane) => attr(pane, PANE) === key);
  panes.forEach((pane) => { if (pane !== current) pane.remove(); });
  // 고른 날의 판이 아직 없으면 날짜 단추가 받는 중이다.
  if (!current) return true;
  current.replaceWith(fresh);
  void receiveCounts(true);
  return true;
}

export const reloadDay = oneAtATime(async () => {
  const key = pickedDay();
  if (!key) return nothingToPut;
  const response = await get(pageUrl({ day: key, view: 'day' }), 'text/html');
  if (!response?.ok) return null;
  // 서버가 모르는 날이면 다시 받아도 같다.
  if (response.headers.get('X-FOMS-HOME-DAY') !== key) return nothingToPut;
  const html = await response.text();
  return html ? () => swapDay(key, parse(html)) : null;
});
