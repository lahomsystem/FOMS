/** 작업 시트에서 첫 화면으로 돌아오면 눌렀던 줄을 같은 높이에 다시 보여 준다. */

import { listen, whileShown } from './while-shown';

/** 어느 줄에서 작업 시트를 열었는지. 굴린 거리는 화면 밖 줄의 키가 어림값이라 어긋나므로 줄로 적는다. */
export interface Opened {
  sheet: string;
  /** 주소가 같은 링크 가운데 몇째인지. */
  nth: number;
  /** 화면에서의 높이. */
  top: number;
  home: string;
  at: number;
  /** 시트의 '‹ 생산' 을 눌러 돌아왔다. */
  back?: number;
}

const KEY = 'foms-prod-row-return';
const KEEP_MS = 3 * 60 * 60 * 1000;
const ROW = '.fph-dr, .fph-wi, .fph-qr, .fph-nx, .fpc-r, .foms-prod-home__job';

export const homeScreen = (): HTMLElement | null => document.querySelector<HTMLElement>('[data-foms-prod-home]');
export const rowOf = (link: Element): Element => link.closest(ROW) ?? link;
export const linksTo = (screen: Element, path: string): HTMLAnchorElement[] => (
  Array.from(screen.querySelectorAll<HTMLAnchorElement>('a[href]')).filter((link) => link.pathname === path));

function recall(): Opened | null {
  try {
    return JSON.parse(window.sessionStorage.getItem(KEY) || 'null') as Opened | null;
  } catch {
    return null;
  }
}

export function remember(opened: Opened): void {
  try {
    window.sessionStorage.setItem(KEY, JSON.stringify(opened));
  } catch { /* 적지 못해도 화면은 옮겨 간다 */ }
}

export function forget(): void {
  try {
    window.sessionStorage.removeItem(KEY);
  } catch { /* 저장할 수 없는 브라우저면 지울 것도 없다 */ }
}

/** 작업 시트의 '‹ 생산' 을 이 시트를 열었던 첫 화면 주소로 바꾸고, 누르면 돌아왔다고 적는다. */
export function linkBack(): void {
  const back = document.querySelector<HTMLAnchorElement>('[data-foms-prod-back]');
  const opened = back && recall();
  if (!opened || opened.sheet !== window.location.pathname || String(opened.home).split('?')[0] !== back.pathname) return;
  back.setAttribute('href', opened.home);
  back.addEventListener('click', () => remember({ ...opened, back: 1 }));
}

/** 그 시트에서 바로 돌아왔는지. 다른 화면을 거쳐 왔으면 맨 위를 그대로 보여 준다. */
function cameBack(opened: Opened): boolean {
  if (opened.back) return true;
  try {
    if (document.referrer && new URL(document.referrer).pathname === opened.sheet) return true;
  } catch { /* 앞 화면 주소를 못 읽으면 아래에서 가린다 */ }
  const [visit] = performance.getEntriesByType('navigation') as PerformanceNavigationTiming[];
  return visit?.type === 'back_forward';
}

/** 접힌 묶음 안의 줄이면 묶음을 편다. */
function unfold(link: Element): void {
  link.closest('[data-foms-home-grp].is-closed')?.querySelector<HTMLElement>('[data-foms-home-tog]')?.click();
}

/** 줄을 `top` 높이에 맞춘다. 위쪽 줄과 글꼴이 늦게 자리를 잡으므로 여러 번 맞추고, 그사이 직원이 손대면 그만둔다. */
function holdAt(link: Element, top: number): void {
  let touched = false;
  const settle = (): void => {
    if (touched || !document.contains(link)) return;
    const off = rowOf(link).getBoundingClientRect().top - top;
    // 정하지 않으면 부트스트랩 때문에 1 ~ 2초를 미끄러져 간다.
    if (Math.abs(off) > 1) window.scrollBy({ top: off, left: 0, behavior: 'instant' });
  };
  const leave = (): void => { touched = true; };
  whileShown(['pointerdown', 'wheel', 'keydown', 'touchstart'].map((type) => listen(window, type, leave, { once: true, passive: true, capture: true })));
  settle();
  requestAnimationFrame(() => {
    settle();
    requestAnimationFrame(settle);
  });
  for (const ms of [120, 400]) window.setTimeout(settle, ms);
  if (document.readyState !== 'complete') window.addEventListener('load', () => window.setTimeout(settle, 0), { once: true });
}

export function showOpenedRow(): void {
  const screen = homeScreen();
  const opened = screen && recall();
  if (!opened) return;
  forget();
  if (!(Date.now() - opened.at < KEEP_MS) || !cameBack(opened)) return;
  const links = linksTo(screen, opened.sheet);
  const link = links[opened.nth] ?? links[0];
  if (!link) return;
  unfold(link);
  holdAt(link, opened.top);
}
