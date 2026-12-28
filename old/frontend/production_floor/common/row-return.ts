/** 생산 첫 화면의 줄을 누르면 바로 표시하고, 작업 시트에서 돌아오면 그 줄로 간다. */

import { oldScriptRan } from '../../shell/hub';
import { forget, homeScreen, linkBack, linksTo, remember, rowOf, showOpenedRow } from './row-return-back';
import { listen, whileShown } from './while-shown';

/** 인터넷이 끊겨 시트가 안 열리면 이 시간(ms) 뒤에 다시 누를 수 있다. */
const OPEN_MS = 5000;
const TOUCH_MS = 1500;
/** 단추를 이만큼(px) 빗나간 것은 단추를 누른 것으로 본다. */
const NEAR = 6;
const SHEET = /^\/erp\/production\/sheet\/\d+\/?$/;
const OPENING = 'is-opening';

/** 마지막으로 손가락이 닿은 자리. */
let finger: { x: number; y: number; at: number } | null = null;

const clearOpening = (): void => document.querySelectorAll(`.${OPENING}`).forEach((row) => row.classList.remove(OPENING));

function onTouch({ touches }: TouchEvent): void {
  const [only] = touches.length === 1 ? Array.from(touches) : [];
  finger = only ? { x: only.clientX, y: only.clientY, at: Date.now() } : null;
}

function gapTo(button: Element, x: number, y: number): number {
  const { left, right, top, bottom } = button.getBoundingClientRect();
  return Math.max(left - x, x - right, top - y, y - bottom, 0);
}

/** 손가락이 닿은 줄의 링크. 정말 `button` 을 누른 것이면 없다. */
function rowLinkUnder(button: Element, x: number, y: number): HTMLAnchorElement | null {
  const touched = document.elementFromPoint(x, y);
  const row = touched?.closest('.fph-dr, .fph-wi');
  if (!row) return null;
  const link = row.matches('a[href]') ? row as HTMLAnchorElement : row.querySelector<HTMLAnchorElement>('a.fph-rv__go');
  const meant = button === link || button.contains(touched) || !row.contains(button) || gapTo(button, x, y) <= NEAR;
  return meant ? null : link;
}

/** 크롬은 손가락 둘레의 작은 단추를 골라 대신 누른다. 손가락이 줄에 닿았으면 줄을 연다. */
function onPulled(event: MouseEvent): void {
  const spot = finger;
  finger = null;
  if (!spot || Date.now() - spot.at > TOUCH_MS || !(event.target instanceof Element)) return;
  const button = event.target.closest('button, a[href], [role="button"]');
  if (!button || !homeScreen()?.contains(button)) return;
  const link = rowLinkUnder(button, spot.x, spot.y);
  if (!link) return;
  event.preventDefault();
  event.stopImmediatePropagation();
  link.click();
}

const opensHere = (event: MouseEvent, link: HTMLAnchorElement): boolean => (
  !(event.defaultPrevented || event.button > 0 || event.ctrlKey || event.metaKey || event.shiftKey || link.target === '_blank'));

function onClick(event: MouseEvent): void {
  const link = event.target instanceof Element ? event.target.closest<HTMLAnchorElement>('a[href]') : null;
  const screen = homeScreen();
  if (!link || !screen?.contains(link) || !SHEET.test(link.pathname) || link.origin !== window.location.origin || !opensHere(event, link)) return;
  const row = rowOf(link);
  // 여는 중에 또 누르면 브라우저가 처음부터 다시 받아 더 늦어진다.
  if (row.classList.contains(OPENING)) {
    event.preventDefault();
    return;
  }
  clearOpening();
  row.classList.add(OPENING);
  window.setTimeout(() => row.classList.remove(OPENING), OPEN_MS);
  remember({
    sheet: link.pathname, nth: linksTo(screen, link.pathname).indexOf(link), top: Math.round(row.getBoundingClientRect().top),
    home: window.location.pathname + window.location.search, at: Date.now(),
  });
}

/** 뒤로 가기로 브라우저가 굴린 자리까지 되살린 화면이다. */
function onRevived({ persisted }: PageTransitionEvent): void {
  if (!persisted) return;
  clearOpening();
  forget();
}

export function startRowReturn(): void {
  // 옛 스크립트가 아직 듣고 있으면 같은 누름을 두 번 받아 시트가 안 열린다.
  if (!oldScriptRan('__FOMS_PROD_ROW_RETURN')) {
    whileShown([
      listen(window, 'touchstart', onTouch, { passive: true, capture: true }),
      listen(window, 'click', onPulled, { capture: true }),
      listen(document, 'click', onClick),
      listen(window, 'pageshow', onRevived),
    ]);
  }
  linkBack();
  showOpenedRow();
}
