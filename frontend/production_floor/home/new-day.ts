/** 켜 둔 채 날이 바뀐 화면을 오늘 기준으로 새로 받는다. 띠가 어제 것이면 '내일' 줄이 이미 오늘이다. */

import { shell } from '../../shell/bridges/shell';
import { stopWhenRemoved } from '../../shell/screen';
import { attr } from '../lib/dom';
import { root } from '../lib/home';

/** 서버의 오늘. 태블릿 시계는 틀릴 수 있어 물어볼 때인지만 가린다. */
const TODAY = 'X-FOMS-HOME-TODAY';
const DAY = 'data-foms-home-daybtn';
const MINUTE = 60_000;
const HOUR = 60 * MINUTE;

let waiting: number | undefined;
let askAfter = 0;

const isoDay = (ms: number): string => new Date(ms).toISOString().slice(0, 10);

/** 띠의 첫 날 줄은 화면을 그린 날의 내일이다. */
function drawnDay(): string {
  const [first] = [...root.querySelectorAll(`[${DAY}]`)].map((line) => attr(line, DAY)).filter((day) => /^\d{4}-\d\d-\d\d$/.test(day)).sort();
  return first ? isoDay(Date.parse(first) - 24 * HOUR) : '';
}

export function isNewDay(response: Response): boolean {
  const today = response.headers.get(TODAY);
  const drawn = drawnDay();
  return Boolean(today && drawn && today !== drawn);
}

/** 크게 보기나 창이 열려 있거나 저장하지 않은 것이 있다. */
function isWorking(): boolean {
  if ([...document.querySelectorAll('[aria-modal="true"]')].some((box) => !box.closest('[hidden]'))) return true;
  const { fomsUnsaved = {} } = window as { fomsUnsaved?: Record<string, () => unknown> };
  return Object.values(fomsUnsaved).some((unsaved) => {
    try {
      return Boolean(unsaved());
    } catch {
      return false;
    }
  });
}

/** 새로 받기 시작했으면 true. 하던 일이 있으면 false 를 주고 끝난 뒤에 받는다. */
export function renew(): boolean {
  window.clearTimeout(waiting);
  if (!root.isConnected) return false;
  if (isWorking()) {
    waiting = window.setTimeout(renew, 1000);
    return false;
  }
  const { href } = window.location;
  const frame = shell();
  if (frame?.isShellFragmentSwapUrl(href)) void frame.navigateByShell(href, { bypassCache: true, replaceHistory: true });
  else window.location.replace(href);
  return true;
}

/** 태블릿 날짜가 화면을 그린 날과 다를 때만 서버에 오늘을 묻는다. */
async function look(): Promise<void> {
  const now = Date.now();
  if (document.visibilityState === 'hidden' || !navigator.onLine || now < askAfter) return;
  const drawn = drawnDay();
  if (!drawn || isoDay(now + 9 * HOUR) === drawn) return;
  askAfter = now + MINUTE;
  try {
    const { origin, pathname } = window.location;
    const response = await fetch(`${origin}${pathname}?view=counts`, {
      credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json', 'X-Requested-With': 'XMLHttpRequest' },
    });
    if (response.headers.get(TODAY)) askAfter = Date.now() + 10 * MINUTE; // 시계만 틀린 태블릿이 자꾸 묻지 않게 한다.
    if (isNewDay(response)) renew();
  } catch {
    // 끊겼으면 1분 뒤 다시 묻는다.
  }
}

/** 깨어날 때와 1분마다 날이 바뀌었는지 본다. */
export function watchDay(): void {
  const onLook = (): void => void look();
  const timer = window.setInterval(onLook, MINUTE);
  document.addEventListener('visibilitychange', onLook);
  stopWhenRemoved(root, [
    () => window.clearInterval(timer),
    () => window.clearTimeout(waiting),
    () => document.removeEventListener('visibilitychange', onLook),
  ]);
}
