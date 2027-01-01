/** 날짜 탭의 왼쪽 띠에서 날을 고르면 그날 목록만 받아 끼운다. */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { OFFLINE } from '../lib/write';
import { addPane, hasPane, setBusy, showPane } from './days-pane';
import { followAddress, replaceAddress } from './home-page';
import { isNewDay, renew, watchDay } from './new-day';

/** 서버가 답은 했지만 그날 목록으로 쓸 수 없을 때의 글. */
const UNUSABLE = '그날을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.';
const DAY = 'data-foms-home-daybtn';

/** 지금 받고 있는 요청. 마지막에 누른 것만 화면에 보인다. */
let receiving: AbortController | null = null;

function markDay(day: string): void {
  for (const button of root.querySelectorAll(`[${DAY}]`)) {
    const on = attr(button, DAY) === day;
    button.classList.toggle('is-on', on);
    if (on) button.setAttribute('aria-current', 'true');
    else button.removeAttribute('aria-current');
  }
}

function keepDay(href: string): void {
  try {
    replaceAddress(href);
  } catch {
    // 주소를 바꾸지 못해도 날은 바뀐다.
  }
  followAddress(href);
}

function dropRequest(): void {
  receiving?.abort();
  receiving = null;
}

function requestDay(href: string, signal: AbortSignal): Promise<Response> {
  const url = new URL(href, window.location.href);
  url.searchParams.set('view', 'day');
  return fetch(url.toString(), {
    credentials: 'same-origin', cache: 'no-store', signal, headers: { Accept: 'text/html', 'X-Requested-With': 'XMLHttpRequest' },
  });
}

async function readDay(response: Response, day: string): Promise<string> {
  if (!response.ok || response.headers.get('X-FOMS-HOME-DAY') !== day) throw new Error(`day ${response.status}`);
  return response.text();
}

async function receiveDay(day: string, href: string): Promise<void> {
  dropRequest();
  const mine = new AbortController();
  receiving = mine;
  setBusy(true);
  let answered = false;
  try {
    const response = await requestDay(href, mine.signal);
    answered = true;
    if (receiving === mine && isNewDay(response) && renew()) {
      dropRequest();
      return;
    }
    const html = await readDay(response, day);
    if (receiving !== mine) return;
    addPane(day, html);
    receiving = null;
    setBusy(false);
    showPane(day);
    document.dispatchEvent(new CustomEvent('foms:prod-home-day-loaded', { detail: { key: day } }));
  } catch (error) {
    if (receiving !== mine || (error as Error).name === 'AbortError') return;
    receiving = null;
    showPane(''); // 앞 날의 목록을 새로 고른 날의 것으로 읽지 않게 한다.
    setBusy(false, answered && navigator.onLine ? UNUSABLE : OFFLINE);
  }
}

function selectDay(button: Element): void {
  const day = attr(button, DAY);
  const href = attr(button, 'href') || `${window.location.pathname}?day=${encodeURIComponent(day)}`;
  markDay(day);
  keepDay(href);
  window.scrollTo(0, 0);
  if (!hasPane(day)) {
    void receiveDay(day, href);
    return;
  }
  dropRequest();
  setBusy(false);
  showPane(day);
}

/** 새 탭으로 열려고 누른 것은 링크에 맡긴다. */
function onClick(event: MouseEvent): void {
  const button = (event.target as Element).closest(`[${DAY}]`);
  if (!button || event.metaKey || event.ctrlKey || event.shiftKey || event.button > 0) return;
  event.preventDefault();
  selectDay(button);
}

/** 날짜 탭과 도면 카드 탭에만 고를 날이 있다. */
export function startDays(): void {
  if (!root.querySelector('[data-foms-home-panes]')) return;
  root.addEventListener('click', onClick);
  watchDay();
}
